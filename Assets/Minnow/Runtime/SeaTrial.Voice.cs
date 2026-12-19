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
        AudioClip capture;
        string device,voiceHint="";
        float[] microphoneFrame;
        int readHead,voiceSequence,voiceEpoch;
        float gateUntil,startMic,radioUntil,transmitUntil;
        bool wasLive,previousRadio;
        bool Radiocall=>Time.unscaledTime<radioUntil;
        bool RadioKey=>Keyboard.current!=null && Keyboard.current.vKey.isPressed;

        void StartMic()
        {
            var devices=Microphone.devices;
            if(devices.Length==0){voiceHint="No microphone found";return;}
            device=devices[0];
            try
            {
                capture=Microphone.Start(device,true,1,Speech.Rate);
                if(!capture || capture.frequency!=Speech.Rate) {StopMic();voiceHint="16 kHz mic unavailable";return;}
                microphoneFrame=new float[Speech.Samples*capture.channels];
                readHead=0;startMic=Time.unscaledTime;voiceHint=device;
            }
            catch(Exception e) {StopMic();voiceHint=e.Message;}
        }
        void StopMic()
        {
            if(device!=null && Microphone.IsRecording(device)) Microphone.End(device);
            if(capture) Destroy(capture);
            capture=null;device=null;wasLive=false;voiceHint="";gateUntil=0;
        }
        void CaptureVoice()
        {
            if(!capture) return;
            if(Time.unscaledTime-startMic>2 && !Microphone.IsRecording(device))
            {StopMic();voiceHint="Microphone stopped";return;}
            int end=Microphone.GetPosition(device);
            if(end<0) return;
            bool radio=RadioKey;
            bool live=Application.isFocused && !menu && !wheel && ScreenState==PortView.Sailing &&
                (latest.Get(Me).Mode!=Mode.Ghost || radio);
            // Discard everything recorded in a menu, at the pier or during a focus change.
            if(!live || !wasLive || radio!=previousRadio)
            {
                readHead=end;previousRadio=radio;wasLive=live;gateUntil=0;return;
            }
            int ready=(end-readHead+capture.samples)%capture.samples;
            if(ready>Speech.Samples*6) {readHead=end;return;}
            while(ready>=Speech.Samples)
            {
                if(!capture.GetData(microphoneFrame,readHead)) {StopMic();voiceHint="Mic read failed";return;}
                readHead=(readHead+Speech.Samples)%capture.samples;
                ready-=Speech.Samples;
                float power=0;
                for(int i=0;i<microphoneFrame.Length;i++) power+=microphoneFrame[i]*microphoneFrame[i];
                if(power>microphoneFrame.Length*.000036f) gateUntil=Time.unscaledTime+.18f;
                if(!radio && Time.unscaledTime>=gateUntil) continue;
                var data=new byte[Speech.Samples];
                for(int i=0;i<data.Length;i++) data[i]=Speech.Encode(microphoneFrame[i*capture.channels]);
                transmitUntil=Time.unscaledTime+.19f;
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
            StopMic();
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
            voiceEpoch=latest.Epoch;
            CaptureVoice();
        }
        void VoiceControls()
        {
            if(GUILayout.Button(capture ? "Turn microphone off":"Enable proximity mic    /    Hold V for radio"))
            {
                if(capture) StopMic();else StartMic();
            }
            if(voiceHint.Length>0) GUILayout.Label(voiceHint);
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
        }
        void VoiceHud(float width)
        {
            int line=0;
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
