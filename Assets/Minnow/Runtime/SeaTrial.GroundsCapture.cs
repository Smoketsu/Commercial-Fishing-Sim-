#if DEVELOPMENT_BUILD
using System;
using System.Collections;
using System.IO;
using UnityEngine;

namespace Minnow
{
    // Two standalone development players. Each owns its own camera, UI and
    // network peer. No camera duplication, plot injection or host-side guest.
    public sealed partial class SeaTrial
    {
        GroundsCrew groundsCrew;
        int promptFrame=-1,firstTick=-1;
        bool captainTake;
        string takeDir;
        int TakeTick=>firstTick<0 ? -1:latest.Tick-firstTick;

        Command GroundsInput(int seq)
        {
            var self=latest.Get(Me);
            if(firstTick<0 || self.Id==0 || latest.Epoch!=1 || !latest.Fishing.Port.Moving)
                return new Command{Seq=seq};
            var cmd=groundsCrew.Step(seq,TakeTick,self,latest.Hull,latest.Throttle,plot,chartOpen);
            yaw=cmd.Yaw;pitch=cmd.Pitch;
            if(groundsCrew.TakeWheel)local.UseRpc(ActionKey.Use);
            if(!captainTake)
            {
                HoldChart(cmd.Panel==1,self);
                if(groundsCrew.Edit.HasValue)Submit(groundsCrew.Edit.Value);
            }
            return cmd;
        }

        static string TakeOption(string[] args,string name)
        {
            int i=Array.IndexOf(args,name);
            return i<0 || i+1>=args.Length ? null:args[i+1];
        }
        void EndTake(string reason)
        {
            Debug.Log("[Grounds] "+reason);
            File.WriteAllText(Path.Combine(takeDir,"result.txt"),reason);
            Application.Quit(reason=="complete"?0:2);
        }
        IEnumerator Start()
        {
            if(Application.isEditor)yield break;
            string[] args=Environment.GetCommandLineArgs();
            string seat=TakeOption(args,"-groundsSeat");
            if(seat!="Captain" && seat!="Navigator")yield break;
            string root=TakeOption(args,"-groundsTake");
            if(string.IsNullOrEmpty(root) || !Directory.Exists(root) ||
               !ushort.TryParse(TakeOption(args,"-groundsPort"),out var udp) || udp<1024)
            {Debug.LogError("Invalid grounds take directory or port");Application.Quit(2);yield break;}
            takeDir=Path.Combine(root,seat);
            if(Directory.Exists(takeDir)){Debug.LogError("Use a fresh grounds take");Application.Quit(2);yield break;}
            Directory.CreateDirectory(takeDir);
            captainTake=seat=="Captain";
            groundsCrew=new GroundsCrew(captainTake);
            QualitySettings.vSyncCount=0;
            Application.targetFrameRate=60;
            yield return null;
            if(running || net.IsListening || company!=null){EndTake("expected idle practice menu");yield break;}
            port=joinPort=udp.ToString();address="127.0.0.1";
            if(captainTake){testSeed=GroundsCrew.Seed.ToString();DynamicTrial();}
            else Connect(false);
            if(!running){EndTake(status);yield break;}
            float until=Time.realtimeSinceStartup+100;
            bool ready=false;
            while(latest.Epoch==0)
            {
                if(!running || Time.realtimeSinceStartup>until){EndTake("pairing failed "+status);yield break;}
                if(captainTake && !ready && latest.A.Id==Me && local!=null)
                {
                    File.WriteAllText(Path.Combine(takeDir,"ready"),port);
                    ready=true;
                }
                if(captainTake && ready && latest.B.Id!=0 && epoch==0)
                {
                    // Once only. Reset practice after joining so shader warmup
                    // and different player startup times cannot age the school.
                    ResetTrial();
                    vessel.body.position=GroundsCrew.StartPoint(sim.Grounds).U()+Vector3.up*.8f;
                    vessel.body.rotation=Quaternion.Euler(0,GroundsCrew.Heading,0);
                    previous=vessel.Pose;
                }
                yield return null;
            }
            if(latest.B.Id==0 || (captainTake?latest.A.Id:latest.B.Id)!=Me ||
               !latest.Fishing.Port.Moving || latest.DayClock!=0 || company!=null)
            {EndTake("wrong crew or practice");yield break;}
            firstTick=latest.Tick;
            until=Time.realtimeSinceStartup+90;
            var afterUI=new WaitForEndOfFrame();
            float next=0;
            int frame=0;
            string result="timed out";
            using(var log=new StreamWriter(Path.Combine(takeDir,"frames.csv")))
            {
                log.AutoFlush=true;
                log.WriteLine("frame,utcTicks,tick,helm,nav,prompt,open,confidence,passes,mark,route,revision,released,routeXcm,routeZcm");
                while(Time.realtimeSinceStartup<until && TakeTick<2300)
                {
                    yield return afterUI;
                    if(!running || latest.Epoch!=1 || latest.B.Id==0 || latest.C.Id!=0)
                    {result="crew or epoch changed";break;}
                    float now=Time.realtimeSinceStartup;
                    if(now<next)continue;
                    next=Mathf.Max(now,next+1f/20f);
                    long stamp=DateTime.UtcNow.Ticks;
                    var picture=ScreenCapture.CaptureScreenshotAsTexture();
                    if(!picture){result="frame readback failed";break;}
                    try {File.WriteAllBytes(Path.Combine(takeDir,$"{frame:D5}.jpg"),picture.EncodeToJPG(92));}
                    finally {Destroy(picture);}
                    var e=plot.Focus;
                    log.WriteLine($"{frame},{stamp},{latest.Tick},{(latest.Pilot==latest.A.Id?1:0)},{latest.Panel.Navigator},"+
                        $"{(promptFrame==Time.frameCount?1:0)},{(chartOpen?1:0)},{e.Progress},{e.Passes},"+
                        $"{plot.MarkNumber},{plot.Route.Count},{plot.Revision},{(groundsCrew.Released?1:0)},"+
                        $"{(int)(plot.Route.A.X*100)},{(int)(plot.Route.A.Z*100)}");
                    frame++;
                    // Both peers must observe the release and retained flag.
                    if(groundsCrew.RouteAt>=0 && TakeTick-groundsCrew.RouteAt>=375 &&
                        latest.Panel.Navigator==0 && (captainTake || groundsCrew.Released) && plot.MarkNumber!=0)
                    {
                        result="complete";
                        break;
                    }
                }
            }
            if(result=="complete")
            {
                File.WriteAllText(Path.Combine(takeDir,"finished"),frame.ToString());
                string peerDone=Path.Combine(root,captainTake?"Navigator":"Captain","finished");
                while(!File.Exists(peerDone) && Time.realtimeSinceStartup<until)yield return null;
                if(!File.Exists(peerDone))result="peer did not finish";
            }
            EndTake(result);
        }
    }
}
#endif
