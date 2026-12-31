using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Bounded, independent of WorldRpc. Every motion packet is a complete baseline.
    // 5 x 8 endpoint pairs, no managed buffers or scene references on the wire.
    public struct NetImage : INetworkSerializeByMemcpy
    {
        public struct Pair {public V Top,Lead;}
        struct Row
        {
            public Pair a,b,c,d,e,f,g,h;
            public Pair Get(int i)=>i switch {0=>a,1=>b,2=>c,3=>d,4=>e,5=>f,6=>g,_=>h};
            public void Put(int i,Pair p)
            {
                switch(i)
                {
                    case 0:a=p;break;case 1:b=p;break;case 2:c=p;break;case 3:d=p;break;
                    case 4:e=p;break;case 5:f=p;break;case 6:g=p;break;default:h=p;break;
                }
            }
        }
        Row r0,r1,r2,r3,r4;
        public int Tick,Epoch,Revision,Count;
        public ulong Owner;
        public NetDrive Drive;
        // Slack occupies the remaining byte before Length. Same 1,000-byte image.
        public byte Relief,InReach,Slack;
        public float Length,Load,Speed;
        // What the winch does and how much net is out. The clutch and the link have their own words, see Trouble.
        public string MotorLabel=>Drive switch
        {
            NetDrive.Paying=>$"Paying out  {Length:F0} m",
            NetDrive.Recovering=>$"Hauling  {Length:F0} m",
            NetDrive.Stopped=>$"Winch stopped  {Length:F0} m",
            NetDrive.Cut=>"Net cut",
            _=>$"{Length:F0} m out"
        };
        // What is wrong with the net and what to do, or null. stale: nothing has come from the host for a while.
        public string Trouble(bool stale)=>stale?"No signal from the winch":Relief!=0?"Net is slipping: slow the boat":Load>3500?"Net pulls hard: slow the boat":null;
        public Pair At(int i)
        {
            int j=i%8;
            return (i/8) switch {0=>r0.Get(j),1=>r1.Get(j),2=>r2.Get(j),3=>r3.Get(j),_=>r4.Get(j)};
        }
        public static NetImage Capture(NetGear rig,int tick,int epoch)
        {
            var image=new NetImage{Tick=tick,Epoch=epoch,Revision=rig.Revision,Count=rig.Count,
                Owner=rig.Owner,Drive=rig.Drive,Length=rig.Length,Load=rig.Load,Speed=rig.Speed,
                Relief=(byte)(rig.Relief?1:0),InReach=(byte)(rig.ReturnTicks==50?1:0),
                Slack=(byte)(rig.Piled?1:0)};
            for(int i=0;i<rig.Count;i++)
            {
                int j=i%8;
                var p=new Pair{Top=rig.Top(i),Lead=rig.Lead(i)};
                switch(i/8)
                {
                    case 0:image.r0.Put(j,p);break;case 1:image.r1.Put(j,p);break;
                    case 2:image.r2.Put(j,p);break;case 3:image.r3.Put(j,p);break;
                    default:image.r4.Put(j,p);break;
                }
            }
            return image;
        }
    }

    public sealed partial class SeaTrial
    {
        bool netPractice;
        NetRigView netRigView;
        NetImage netLast,netNow;
        float netReceived;
        float winchPress;       // When this player last pressed the winch button, in seconds since the game started.
        // A guest has heard nothing of the net for a while.
        bool NetStale=>!net.IsServer && Time.unscaledTime-netReceived>.45f;
        // The button has been down longer than an order takes to reach the host and come back.
        bool WinchHeld=>Mouse.current!=null && Mouse.current.leftButton.isPressed && Time.unscaledTime-winchPress>.5f;
        // The net is on the port rail, in practice or because the company fitted it.
        bool NetAboard=>Rigged==RailKit.Net;
        bool AtNetControl=>NetAboard && netNow.Owner==Me && netNow.Epoch==latest.Epoch;
        int askedNet=-1; // Revision on this player's screen when they last ordered to take the winch.
        // The order has gone out and no answer is on the screen yet. The host may obey this player's keys already.
        bool AskedNet
        {
            get
            {
                if(!NetAboard || netNow.Owner!=0 || netNow.Revision!=askedNet || netNow.Epoch!=latest.Epoch)return false;
                var self=latest.Get(Me);return NetGear.Reach(self,false) && NetHandsFree(self);
            }
        }
        public NetImage LatestNet=>netNow;
        public void HostNetTrial()
        {
            dynamicPractice=false;
            Connect(true,false,true);
        }
        void RemoveNet()
        {
            ReleaseWinchAudio();
            RemoveHaul();RemoveThreat();RemoveKraken();RemoveRaid();RemoveSlap();
            netRigView?.Dispose();netRigView=null;
            netLast=netNow=default;netPractice=false;
            sim.FitNet(false);
        }
        // by: how often the sender has pressed the left button, see NetGear.Request.
        public void HandleNet(ulong id,NetOrder order,int revision,int seenEpoch,int by=0)
        {
            if(!NetAboard || !net.IsServer || !Sailing || returnClock.Active || seenEpoch!=epoch)return;
            sim.NetRequest(id,order,revision,by);
        }
        void ShareNet()
        {
            if(!NetAboard || sim.NetRig==null)return;
            bool change=netNow.Tick==0 || netNow.Epoch!=epoch || netNow.Revision!=sim.NetRig.Revision;
            var image=NetImage.Capture(sim.NetRig,tick,epoch);
            ReadNet(image);
            if(net.ConnectedClientsIds.Count<2)return;
            if(change)local.NetChangeRpc(image);
            else if(tick%5==0)local.NetMotionRpc(image);
        }
        public void ReadNet(NetImage image)
        {
            if(!NetAboard || image.Tick<=netNow.Tick || image.Epoch<latest.Epoch ||
               image.Epoch<netNow.Epoch || image.Count<0 || image.Count>NetGear.MaxNodes)return;
            netLast=netNow;
            netNow=image;
            netReceived=Time.unscaledTime;
        }
        void ShowNet()
        {
            if(netNow.Epoch!=latest.Epoch || netNow.Tick==0)
            {netRigView?.Hide();return;}
            if(netRigView==null)netRigView=new NetRigView(view);
            float period=Mathf.Max(1,netNow.Tick-netLast.Tick)*Motor.Dt;
            float blend=netLast.Epoch!=netNow.Epoch || netLast.Tick==0 ? 1 :
                Mathf.Clamp01((Time.unscaledTime-netReceived)/period);
            netRigView.Show(in netLast,in netNow,blend);
            if(netNow.Owner==0)return;
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);
                if(s.Id!=netNow.Owner || s.Mode!=Mode.Deck || !NetGear.Reach(s,false))continue;
                if(s.Id!=Me)
                    view.ReachRod(i,netRigView.RailGrip,netRigView.ThrottleGrip);
            }
        }

        // X beside a running winch stops it, whatever this player has in their hands. True when it did.
        bool NetStop(Sailor self,Keyboard k)
        {
            if(!NetAboard || netNow.Tick==0 || netNow.Epoch!=latest.Epoch || !Application.isFocused || !k.xKey.wasPressedThisFrame ||
               netNow.Drive==NetDrive.Stopped || netNow.Drive==NetDrive.Cut || !NetGear.Reach(self,false))return false;
            local.NetOrderRpc(NetOrder.Stop,netNow.Revision,latest.Epoch,winch.Presses);
            return true;
        }
        bool NetInput(Sailor self,Keyboard k,Mouse mouse)
        {
            if(!NetAboard || netNow.Tick==0 || netNow.Epoch!=latest.Epoch || !Application.isFocused)return false;
            void Send(NetOrder order)=>local.NetOrderRpc(order,netNow.Revision,latest.Epoch,winch.Presses);
            bool near=NetGear.Reach(self,false);
            bool aimed=near && NetGear.Reach(self,true);
            if(near && k.xKey.wasPressedThisFrame && netNow.Drive==NetDrive.Stopped) // NetStop has stopped a running one.
            {
                if(aimed && k.leftShiftKey.isPressed)Send(NetOrder.Cut);
                return true;
            }
            if(AtNetControl)
            {
                if(raised)CancelPass(); // Raised hands would keep the left button from the host.
                if(mouse!=null && mouse.leftButton.wasPressedThisFrame)winchPress=Time.unscaledTime;
                // While the guest still sees the old owner image, keep routing
                // grip release to the crew handler and suppress new motor orders.
                if(activeGesture!=0 || self.Holding)
                {
                    CrewInput(self,k,mouse);
                    return true;
                }
                if(k.eKey.wasPressedThisFrame || k.eKey.isPressed)
                {
                    var target=Focus(self);
                    if(CrewRules.Rescue(target))
                    {
                        StartGrip(self,target);
                        return true;
                    }
                    if(k.eKey.wasPressedThisFrame){Send(CanHook?NetOrder.Hook:NetOrder.Release);return true;}
                }
                if(mouse!=null)
                {
                    var order=winch.Order(netNow.Drive,out int by);
                    if(order!=null)local.NetOrderRpc(order.Value,netNow.Revision,latest.Epoch,by);
                }
                return true;
            }
            if(aimed && k.eKey.wasPressedThisFrame && netNow.Drive!=NetDrive.Cut &&
               !CrewRules.Rescue(Focus(self)) && NetHandsFree(self) && FishInHand==0)
            {
                EndGrip();CancelPass();
                if(CanHook)Send(NetOrder.Hook);
                else if(netNow.Owner==0){askedNet=netNow.Revision;Send(netNow.Drive==NetDrive.Stopped ? NetOrder.ResetStop : NetOrder.Claim);}
                return true;
            }
            return false;
        }
        bool NetHandsFree(Sailor s)=>CrewRules.Available(s,latest.Box.Owner,latest.Line.User) &&
            !latest.Fishing.Busy(s.Id) && s.Patch==0 && activeGesture==0;
        string NetHint(Sailor self,string fallback)
        {
            if(netNow.Epoch!=latest.Epoch || netNow.Tick==0 || self.Holding)return fallback;
            if(AtNetControl)
                return CanHook ? "E  Hook marker    RMB  Brake" : "RMB  Brake    E  Leave";
            if(!NetGear.Reach(self,false))return fallback;
            if(netNow.Drive==NetDrive.Cut)return NetFishing ? "Net cut. Rigging the spare":"Net cut. Host can press F8";
            if(!NetGear.Reach(self,true))return string.IsNullOrEmpty(fallback) ? "Face the winch lever" : fallback;
            if(FishInHand>0)return fallback;
            if(CanHook && NetHandsFree(self))return "E  Hook marker";
            if(netNow.Owner!=0)return NameOf(netNow.Owner)+" at winch";
            if(!NetHandsFree(self))return fallback;
            if(netNow.Drive==NetDrive.Stopped)return netNow.Count>0 ?
                "E  Reset & take winch    Shift + X  Cut net" : "E  Reset & take winch";
            return "E  Take winch";
        }
        void NetHud(Sailor self,float w,bool rescue,bool summary)
        {
            if(chartOpen || wheel || netNow.Tick==0 || latest.Epoch!=netNow.Epoch || latest.Fishing.Busy(Me))return;
            bool stale=NetStale;
            float width=Mathf.Min(362,w-32);
            void Row(float y,string text,Color tint,DeckIcon icon=DeckIcon.None){Tile(16,y,width,32,text,tint,icon,17);}
            if(summary) // The readings, only while Tab is held.
            {
                if(stale)Row(16,netNow.Trouble(true),honey,DeckIcon.Alert);
                else Row(16,(netNow.Owner==0 ? "Winch free" : Tagged(netNow.Owner," on winch",145))+$"    {netNow.Length:F1} m    {netNow.Load*.001f:F1} kN",seaGlass,DeckIcon.Net);
                return;
            }
            Row(16,netNow.MotorLabel,netNow.Drive==NetDrive.Stopped?honey:seaGlass,DeckIcon.Net);
            bool tips=HaulNow!=null; // The tip on the right already says what to do, so this side only shows the winch.
            string trouble=netNow.Trouble(stale);
            string cue=trouble ?? (tips ? null : netNow.Slack!=0 ? "Net piling up: speed up" : netNow.InReach!=0 ? "Marker alongside" : null);
            if(cue!=null)Row(53,cue,trouble!=null || netNow.Slack!=0?honey:seaGlass,trouble!=null || netNow.Slack!=0?DeckIcon.Alert:DeckIcon.None);
            float next=cue==null?53:90; // Top of the line for the keys.
            if(!stale && !tips && !rescue && AtNetControl && activeGesture==0 && !self.Holding)
                Row(next,"LMB  Pay out    Shift + LMB  Haul    X  Stop",seaGlass);
            else if(NetGear.Reach(self,false) && netNow.Drive!=NetDrive.Stopped && netNow.Drive!=NetDrive.Cut)
                Row(next,"X  Emergency stop",honey);
            else if(!stale && !tips && cue==null && netNow.Owner==0 && netNow.Count==0 && netNow.Drive==NetDrive.Brake)
                Row(next,"Winch lever: left rear corner",seaGlass);
        }
    }
}
