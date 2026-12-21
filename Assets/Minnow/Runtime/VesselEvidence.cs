using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using Unity.Profiling;
using UnityEngine;

namespace Minnow
{
    // Disabled unless the standalone player was explicitly launched by VesselRun.py.
    // Filming and profiling are mutually exclusive. Only the local viewport is sampled.
    internal sealed class VesselEvidence : IDisposable
    {
        readonly string output;
        readonly int seats;
        internal readonly int Seat;
        internal readonly bool Film;
        readonly MonoBehaviour owner;
        readonly List<Sample> samples=new List<Sample>(16384);
        readonly FrameTiming[] timings=new FrameTiming[1];
        ProfilerRecorder draws,passes,triangles;
        bool ready,done,pending,measuring;
        double muster=-1,start,previous,lastShot=-1;
        int lastTick=-1;
        double nextStopCheck;
        struct Sample
        {
            internal int tick,boxes;
            internal double dt,cpu,gpu;
            internal long calls,setPass,tris;
            internal ulong texture;
        }
        internal static VesselEvidence Open(MonoBehaviour owner,bool heron)
        {
            if(Application.isEditor)return null;
            var args=Environment.GetCommandLineArgs();
            int n=Array.IndexOf(args,"-vesselRun");
            if(n<0)return null;
            if(n+4>=args.Length || !int.TryParse(args[n+2],out int count) ||
                !int.TryParse(args[n+3],out int seat) || (count!=1 && count!=6) || seat<0 || seat>=count ||
                (args[n+1]!="profile" && !(args[n+1]=="film" && heron && count==6)))
                throw new ArgumentException("Expected -vesselRun profile|film count seat newOutputPath");
            return new VesselEvidence(owner,args[n+1]=="film",count,seat,args[n+4]);
        }
        VesselEvidence(MonoBehaviour owner,bool film,int count,int seat,string path)
        {
            this.owner=owner;Film=film;seats=count;Seat=seat;
            output=Path.GetFullPath(path);
            if(Directory.Exists(output))throw new IOException("Use a fresh seat output directory");
            Directory.CreateDirectory(output);
            Application.runInBackground=true;
            QualitySettings.vSyncCount=0;
            Application.targetFrameRate=film?30:-1;
            File.WriteAllLines(Path.Combine(output,"system.txt"),new[]{
                Application.unityVersion,Application.buildGUID,SystemInfo.processorType,SystemInfo.graphicsDeviceName,
                SystemInfo.graphicsDeviceType.ToString(),QualitySettings.names[QualitySettings.GetQualityLevel()],
                $"RAM {SystemInfo.systemMemorySize} MB, VRAM {SystemInfo.graphicsMemorySize} MB",
                $"{Screen.width}x{Screen.height}, development={Debug.isDebugBuild}, seats={count}, index={seat}, film={film}"});
        }

        // Tick is the authoritative snapshot number. Heron frames use ticks relative to drill start.
        internal void Step(int count,int tick,int boxes,bool synchronized)
        {
            if(!measuring && Time.realtimeSinceStartupAsDouble>=nextStopCheck){
                nextStopCheck=Time.realtimeSinceStartupAsDouble+1;
                if(File.Exists(Path.Combine(output,"stop"))){Application.Quit();return;}
            }
            if(done)return;
            if(!ready && count>0){
                ready=true;
                Debug.Log("VESSEL READY "+Seat);
            }
            if(count!=seats){
                if(muster>=0){done=true;Debug.LogError("VESSEL ABORT crew changed");}
                return;
            }
            double now=Time.realtimeSinceStartupAsDouble;
            if(muster<0)muster=now;
            if(!synchronized)return;
            if(Film){
                if(tick>=0 && tick>lastTick && now-lastShot>=1.0/12 && !pending){
                    pending=true;lastTick=tick;lastShot=now;
                    owner.StartCoroutine(Record(tick));
                }
                return;
            }
            if(now-muster<30 || tick<0)return;
            if(!measuring){
                draws=ProfilerRecorder.StartNew(ProfilerCategory.Render,"Draw Calls Count");
                passes=ProfilerRecorder.StartNew(ProfilerCategory.Render,"SetPass Calls Count");
                triangles=ProfilerRecorder.StartNew(ProfilerCategory.Render,"Triangles Count");
                previous=start=now;measuring=true;
                return;
            }
            bool timed=false;
            if(FrameTimingManager.IsFeatureEnabled()){
                FrameTimingManager.CaptureFrameTimings();
                timed=FrameTimingManager.GetLatestTimings(1,timings)>0;
            }
            samples.Add(new Sample{tick=tick,boxes=boxes,dt=1000*(now-previous),
                cpu=timed?timings[0].cpuFrameTime:0,gpu=timed?timings[0].gpuFrameTime:0,
                calls=Counter(draws),setPass=Counter(passes),tris=Counter(triangles),
                texture=Texture.currentTextureMemory});
            previous=now;
            if(now-start>=60)Finish();
        }

        static long Counter(ProfilerRecorder recorder)=>recorder.Valid&&recorder.Count>0?recorder.LastValue:-1;
        IEnumerator Record(int tick)
        {
            yield return new WaitForEndOfFrame();
            Texture2D image=null;
            try{
                image=ScreenCapture.CaptureScreenshotAsTexture();
                File.WriteAllBytes(Path.Combine(output,tick.ToString("D6")+".jpg"),image.EncodeToJPG(86));
            }finally{
                if(image)UnityEngine.Object.Destroy(image);
                pending=false;
            }
        }
        void Finish()
        {
            done=true;
            Dispose();
            using(var csv=new StreamWriter(Path.Combine(output,"frames.csv"))){
                csv.WriteLine("tick,boxes,elapsed_ms,cpu_ms,gpu_ms,draw_calls,setpass,triangles,texture_bytes");
                foreach(var s in samples)
                    csv.WriteLine(FormattableString.Invariant($"{s.tick},{s.boxes},{s.dt:F5},{s.cpu:F5},{s.gpu:F5},{s.calls},{s.setPass},{s.tris},{s.texture}"));
            }
            Debug.Log("VESSEL PROFILE COMPLETE");
        }
        public void Dispose()
        {
            if(!measuring)return;
            draws.Dispose();passes.Dispose();triangles.Dispose();measuring=false;
        }
    }
}
