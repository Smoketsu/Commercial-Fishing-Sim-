#if UNITY_STANDALONE && !UNITY_EDITOR
using System;
using System.IO;
using UnityEngine;

namespace Minnow
{
    // Opt-in observer for a normal, interactive practice crew. No auto-host,
    // scripted controls, forced weather, render capture or gameplay changes.
    public sealed class StormProfile : MonoBehaviour
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Install()
        {
            if(Array.IndexOf(Environment.GetCommandLineArgs(),"-stormProfile")<0)return;
            var observer=new GameObject("Storm profile");
            DontDestroyOnLoad(observer);
            observer.AddComponent<StormProfile>();
        }

        struct Sample
        {
            public int tick,epoch,sea,weather,storm,miss,displayMiss,stations,drops,decals;
            public double ms,cpu,gpu;
        }
        readonly Sample[] samples=new Sample[32768];
        readonly FrameTiming[] timing=new FrameTiming[1];
        double muster=-1,start,previous=-1;
        int count,hostBase,displayBase;
        bool host;
        SeaTrial source;

        void LateUpdate()
        {
            var t=SeaTrial.Active;
            int crew=0;
            if(t && t.net && t.net.IsListening && t.ocean && Time.captureDeltaTime==0)
            {
                var snap=t.Latest;
                for(int i=0;i<6;i++)if(snap.At(i).Id!=0 && snap.At(i).Id!=SeaTrial.PracticeId)crew++;
            }
            if(crew!=6 || (muster>=0 && t!=source))
            {
                if(muster>=0)Debug.LogWarning("Storm profile discarded. Waiting for six players.");
                muster=previous=-1;count=0;source=null;
                return;
            }
            double now=Time.realtimeSinceStartupAsDouble;
            if(muster<0){muster=now;source=t;return;}
            if(now-muster<30)return;
            var ocean=t.ocean;
            if(previous<0)
            {
                host=t.net.IsHost;
                hostBase=ocean.Misses;displayBase=ocean.DisplayMisses;
                start=previous=now;
                return;
            }
            bool timed=FrameTimingManager.IsFeatureEnabled();
            if(timed)
            {
                FrameTimingManager.CaptureFrameTimings();
                timed=FrameTimingManager.GetLatestTimings(1,timing)>0;
            }
            var fx=ocean.contact;
            var state=t.Latest;
            samples[count++]=new Sample{
                tick=state.Tick,epoch=state.Epoch,sea=ocean.SeaState,weather=ocean.Weather,
                storm=state.Risk.Storm?1:0,ms=(now-previous)*1000,
                cpu=timed?timing[0].cpuFrameTime:0,gpu=timed?timing[0].gpuFrameTime:0,
                miss=ocean.Misses-hostBase,displayMiss=ocean.DisplayMisses-displayBase,
                stations=fx?fx.Stations:0,drops=fx?fx.Drops:0,decals=fx?fx.ActiveDecals:0};
            previous=now;
            if(now-start<60 && count<samples.Length)return;
            enabled=false;
            try{Save(now-start);}
            catch(Exception e){Debug.LogException(e);}
        }

        void Save(double elapsed)
        {
            string role=host?"host":"guest";
            string folder=Path.Combine(Application.persistentDataPath,"MinnowProfiles");
            Directory.CreateDirectory(folder);
            string path=Path.Combine(folder,$"Storm-{role}-{Guid.NewGuid():N}.csv");
            var times=new double[count];
            int spikes=0;
            double storm=0;
            using(var csv=new StreamWriter(path))
            {
                csv.WriteLine("tick,epoch,sea,weather,storm,elapsed_ms,cpu_ms,gpu_ms,local_water_misses,display_misses,stations,drops,decals");
                for(int i=0;i<count;i++)
                {
                    var a=samples[i];
                    times[i]=a.ms;
                    if(a.ms>50)spikes++;
                    if(a.storm!=0)storm+=a.ms;
                    csv.WriteLine(FormattableString.Invariant($"{a.tick},{a.epoch},{a.sea},{a.weather},{a.storm},{a.ms:F5},{a.cpu:F5},{a.gpu:F5},{a.miss},{a.displayMiss},{a.stations},{a.drops},{a.decals}"));
                }
            }
            Array.Sort(times);
            double Rank(int n)=>times[(n*count+99)/100-1];
            Debug.Log($"Storm profile {path} elapsed={elapsed:F2}s wet={storm/1000:F2}s fps={count/elapsed:F2} p95={Rank(95):F2}ms p99={Rank(99):F2}ms over50={spikes}");
            if(elapsed<60)Debug.LogWarning("Storm profile buffer full before 60 s. Incomplete run.");
        }
    }
}
#endif
