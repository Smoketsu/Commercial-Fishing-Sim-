using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        sealed class Listener
        {
            public AudioSource Source;
            public SpeechQueue Queue;
            public float Volume=1,Until,Heard;
            public bool Muted,Radio;
        }
        struct Budget { public int Since,Frames,Last; }
        readonly Dictionary<ulong,Budget> traffic=new Dictionary<ulong,Budget>();
        readonly Dictionary<ulong,Listener> speakers=new Dictionary<ulong,Listener>();
        readonly List<ulong> retired=new List<ulong>();
        readonly VoiceInput inputVoice=new VoiceInput();
        AudioClip capture;
        string device,preferredMic,voiceHint="";
        string[] inputs=Array.Empty<string>();
        float[] microphoneFrame;
        int readHead,voiceSequence,voiceEpoch,lastPosition,threshold=VoiceInput.DefaultThreshold;
        float lastMotion,radioUntil,transmitUntil,meterDb=-80;
        bool wasLive,previousRadio,voicePanelOpen;
        Vector2 micScroll;
        bool Radiocall=>Time.unscaledTime<radioUntil;
        bool RadioKey=>Keyboard.current!=null && Keyboard.current.vKey.isPressed;

        void RefreshInputs()
        {
            if(preferredMic==null)
            {
                preferredMic=PlayerPrefs.GetString(Pref+"input","");
                threshold=Mathf.Clamp(PlayerPrefs.GetInt(Pref+"threshold",VoiceInput.DefaultThreshold),-65,-30);
            }
            inputs=Microphone.devices ?? Array.Empty<string>();
            if(device!=null && Array.IndexOf(inputs,device)<0)StopMic("Input disconnected. Select a microphone.");
        }
        void SelectInput(string name)
        {
            bool resume=capture;
            StopMic();
            preferredMic=name;
            PlayerPrefs.SetString(Pref+"input",name);
            if(resume)StartMic();
        }
        void StartMic()
        {
            RefreshInputs();
            device=VoiceInput.Resolve(inputs,preferredMic);
            if(device==null){voiceHint="Select an available microphone.";return;}
            try
            {
                Microphone.GetDeviceCaps(device,out int min,out int max);
                int rate=max>0 ? Mathf.Clamp(48000,min,max) : 48000;
                capture=Microphone.Start(device,true,1,rate);
                if(!capture && rate!=Speech.Rate && min<=Speech.Rate && (max==0 || max>=Speech.Rate))
                    capture=Microphone.Start(device,true,1,Speech.Rate);
                if(!capture || capture.frequency<8000 || capture.frequency%50!=0 || capture.channels<1)
                {StopMic("Could not open this input. Check microphone access or select another.");return;}
                microphoneFrame=new float[capture.frequency/50*capture.channels];
                preferredMic=device;
                PlayerPrefs.SetString(Pref+"input",device);
                readHead=lastPosition=0;lastMotion=Time.unscaledTime;voiceHint="";
            }
            catch(Exception e){StopMic(e.Message);}
        }
        void StopMic(string hint="")
        {
            if(device!=null)
            {
                try{Microphone.End(device);}
                catch(Exception){hint="Input disconnected. Select a microphone.";}
            }
            if(capture)Destroy(capture);
            capture=null;device=null;microphoneFrame=null;wasLive=false;voiceHint=hint;
            inputVoice.Reset();meterDb=-80;transmitUntil=0;
        }
        void CaptureVoice()
        {
            bool panel=menu && voiceSettings;
            if(panel && !voicePanelOpen)RefreshInputs();
            voicePanelOpen=panel;
            if(!capture)
            {
                if(device!=null)StopMic("Input disconnected. Check crew voice settings.");
                return;
            }
            float now=Time.unscaledTime;
            int end;
            try{end=Microphone.GetPosition(device);}
            catch(Exception){StopMic("Input disconnected. Check crew voice settings.");return;}
            if(end>=0 && end!=lastPosition){lastPosition=end;lastMotion=now;}
            if(now-lastMotion>2){StopMic("No input data. Check the device and enable it again.");return;}
            bool radio=RadioKey;
            bool live=Application.isFocused && !menu && !wheel && ScreenState==PortView.Sailing &&
                !latest.RecoveryClock.Active && (latest.Get(Me).Mode!=Mode.Ghost || radio);
            // A menu meter is local only. Never send a partial frame or onset
            // recorded before a focus, privacy, route or trip boundary.
            if(end<0 || !live || !wasLive || radio!=previousRadio || voiceEpoch!=latest.Epoch)
            {
                inputVoice.Reset();previousRadio=radio;wasLive=live && end>=0;transmitUntil=0;
                if(end<0)return;
                if(!panel || !Application.isFocused){readHead=end;meterDb=-80;return;}
            }
            int frame=capture.frequency/50;
            int ready=VoiceInput.Backlog(readHead,end,capture.samples,frame);
            readHead=(end-ready+capture.samples)%capture.samples;
            while(ready>=frame)
            {
                if(!capture.GetData(microphoneFrame,readHead)){StopMic("Mic read failed");return;}
                readHead=(readHead+frame)%capture.samples;
                ready-=frame;
                inputVoice.Measure(microphoneFrame,capture.channels);
                meterDb=Mathf.Max(inputVoice.LevelDb,meterDb-1.2f);
                if(!live)continue;
                var data=inputVoice.Packet(radio,threshold,out var onset);
                if(data==null)continue;
                if(onset!=null)local.SpeakRpc(latest.Epoch,++voiceSequence,false,onset);
                transmitUntil=now+.19f;
                local.SpeakRpc(latest.Epoch,++voiceSequence,radio,data);
            }
        }
        public void RouteSpeech(ulong sender,int seen,int sequence,bool radio,byte[] data)
        {
            if(!net.IsServer || !Sailing || local==null || epoch!=seen || data==null ||
                data.Length!=Speech.Samples || sender==0) return;
            int slot=sim.Find(sender);
            if(slot<0 || (sim.Crew[slot].Mode==Mode.Ghost && !radio)) return;
            traffic.TryGetValue(sender,out var b);
            if(sequence<=b.Last) return;
            if(tick-b.Since>=50) {b.Since=tick;b.Frames=0;}
            if(b.Frames>=56) return;
            b.Last=sequence;b.Frames++;traffic[sender]=b;
            Frame f=vessel.Pose;
            foreach(var peer in sim.Crew)
            {
                if(!Speech.CanHear(sim.Crew[slot],peer,f,radio)) continue;
                if(peer.Id==Me) Listen(sender,seen,sequence,radio,data);
                else local.Deliver(peer.Id,sender,seen,sequence,radio,data);
            }
        }
        Listener Speaker(ulong id)
        {
            if(!speakers.TryGetValue(id,out var entry)) speakers[id]=entry=new Listener();
            return entry;
        }
        public void Listen(ulong sender,int seen,int sequence,bool radio,byte[] data)
        {
            if(local==null || sender==Me || seen!=latest.Epoch || ScreenState!=PortView.Sailing ||
                latest.Get(sender).Id==0 || data==null || data.Length!=Speech.Samples) return;
            var l=Speaker(sender);
            if(l.Muted) return;
            if(!l.Source)
            {
                var go=new GameObject("Voice "+sender);
                go.transform.SetParent(transform,false);
                l.Source=go.AddComponent<AudioSource>();
                l.Source.priority=12;l.Source.playOnAwake=false;l.Source.loop=true;l.Source.dopplerLevel=0;
                l.Source.rolloffMode=AudioRolloffMode.Linear;l.Source.minDistance=2;l.Source.maxDistance=Speech.Range;
                l.Queue=new SpeechQueue();
                l.Source.clip=AudioClip.Create("Crew speech",Speech.Rate,1,Speech.Rate,true,l.Queue.Read);
                l.Source.Play();
            }
            bool changed=l.Radio!=radio;
            if(!l.Queue.Push(sequence,data,changed || Time.unscaledTime>l.Until)) return;
            if(changed)l.Heard=0;
            l.Radio=radio;l.Until=Time.unscaledTime+.24f;
            // V may carry silence. A received packet alone is not speech.
            for(int i=0;i<data.Length;i++)
                if(Math.Abs(data[i]-128)>24){l.Heard=l.Until;break;}
        }
        void StopSpeaker(Listener l)
        {
            if(!l.Source) return;
            l.Source.Stop();Destroy(l.Source.clip);Destroy(l.Source.gameObject);
            l.Source=null;l.Queue=null;l.Until=l.Heard=0;
        }
        void ResetComms()
        {
            StopMic();voicePanelOpen=false;
            foreach(var l in speakers.Values) StopSpeaker(l);
            speakers.Clear();traffic.Clear();lastCall.Clear();marks.Clear();wheel=false;
            voiceSequence=0;radioUntil=transmitUntil=0;
        }
        void VoiceFrame()
        {
            bool active=ScreenState==PortView.Sailing;
            retired.Clear();radioUntil=0;
            foreach(var item in speakers)
            {
                Sailor person=latest.Get(item.Key);
                var l=item.Value;
                if(person.Id==0) {StopSpeaker(l);retired.Add(item.Key);continue;}
                if(!l.Source) continue;
                if(!active || l.Muted || voiceEpoch!=latest.Epoch) {StopSpeaker(l);continue;}
                // Orbiting the camera must not move the skipper out of earshot.
                // Translate only the local playback proxy. Host range uses the actual bodies.
                var point=person.World(latest.Hull).U()+Vector3.up*1.4f;
                if(exterior && !l.Radio && latest.Pilot==Me)
                    point+=eyes.transform.position-(latest.Get(Me).World(latest.Hull).U()+Vector3.up*1.4f);
                l.Source.transform.position=point;
                l.Source.spatialBlend=l.Radio ? 0:1;
                l.Source.volume=l.Volume*Level(Bus.Crew)*(l.Radio || Danger.InCabin(person.Pos) && person.Local?1:1-.19f*mix.Room);
                if(DeckDisplay.AudibleRadio(l.Radio,l.Muted,l.Source.volume,l.Heard,Time.unscaledTime))
                    radioUntil=Math.Max(radioUntil,l.Heard);
            }
            foreach(ulong key in retired) speakers.Remove(key);
            CaptureVoice();
            voiceEpoch=latest.Epoch;
        }
        void VoiceControls()
        {
            if(preferredMic==null)RefreshInputs();
            micScroll=GUILayout.BeginScrollView(micScroll);
            GUILayout.BeginHorizontal();
            GUILayout.Label("Microphone input");
            if(GUILayout.Button("Refresh",GUILayout.Width(84)))RefreshInputs();
            GUILayout.EndHorizontal();
            string selected=VoiceInput.Resolve(inputs,preferredMic);
            if(inputs.Length==0)GUILayout.Label("No inputs found. Connect a mic and refresh.");
            if(selected==null && !string.IsNullOrEmpty(preferredMic))
                GUILayout.Label("Unavailable · "+preferredMic);
            foreach(string name in inputs)
            {
                if(GUILayout.Toggle(name==selected,name) && name!=selected)
                    SelectInput(name);
            }
            if(capture || selected!=null)
            {
                if(GUILayout.Button(capture ? "Turn microphone off":"Enable microphone"))
                {
                    if(capture)StopMic();else StartMic();
                }
            }
            if(voiceHint.Length>0)GUILayout.Label(voiceHint);
            if(capture)
            {
                GUILayout.Label("Local test · muted while this menu is open");
                var bar=GUILayoutUtility.GetRect(1,12,GUILayout.ExpandWidth(true));
                Solid(bar.x,bar.y,bar.width,bar.height,deep);
                Solid(bar.x,bar.y,bar.width*Mathf.InverseLerp(-80,0,meterDb),bar.height,meterDb>=threshold?seaGlass:paper);
                Solid(bar.x+bar.width*Mathf.InverseLerp(-80,0,threshold),bar.y,2,bar.height,honey);
            }
            GUILayout.Label($"Nearby voice threshold   {threshold} dB");
            int db=Mathf.RoundToInt(GUILayout.HorizontalSlider(threshold,-65,-30));
            if(db!=threshold){threshold=db;PlayerPrefs.SetInt(Pref+"threshold",db);}
            GUILayout.Label("Move left for quiet voices, right for background noise.");
            GUILayout.Space(6);
            for(int i=0;i<6;i++)
            {
                var id=latest.At(i).Id;
                if(id==0 || id==Me || id==PracticeId) continue;
                var l=Speaker(id);
                GUILayout.BeginHorizontal();
                l.Muted=GUILayout.Toggle(l.Muted,"Mute "+NameOf(id),GUILayout.Width(195));
                l.Volume=GUILayout.HorizontalSlider(l.Volume,0,1);
                GUILayout.EndHorizontal();
            }
            GUILayout.EndScrollView();
        }
        void VoiceHud(float width)
        {
            int line=0;
            if(!capture && voiceHint.Length>0 && !menu)
            {
                Tile(width-314,16,298,34,"Mic off · F1 crew voice",honey,DeckIcon.Alert,17);
                line++;
            }
            if(capture)
            {
                bool tx=wasLive && !wheel && Application.isFocused && Time.unscaledTime<transmitUntil;
                Tile(width-314,16,298,34,tx?(previousRadio?"Sending · Radio":"Speaking · Nearby"):"Mic on",tx?seaGlass:paper,
                    tx && previousRadio?DeckIcon.Radio:DeckIcon.Speaker,17);
                line++;
            }
            foreach(var pair in speakers)
            {
                var l=pair.Value;
                if(l.Muted || !l.Source || l.Source.volume<=0 || Time.unscaledTime>=l.Heard)continue;
                var s=latest.Get(pair.Key);
                string place=s.Mode==Mode.Helm?"Helm":s.Mode==Mode.Deck?
                    Deck.Nearby(s.Pos,s.Mode,latest.Cargo).ToString():s.Mode.ToString();
                Tile(width-314,16+line++*39,298,34,Tagged(pair.Key," · "+(place=="None"?"Deck":place),241),
                    l.Radio?honey:seaGlass,l.Radio?DeckIcon.Radio:DeckIcon.Speaker,18);
            }
        }
    }
}
