using System;
using UnityEngine;
namespace Minnow.Longline
{
    public sealed partial class LineStation
    {
        CrewDrill script;
        bool serverRun, recordingRun, exiting;
        double deadline, reconnectAt, finishAt;
        int seenTick = -1;
        Set lastSnapshot;
        void Start()
        {
            var flags=Environment.GetCommandLineArgs();
            serverRun=Array.IndexOf(flags,"-lineHost")>=0;
            if(!serverRun&&Array.IndexOf(flags,"-lineJoin")<0)return;
            script=new CrewDrill();
            Application.runInBackground=true;
            recordingRun=Array.IndexOf(flags,"-lineCapture")>=0;
            deadline=Time.realtimeSinceStartupAsDouble+165;
            Connect(serverRun?(int)Drill.Seabed:-1);
        }

        void ScriptFrame()
        {
            if(exiting)return;
            double now=Time.realtimeSinceStartupAsDouble;
            if(now>deadline){EndRun(false);return;}
            if(finishAt>0)
            {
                if(now>=finishAt)EndRun(true);
                return;
            }
            if(reconnectAt>0)
            {
                if(now>=reconnectAt&&!Net.IsListening&&!Net.ShutdownInProgress)
                {
                    reconnectAt=0;
                    Connect(-1);
                }
                return;
            }
            if(!Local||!Local.IsSpawned||S==null)return;
            if(Me!=(serverRun?1:2)||view.Mode!=Drill.Seabed){EndRun(false);return;}
            lastSnapshot=S;
            if(serverRun&&!ready)
            {
                if(seenTick<0){Debug.Log("Longline host listening on loopback");seenTick=0;}
                if(!Host.Gear.Crew[2].Online)return;
                ready=true;
            }
            if(recordingRun)
            {
                recordingRun=false;
                if(!GameViewEvidence.Begin(Eyes,serverRun?"script-host":"script-guest",()=>serverRun?Host.Gear:lastSnapshot))
                { EndRun(false);return; }
            }
            if(S.Tick<=seenTick)return;
            seenTick=S.Tick;
            Act act=script.Read(S,Me);
            if(script.Disconnect)
            {
                Debug.Log($"Guest leaving tick={S.Tick} driver={S.Driver} load={S.Load}");
                reconnectAt=now+2;
                Exit();
                return;
            }
            if(script.Complete)
            {
                // Leave time for the guest to receive its final ping echoed by the host.
                finishAt=now+(serverRun?3:1);
                return;
            }
            yaw=script.Yaw;
            pitch=script.Forward>0?22:30;
            nearRail=Set.InReach(Self.Pos,Set.Control);
            nearTable=Set.InReach(Self.Pos,Set.Table);
            next=Context();
            Local.WalkRpc(S.Epoch,Self.Lease,++walk,0,script.Forward,yaw,pitch,false);
            if(act!=Act.None)
            {
                Debug.Log($"Seat {Me} tick={S.Tick} sends {act} hook={S.Next+1} drive={S.Drive}");
                Send(act);
            }
        }

        void EndRun(bool success)
        {
            exiting=true;
            var s=S;
            bool pass=success&&s!=null&&script.Passed(s);
            var recorder=Eyes.GetComponent<GameViewEvidence>();
            if(recorder)recorder.Close();
            Debug.Log($"{(pass?"PASS":"FAIL")} tick={s?.Tick} returned={s?.Returned} iced={s?.Count(Cargo.Iced)} lost={s?.Lost} "+
                $"hold={script.Hold} neutral={script.Neutral} brake={script.Brake} relief={script.Relief} left={script.Left} rejoined={script.Rejoined} steady={script.Steady}");
            Application.Quit(pass?0:1);
        }
    }
}
