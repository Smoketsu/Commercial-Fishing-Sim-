using System;
using System.Collections;
using System.Globalization;
using System.IO;
using UnityEngine;

namespace Minnow.Longline
{
    // Opt-in Play Mode capture. No replacement camera, staged geometry, frame clock
    // override or overlay. The follow camera logs server gear. Deck-only sessions log public views.
    public sealed class GameViewEvidence : MonoBehaviour
    {
        const int MaxSeconds=180;
        bool stop;
        int clipped;
        public static void Toggle(Camera camera,string run,Func<Set> read)
        {
            var active=camera.GetComponent<GameViewEvidence>();
            if(active)active.stop=true;
            else Begin(camera,run,read);
        }

        // Check pixels inside the Game view away from the corner HUD. Leave
        // them untouched on disk, particularly if the scene is still white.
        string CheckFrame(Texture2D image)
        {
            int bright=0,dark=0;
            for(int j=0;j<12;j++)
            for(int i=0;i<24;i++)
            {
                Color pixel=image.GetPixel(image.width*(i+4)/32,image.height*(j+2)/16);
                if(Mathf.Min(pixel.r,Mathf.Min(pixel.g,pixel.b))>.96f)bright++;
                if(pixel.maxColorComponent<.15f)dark++;
            }
            if(bright>259||dark>259)
            {
                if(++clipped==3)Debug.LogWarning("Longline capture is nearly solid "+(bright>dark?"white":"black")+
                    ". Check HDRP, exposure and active camera before continuing. "+folder);
            }
            else clipped=0;
            return bright+","+dark;
        }
        const double Interval=1.0/20;
        float[] samples;
        int written,channels,rate;
        volatile bool recording;
        readonly object gate=new object();
        StreamWriter trace;
        string folder;
        bool closed;

        public static bool Begin(Camera camera,string run,Func<Set> read,Action pull=null)
        {
            if(!camera||camera.GetComponent<GameViewEvidence>()||Application.isBatchMode)return false;
            var capture=camera.gameObject.AddComponent<GameViewEvidence>();
            capture.StartCoroutine(capture.Record(run,read,pull));
            return true;
        }

        void OnAudioFilterRead(float[] data,int count)
        {
            if(!recording)return;
            lock(gate)
            {
                if(!recording||count<1||channels!=0&&channels!=count)return;
                channels=count;
                int size=Math.Min(data.Length,samples.Length-written);
                Array.Copy(data,0,samples,written,size);
                written+=size;
            }
        }

        IEnumerator Record(string run,Func<Set> read,Action pull)
        {
            try
            {
                folder=Path.Combine(Application.persistentDataPath,"LonglineEvidence",
                    DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fff",CultureInfo.InvariantCulture)+"-"+run);
                Directory.CreateDirectory(folder);
                trace=new StreamWriter(Path.Combine(folder,"frames.csv"));
                trace.WriteLine("frame,seconds,tick,stage,hook,drive,feed,load,needle,deflection,side,snag,request,driver,returned,iced,cradle,tray,white288,black288,baited,loose,held,repairs,seat1hook,seat2hook,seat1action,seat2action,phase,released,slack,crossed,lifted,pilot,settled,recovery,strokes,remaining");
                rate=AudioSettings.outputSampleRate;
                samples=new float[rate*MaxSeconds*2];
                File.WriteAllText(Path.Combine(folder,"capture.txt"),
                    $"Unity {Application.unityVersion}   {Application.platform}   {Screen.width}x{Screen.height}\n"+
                    $"Scene {gameObject.scene.path}\nRun {run}   fixedDeltaTime {Time.fixedDeltaTime}\n"+
                    (run.StartsWith("script-rack-")?"Scripted first-person rack test, public view. No human operators.":
                     run.StartsWith("script-")?"Scripted two-process practice. No human operators.":
                     run=="underwater"?"Scripted bottom observation with manual overrides":
                     run=="seabed-to-deck"?"Live host. Seeded bites, manual crew, V toggles follow camera.":
                     pull==null?"Manual controls":"Scripted slow request at one second. Other controls live."));
                Debug.Log("Longline capture started. F7 stops. "+folder);
                var frameEnd=new WaitForEndOfFrame();
                int index=0;
                double start=Time.realtimeSinceStartupAsDouble,next=start;
                recording=true;
                while(true)
                {
                    yield return frameEnd;
                    double now=Time.realtimeSinceStartupAsDouble,t=now-start;
                    var s=read();
                    if(closed||stop||s==null||t>=MaxSeconds)break;
                    if(pull!=null&&t>=1){pull();pull=null;}
                    if(now<next)continue;
                    next=now+Interval;
                    Texture2D image=ScreenCapture.CaptureScreenshotAsTexture();
                    if(!image)throw new IOException("No Game view pixels");
                    string levels;
                    try
                    {
                        levels=CheckFrame(image);
                        File.WriteAllBytes(Path.Combine(folder,$"{index:D5}.jpg"),image.EncodeToJPG(91));
                    }
                    finally{Destroy(image);}
                    trace.WriteLine(FormattableString.Invariant(
                        $"{index},{t:F6},{s.Tick},{s.Stage},{s.Next+1},{s.Drive},{s.Feed:F3},{s.Load:F1},{s.Meter.LoadN:F1},{s.Meter.Deflection:F3},{s.Side:F3},{s.Snagged},{s.HoldSeat},{s.Driver},{s.Returned},{s.Count(Cargo.Iced)},{s.Count(Cargo.Cradle)},{s.Count(Cargo.Tray)},{levels},{s.Baited},{s.Loose},{s.HeldBait},{s.Repairs},{s.Crew[1].Target},{s.Crew[2].Target},{s.Crew[1].Gesture},{s.Crew[2].Gesture},{s.Phase},{s.Released},{s.Slack:F3},{s.Crossed},{s.Lifted},{s.Pilot},{s.Settled},{s.Recovery},{s.Strokes},{s.Left:F3}"));
                    index++;
                }
            }
            finally{Finish();Destroy(this);}
        }

        public void Close()=>Finish();
        void OnDisable()=>Finish();
        void Finish()
        {
            if(closed)return;
            closed=true;
            lock(gate){recording=false;}
            trace?.Dispose();
            if(folder==null)return;
            if(written>0)
            {
                int size=written*2;
                using var w=new BinaryWriter(File.Create(Path.Combine(folder,"listener.wav")));
                w.Write(0x46464952);w.Write(36+size);w.Write(0x45564157);
                w.Write(0x20746d66);w.Write(16);w.Write((short)1);w.Write((short)channels);
                w.Write(rate);w.Write(rate*channels*2);w.Write((short)(channels*2));w.Write((short)16);
                w.Write(0x61746164);w.Write(size);
                for(int j=0;j<written;j++)w.Write((short)(Mathf.Clamp(samples[j],-1,1)*32767));
            }
            else Debug.LogWarning("No game listener audio received. Check audio separately.");
            Debug.Log("Longline Game view evidence saved at "+folder);
        }
    }
}
