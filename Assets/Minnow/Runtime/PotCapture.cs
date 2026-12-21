using System;
using System.IO;
using System.Globalization;
using UnityEngine;

namespace Minnow.Pots
{
    // Only records the current Unity game backbuffer. No generated substitute frames.
    internal sealed class PotCapture : IDisposable
    {
        readonly bool host, enabled;
        StreamWriter log;
        string folder;
        readonly string root;
        int generation=-1, last=-1;
        double start, next;
        public PotCapture(bool host)
        {
            this.host=host;
            var args=Environment.GetCommandLineArgs();
            enabled=Array.IndexOf(args,"-nbCapture")>=0;
            int path=Array.IndexOf(args,"-nbCaptureRoot");
            if(path>=0 && path+1<args.Length)root=args[path+1];
        }
        public void Record(CrabHaulHost.Pose p, PotStation station, PotRun run)
        {
            if (!enabled || p.Generation<=0 || (generation==p.Generation && last==p.Tick)) return;
            double now=Time.realtimeSinceStartupAsDouble;
            if (generation!=p.Generation)
            {
                Dispose();
                generation=p.Generation;
                folder=Path.Combine(Application.persistentDataPath,"NB20",DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fff",CultureInfo.InvariantCulture)
                    +"-"+(host?"host":"client")+"-"+station+"-"+run+"-"+generation);
                if(!string.IsNullOrEmpty(root))
                {
                    folder=Path.Combine(root,(host?"host-":"client-")+generation);
                    if(Directory.Exists(folder)) throw new IOException("Use a fresh capture directory");
                }
                Directory.CreateDirectory(folder);
                log=new StreamWriter(Path.Combine(folder,"frames.csv")){AutoFlush=true};
                log.WriteLine("elapsed,tick,station,mode,brakeTick,releaseTick,railPeak,tablePeak,S,U,seated,secured,run,phase,scope,markerS,markerU,endTick,image");
                Debug.Log("NB20 capture "+folder);
                start=next=now;
            }
            if (now<next && !p.Done) return;
            last=p.Tick;
            next=now+1.0/30;
            string name=$"game-{p.Tick:D4}.png";
            ScreenCapture.CaptureScreenshot(Path.Combine(folder,name));
            log.WriteLine(FormattableString.Invariant($"{now-start:F6},{p.Tick},{station},{run},{p.BrakeTick},{p.LowerTick},{p.PeakRail:F3},{p.PeakTable:F3},{p.S:F5},{p.U:F5},{p.Seated},{p.Secured},{p.Generation},{p.Phase},{p.Paid:F4},{p.BuoyS:F3},{p.BuoyU:F3},{p.EndTick},{name}"));
            if (p.Done) Dispose();
        }
        public void Dispose() { log?.Dispose(); log=null; }
    }
}
