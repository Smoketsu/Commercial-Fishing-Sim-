using Unity.Netcode;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The day's threat as the host sends it. Complete every time, so a lost one needs no repair.
    public struct ThreatImage : INetworkSerializeByMemcpy
    {
        public int Tick,Epoch;  // Host tick when it was sent, and the trial it belongs to.
        public Threat State;    // See Threat in Core.
    }

    // Shows the day's threat: the warning in words, its sound and, for sharks, the fins round the net.
    // Core/Threat.cs decides when it comes. NetHaul decides what the sharks do.
    public sealed partial class SeaTrial
    {
        ThreatImage threatSeen;     // Last state this screen received.
        float threatReceived;       // Unscaled time in seconds when it arrived.
        SharkView sharks;           // The fins. Built at the first shark warning.

        // Today's threat as this player knows it.
        Threat Menace=>threatSeen.Tick!=0 && threatSeen.Epoch==latest.Epoch?threatSeen.State:default;
        // Ticks left of its stage now. Runs on by itself between updates.
        float MenaceLeft=>Mathf.Max(0,Menace.Left-(Time.unscaledTime-threatReceived)/Motor.Dt);

        void RemoveThreat()
        {
            sharks?.Dispose();sharks=null;threatSeen=default;DropHarpoon();
        }
        // Practice and test companies only, like Drill. Sharks come as soon as a net or a squid line is out and no other danger is near.
        // Refused while sharks are already about.
        public bool SharkDrill()
        {
            if(returnClock.Active || !net.IsHost || company!=null && !company.Book.Testing || local==null ||
                sim.NetRig?.Catching!=true && sim.Fitted!=RailKit.Squid || sim.Threat.Stage==ThreatStage.Warning || sim.Threat.Stage==ThreatStage.Attack)return false;
            sim.Threat=Threat.Start(ThreatKind.Sharks,0);sim.Threat.Interest=0;
            return true;
        }
        // Host, once per tick.
        void ShareThreat()
        {
            if(sim.Threat.Kind==ThreatKind.None && Menace.Kind==ThreatKind.None)return;
            var was=Menace; // What everybody last heard.
            bool change=was.Stage!=sim.Threat.Stage || was.Losses!=sim.Threat.Losses || was.Hungry!=sim.Threat.Hungry ||
                was.Harpooner!=sim.Threat.Harpooner || was.Throws!=sim.Threat.Throws || was.Flight>0!=sim.Threat.Flight>0;
            if(!change && tick%50!=4)return; // Once a second is enough in between.
            var next=new ThreatImage{Tick=tick,Epoch=epoch,State=sim.Threat};
            ReadThreat(next);
            if(net.ConnectedClientsIds.Count>1)local.ThreatRpc(next);
        }
        public void ReadThreat(ThreatImage next)
        {
            if(next.Tick<=threatSeen.Tick || next.Epoch<latest.Epoch || next.Epoch<threatSeen.Epoch)return;
            bool first=threatSeen.Tick==0 || next.Epoch!=threatSeen.Epoch; // Joined or rejoined: what is over is not news.
            var was=first?default:threatSeen.State;
            threatSeen=next;threatReceived=Time.unscaledTime;
            var now=next.State;
            if(first){throwsHeard=now.Throws;harpoonView?.Restart();} // Earlier throws are no news either.
            if(now.Stage!=was.Stage)
            {
                if(now.Stage==ThreatStage.Over){if(!first && now.Sharks>0)Caption("Sharks moved off",3);} // The harpoon says it when it drove off the last one, see ShowHarpoon.
                else if(now.Stage!=ThreatStage.Quiet)
                {
                    PrepareDangerAudio();
                    warning.PlayOneShot(horn,now.Stage==ThreatStage.Warning?1:.57f);
                    Spot("Slap1",latest.Hull.Local(NetMiddle()),.9f,Bus.Environment,null);
                    Caption(now.Stage==ThreatStage.Warning?"Alarm · Sharks":Jigging?"Splashing at the lines":"Splashing at the net",3);
                }
            }
            if(!first && now.Losses>was.Losses && !Jigging) // A fouled line makes its own sound.
                Spot("Slap2",latest.Hull.Local(NetMiddle()),1,Bus.Environment,"Shark took a fish");
        }
        bool Jigging=>Rigged==RailKit.Squid; // The sharks are after squid, not a net.
        // Middle of the floats, world metres. The roller when no net is out. On a squid trip, beside a line.
        V NetMiddle()
        {
            if(Jigging)return JigMiddle(out _);
            if(netNow.Count==0)return latest.Hull.World(NetGear.Roller);
            V middle=V.Zero;
            for(int i=0;i<netNow.Count;i++)middle+=netNow.At(i).Top/netNow.Count;
            return middle;
        }
        // Words for the warning strip, or null. fill: share of the stage still left, or -1 for no bar.
        string ThreatNotice(out float fill)
        {
            fill=-1;
            var t=Menace;
            if(t.Kind!=ThreatKind.Sharks || t.Stage==ThreatStage.Quiet || t.Stage==ThreatStage.Over)return null;
            int seconds=Mathf.CeilToInt(MenaceLeft*Motor.Dt);
            string pack=t.Sharks==1?"One shark":t.Sharks==2?"Two sharks":"Sharks"; // Those that no harpoon has driven off.
            if(t.Stage==ThreatStage.Warning)
            {
                if(seconds==0)return pack+(Jigging?" about: lamps out or lines up":" behind: haul or cut the net");
                fill=MenaceLeft/Threat.Warning;
                return $"{pack} in {seconds}s: "+(Jigging?"lamps out or lines up":"get the net aboard");
            }
            fill=MenaceLeft/Threat.Longest;
            if(Jigging)return pack+" at the lines: put the lamps out"+(t.Losses>0?$"  {t.Losses} fouled":"");
            return pack+" at the net: "+(t.Hungry?"throw them a fish":"scoop fast")+(t.Losses>0?$"  {t.Losses} lost":"");
        }
        void ShowThreat()
        {
            var t=Menace;
            if(t.Kind!=ThreatKind.Sharks || t.Stage==ThreatStage.Quiet && sharks==null){sharks?.Hide();return;}
            if(sharks==null)sharks=new SharkView(view,ocean);
            bool wet=netNow.Count>0;              // Something hangs in the water for them to circle.
            var middle=Jigging?JigMiddle(out wet):NetMiddle();
            sharks.Show(t,MenaceLeft,middle.U(),wet,ocean,harpoonView!=null && harpoonView.Aloft?t.Struck-1:-1);
        }
    }
}
