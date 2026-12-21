using System;
using UnityEngine;
namespace Minnow.Longline
{
    public sealed partial class LineStation
    {
        CrewDrill script;
        BaitDrill rackTest;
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
            if(Array.IndexOf(flags,"-lineBait")>=0)rackTest=new BaitDrill();
            Application.runInBackground=true;
            recordingRun=Array.IndexOf(flags,"-lineCapture")>=0;
            deadline=Time.realtimeSinceStartupAsDouble+165;
            Connect(serverRun?(int)TestMode:-1);
        }

        Drill TestMode=>rackTest==null?Drill.Seabed:Drill.Baiting;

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
            if(Me!=(serverRun?1:2)||view.Mode!=TestMode){EndRun(false);return;}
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
                string label=rackTest==null?"script-haul-":"script-rack-";
                if(!GameViewEvidence.Begin(Eyes,label+(serverRun?"host":"guest"),()=>serverRun&&rackTest==null?Host.Gear:lastSnapshot))
                { EndRun(false);return; }
            }
            if(S.Tick<=seenTick)return;
            seenTick=S.Tick;
            Act act=rackTest!=null?rackTest.Read(S,Me):script.Read(S,Me);
            if(script.Disconnect)
            {
                Debug.Log($"Guest leaving tick={S.Tick} driver={S.Driver} load={S.Load}");
                reconnectAt=now+2;
                Exit();
                return;
            }
            if(rackTest!=null?rackTest.Complete:script.Complete)
            {
                // Leave time for the guest to receive its final ping echoed by the host.
                finishAt=now+(serverRun?3:1);
                return;
            }
            if(rackTest!=null)
            {
                slot=rackTest.Slot;
                // Look slightly across the shared rack so both pairs of hands stay visible.
                float z=S.Slot(slot).Z-Self.Pos.Z+(Me==1?.13f:-.13f);
                yaw=Mathf.LerpAngle(yaw,Mathf.Atan2(-.6f,z)*Mathf.Rad2Deg,.32f);
                pitch=39;
            }
            else
            {
                yaw=script.Yaw;
                pitch=script.Forward>0?22:30;
            }
            nearRail=Set.InReach(Self.Pos,Set.Control);
            nearTable=Set.InReach(Self.Pos,Set.Table);
            next=Context();
            Local.WalkRpc(S.Epoch,Self.Lease,++walk,0,script.Forward,yaw,pitch,false);
            if(act!=Act.None)
            {
                Debug.Log($"Seat {Me} tick={S.Tick} sends {act} hook={(rackTest!=null?slot:S.Next)+1} drive={S.Drive}");
                Send(act);
            }
        }

        void EndRun(bool success)
        {
            exiting=true;
            var s=S;
            // The guest exits first. Require the two-seat acknowledgement latched
            // while both were online, then recheck inventory at process exit.
            bool pass=success&&s!=null&&(rackTest!=null?rackTest.Complete&&rackTest.Balanced(s):script.Passed(s));
            var recorder=Eyes.GetComponent<GameViewEvidence>();
            if(recorder)recorder.Close();
            if(rackTest!=null)
                Debug.Log($"{(pass?"PASS":"FAIL")} tick={s?.Tick} baited={s?.Baited} loose={s?.Loose} repairs={s?.Repairs} "+
                    $"sharedTicks={rackTest.SharedTicks} shallow={rackTest.SawLoose} wrapped={rackTest.SawWrap}");
            else Debug.Log($"{(pass?"PASS":"FAIL")} tick={s?.Tick} returned={s?.Returned} iced={s?.Count(Cargo.Iced)} lost={s?.Lost} "+
                $"hold={script.Hold} neutral={script.Neutral} brake={script.Brake} relief={script.Relief} left={script.Left} rejoined={script.Rejoined} steady={script.Steady}");
            Application.Quit(pass?0:1);
        }
    }
}
