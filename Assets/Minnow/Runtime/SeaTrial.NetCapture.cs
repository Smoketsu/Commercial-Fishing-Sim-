#if DEVELOPMENT_BUILD || UNITY_EDITOR
using System;
using System.Collections;
using System.IO;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Explicitly opted-in development-player rehearsal. Host and guest run the
    // ordinary NGO connection, command window, vessel, solver and first-person HUD.
    public sealed partial class SeaTrial
    {
        bool netReady,checkedNetArgs,netScript,netPilot,netRescue,netStaged,netFell,netCaught,netDone;
        int netEndTick,netPairEpoch=-1,netFrames;
        float netStartTime,netSpread;
        string netOutput;
        NetDrill netRun;
        NetTrialTrack netTrack;

        bool UpdateNetTrial()
        {
            if(!checkedNetArgs)
            {
                checkedNetArgs=true;
                if(Application.isEditor)return false;
                var args=Environment.GetCommandLineArgs();
                int i=Array.IndexOf(args,"-net111");
                if(i<0 || i+2>=args.Length)return false;
                string mode=args[i+1];
                if(mode!="pilot" && mode!="deck" && mode!="record")return false;
                netOutput=Path.GetFullPath(args[i+2]);
                Directory.CreateDirectory(netOutput);
                netRun=new NetDrill();
                netPilot=mode=="pilot";
                netRescue=Array.IndexOf(args,"-net111Rescue")>=0;
                netScript=mode!="record";
                netStartTime=Time.realtimeSinceStartup;
                if(netScript)
                {
                    if(!netPilot && Array.IndexOf(args,"-net111Sound")>=0)
                        netTrack=eyes.gameObject.AddComponent<NetTrialTrack>();
                    port=joinPort="17771";
                    dynamicPractice=false;
                    QualitySettings.vSyncCount=0;
                    Application.targetFrameRate=netPilot ? 30:60;
                    Connect(netPilot,false,true);
                }
                StartCoroutine(NetFrames());
            }
            if(netRun==null)return false;
            if(netDone)return true;
            if(!netScript)return false;
            if(Time.realtimeSinceStartup-netStartTime>(netRescue?95:420))
                FinishNetTrial(false,"timeout "+status);
            return true;
        }

        void FinishNetTrial(bool pass,string reason)
        {
            if(netDone)return;
            netDone=true;
            if(netTrack)netTrack.Close();
            string result=FormattableString.Invariant(
                $"{(pass?"PASS":"FAIL")} {reason} seat={Me} tick={netNow.Tick} peak={netRun.Maximum:F3} full={netRun.Full} hauling={netRun.Hauling} recovered={netRun.Recovered} spread={netSpread:F2} rescue={netCaught} frames={netFrames} length={netNow.Length:F3} drive={netNow.Drive}");
            Debug.Log("NET111 "+result);
            File.WriteAllText(Path.Combine(netOutput,"result.txt"),result);
            if(netScript)Application.Quit(pass?0:1);
        }

        void DriveNetTrial(ref Command c)
        {
            if(netDone || netNow.Tick==0 || latest.Tick==0 || netNow.Epoch!=latest.Epoch)return;
            if(netPilot && !netStaged)
            {
                if(!netReady)
                {
                    File.WriteAllText(Path.Combine(netOutput,"ready.txt"),"Listening");
                    netReady=true;
                }
                if(sim.Crew[1].Id==0)return;
                sim.Crew[0].Board(Deck.Pilot);
                sim.Crew[1].Board(NetDrill.Feet);
                local.UseRpc(ActionKey.Use);
                netStaged=true;
            }
            if(!netStaged && latest.Pilot!=0 && V.Distance(latest.Get(Me).Pos,NetDrill.Feet)<.1f)
                netStaged=true;
            if(!netStaged)return;
            if(netPairEpoch<0)netPairEpoch=latest.Epoch;
            if(netPairEpoch!=latest.Epoch || netNow.Drive==NetDrive.Cut)
            {FinishNetTrial(false,"reset or cut");return;}
            int now=netNow.Tick;
            netRun.Observe(now,netNow.Length,netNow.Drive,netNow.Count);
            if(!netRun.Full && netNow.Count>0)
                netSpread=Mathf.Max(netSpread,V.Distance(latest.Hull.World(NetGear.Roller),netNow.At(0).Top));
            if(netRescue && netNow.Length>=8 && !netFell && netPilot)
            {
                local.UseRpc(ActionKey.Use);
                ref var mate=ref sim.Crew[0];
                mate.Board(Deck.Landing);
                mate.Mode=Mode.Stagger;
                mate.Velocity=-V.UnitZ*2.3f;
                netFell=true;
            }
            if(netPilot)
            {
                if(!netRescue && netNow.Owner!=0)
                    NetDrill.Steer(ref c,latest.Hull,latest.Throttle,netNow.Length,netRun.Full);
            }
            else
            {
                var self=latest.Get(Me);
                bool survey=netNow.Length>5 && (!netRun.Hauling || netNow.Length>6);
                // Look out along the wet headline, then back to the controls.
                float sweep=survey ? .5f-.5f*Mathf.Cos((netNow.Length-5)*.185f):0;
                float azimuth=survey ? 232-46*sweep:239;
                float depression=survey ? 24-12*sweep:38;
                if(netRescue && netNow.Length>3){azimuth=150;depression=24;}
                c.Yaw=yaw=Mathf.MoveTowardsAngle(yaw,azimuth,2.2f);
                c.Pitch=pitch=Mathf.MoveTowards(pitch,depression,1.5f);
                if(netRescue && (netFell || CrewRules.Rescue(Focus(self))))
                {
                    if(!netFell && AtNetControl)
                    {
                        netFell=true;
                        StartGrip(self,Focus(self));
                    }
                    if(activeGesture!=0)
                    {
                        if(self.Holding && self.Lift>=CrewRules.LiftTicks && netCaught)EndGrip();
                        else c.Keys=Buttons.Grip;
                    }
                }
                else if(NetGear.Reach(self,true) || AtNetControl)
                {
                    var order=netRun.Operate(ref c,now,AtNetControl,netNow.Drive,netNow.Load,netNow.Relief!=0);
                    if(order.HasValue)local.NetOrderRpc(order.Value,netNow.Revision,latest.Epoch,sequence);
                }
            }
            if(netRescue && latest.A.Mode==Mode.Held && latest.B.Holding && latest.B.Rescue!=0 &&
                netNow.Owner==0 && netNow.Drive==NetDrive.Brake)netCaught=true;
            bool success=netRescue ? netCaught && latest.A.Mode==Mode.Deck && !latest.B.Holding :
                netRun.Recovered && netSpread>15 && netNow.Load==0 && latest.Pilot==latest.A.Id && netNow.Owner==latest.B.Id;
            if(success && netEndTick==0)netEndTick=now;
            // Once the complete phase is observed, allow the guest to save its
            // last frames and disconnect before the host closes.
            if(netEndTick!=0 && now-netEndTick>(netPilot?300:110))
                FinishNetTrial(true,netRescue?"stumble and rescue":"110 m and back");
        }

        IEnumerator NetFrames()
        {
            var end=new WaitForEndOfFrame();
            var clock=System.Diagnostics.Stopwatch.StartNew();
            double next=0;
            var csv=Path.Combine(netOutput,"frames.csv");
            File.WriteAllText(csv,"frame,seconds,tick,epoch,length,drive,load,count,owner,pilot,slip,pile,marker,yaw,pitch,peakSpread\n");
            while(!netDone)
            {
                yield return end;
                if(netDone)yield break;
                if(!netPractice || netNow.Tick==0 || netNow.Epoch!=latest.Epoch || latest.Get(Me).Id==0)continue;
                if(netScript && !netStaged)continue;
                double time=clock.Elapsed.TotalSeconds;
                if(time<next)continue;
                next=Math.Max(next+1.0/15,time);
                if(!netPilot)
                {
                    if(netFrames==0 && netTrack)netTrack.Begin(netOutput);
                    var frame=ScreenCapture.CaptureScreenshotAsTexture();
                    try
                    {
                        File.WriteAllBytes(Path.Combine(netOutput,netFrames.ToString("D6")+".jpg"),frame.EncodeToJPG(87));
                    }
                    finally {Destroy(frame);}
                }
                string line=FormattableString.Invariant(
                    $"{netFrames},{time:F6},{netNow.Tick},{netNow.Epoch},{netNow.Length:F4},{netNow.Drive},{netNow.Load:F1},{netNow.Count},{netNow.Owner},{latest.Pilot},{netNow.Relief},{netNow.Slack},{netNow.InReach},{yaw:F2},{pitch:F2},{netSpread:F2}\n");
                File.AppendAllText(csv,line);
                netFrames++;
                if(!netScript && time>600)yield break;
            }
        }
    }
}
#endif
