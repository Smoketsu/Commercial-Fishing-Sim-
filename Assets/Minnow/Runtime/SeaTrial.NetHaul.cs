using System;
using System.Linq;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Catching fish with Tin Minnow's net. SeaTrial.Net.cs runs the winch and draws the net.
    // This file steps NetHaul on the host, shares the catch with guests, and shows keys and prompts away from the lever.
    public sealed partial class SeaTrial
    {
        NetHaul haul;                         // Host only. The live kit of the current trip, null when no fishing net is fitted.
        HaulState haulSeen=new HaulState();   // What this screen knows about the catch.
        NetCatchView haulView;                // Fish, scoop and boxes. Built the first time the catch is seen.
        bool haulChanged;                     // An order was accepted since the last packet.
        HaulPhase sentPhase,heardPhase;       // Phase in the last reliable packet, and the last one this screen made a sound for.
        int heardScoop,heardIced,heardBoxes;  // Fish in the scoop, fish iced and boxes latched when this screen last made a sound.

        // A net that catches fish is aboard. The plain winch practice has its own network version and no fish.
        bool NetFishing=>NetAboard && net.NetworkConfig.ProtocolVersion!=NetPracticeProtocol;
        // The current catch state, or null when there is none for this trip.
        HaulState HaulNow=>NetFishing && haulSeen.Tick!=0 && haulSeen.Sea==latest.Epoch?haulSeen:null;
        int FishInHand{get{int seat=LineSeat();var s=HaulNow;return s==null || seat==0?0:s.Held[seat-1];}}
        // The marker is alongside, the ring is still open, and the winch is not stopped. A stopped winch takes only the reset.
        bool CanHook=>HaulNow?.Phase==HaulPhase.Setting && netNow.InReach!=0 && netNow.Drive!=NetDrive.Stopped && netNow.Epoch==latest.Epoch;
        public HaulState LatestHaul=>haulSeen;

        public void HostNetFishing()
        {
            if(!int.TryParse(testSeed,out practiceSeed)){status="Enter an integer seed";return;}
            dynamicPractice=true;
            Connect(true,netRig:true,catching:true);
        }
        void RemoveHaul()
        {
            haulView?.Dispose();haulView=null;
            if(view && view.fish)view.fish.DropNet();
            haul=null;haulSeen=new HaulState();haulChanged=false;
            sentPhase=heardPhase=HaulPhase.Ready;heardScoop=heardIced=heardBoxes=0;
        }

        // Host, before the crew and stock clocks move on. Puts finished boxes in the company's books.
        // seal: also close part-full boxes, for a sale or the end of the day.
        void StowHaul(bool seal)
        {
            if(haul==null || !haul.For(sim.Grounds,sim.NetRig))return;
            Func<CargoItem[],bool> commit=null; // Practice only counts boxes.
            if(company?.Book.Trade!=null)commit=box=>CommitLanding(company.Book.Generation,LandingRevision,box);
            int before=haul.Boxes;
            haul.Stow(commit,seal);
            haulChanged|=before!=haul.Boxes;
        }
        // Host, straight after the crew tick on the same hull pose.
        void StepHaul(Frame pose)
        {
            if(sim.Fitted!=RailKit.Net || !sim.NetRig.Catching || sim.Grounds==null){haul=null;return;}
            if(haul==null || !haul.For(sim.Grounds,sim.NetRig))haul=new NetHaul(sim); // A new trip has new fish.
            int lost=sim.Threat.Losses; // Fish the sharks had taken before this tick.
            haul.Step(pose);
            haulChanged|=lost!=sim.Threat.Losses; // The fish and the count leave together.
        }
        // Host, after the hull forces. The net's own pull is added beside the winch.
        void LoadHaul(Frame pose)=>
            // Vessel already weighs boxes that are in the company's books.
            haul?.Loads((at,kg)=>vessel.body.AddForceAtPosition(Physics.gravity*kg,pose.World(at).U()),company!=null);
        public void HandleHaul(ulong id,HaulAct act,int seenEpoch)
        {
            if(haul==null || !net.IsServer || !Sailing || returnClock.Active || seenEpoch!=epoch || !haul.For(sim.Grounds,sim.NetRig))return;
            haulChanged|=haul.Request(id,act);
        }
        void ShareHaul()
        {
            if(haul==null){if(haulSeen.Tick!=0)haulSeen=new HaulState();return;}
            haulSeen=HaulState.From(haul,tick,epoch);
            if(net.ConnectedClientsIds.Count<2)return;
            // Changes go reliably at once. In between, ten full copies a second may be lost safely.
            if(haulChanged || sentPhase!=haulSeen.Phase)
            {
                haulChanged=false;sentPhase=haulSeen.Phase;
                local.HaulChangeRpc(haulSeen.Write());
            }
            else if(tick%5==3)local.HaulMotionRpc(haulSeen.Write());
        }
        public void ReadHaul(byte[] data)
        {
            if(net.IsServer || data==null || data.Length>HaulState.MostBytes)return;
            var next=HaulState.Read(data);
            if(next.Tick>haulSeen.Tick && next.Sea>=haulSeen.Sea)haulSeen=next;
        }

        // True when the catch used this frame's keys. The camera and walking still work.
        bool HaulInput(Sailor self,Keyboard k)
        {
            var s=HaulNow;int seat=LineSeat();
            if(s==null || seat==0 || !Application.isFocused || self.Mode!=Mode.Deck)return false;
            if(net.IsHost && company==null && haul!=null && k.deleteKey.wasPressedThisFrame)
            {
                haul.SwitchedOff=!haul.SwitchedOff;haulChanged=true;
                return true;
            }
            if(!LineHandsFree(self))return false;
            // A person in trouble always comes before the fish.
            if(k.eKey.isPressed)
            {
                var person=Focus(self);
                if(CrewRules.Rescue(person)){StartGrip(self,person);return true;}
            }
            bool Send(bool pressed,HaulAct act)
            {
                if(!pressed || act==HaulAct.None)return false;
                local.HaulOrderRpc(act,latest.Epoch);return true;
            }
            string words=HaulGuide.Find(self,s,seat-1,latest.Cargo,latest.Ice!=0,out var use,out var take,out var drop,Menace.Hungry);
            if(words==null)return false;
            if(k.eKey.wasPressedThisFrame && s.Held[seat-1]>0 && latest.Ice==0 && Fishery.AtIce(self.Pos,latest.Cargo))
            {
                local.UseRpc(ActionKey.OpenIce);return true;
            }
            if(Send(k.eKey.wasPressedThisFrame,use) || Send(k.rKey.wasPressedThisFrame,take) || Send(k.gKey.wasPressedThisFrame,drop))return true;
            // While fish are being handled, E and R never reach the ballast, chest lid or rods behind the prompt.
            return k.eKey.wasPressedThisFrame || k.rKey.wasPressedThisFrame;
        }
        string HaulHint(Sailor self,string fallback)
        {
            var s=HaulNow;int seat=LineSeat();
            if(s==null || seat==0 || AtNetControl || !LineHandsFree(self))return fallback;
            if(NetGear.Reach(self,true) && s.Held[seat-1]==0)return fallback; // Looking at the lever, which answers E first.
            return HaulGuide.Find(self,s,seat-1,latest.Cargo,latest.Ice!=0,out _,out _,out _,Menace.Hungry)??fallback;
        }
        // What this screen knows besides the catch, for the tip.
        NetSight Sight(HaulState s)
        {
            int seat=LineSeat(),crew=0,living=0; // seat: this player's crew slot from 1, or 0. crew: players aboard, counted as Watch.Solo does. living: those who are not ghosts.
            for(int i=0;i<6;i++){var c=latest.At(i);if(!c.Player)continue;crew++;if(c.Mode!=Mode.Ghost)living++;}
            bool auto=net.IsServer && sim.Path!=null; // The autopilot steers. Only a lone host has one.
            var n=new NetSight{Job=latest.Pilot==Me && !auto?NetJob.Skipper:AtNetControl?NetJob.Winch:NetJob.Deck,Held=seat==0?0:s.Held[seat-1],
                HeldKind=seat==0?default:s.HeldKind[seat-1],Crew=crew,Living=living,Steered=latest.Pilot!=0 || auto || Teaching,Stuck=WinchHeld,Manned=netNow.Owner!=0,Drive=netNow.Drive,Metres=netNow.Length,Throttle=Mathf.Abs(latest.Throttle),
                Ready=CanHook,Piled=netNow.Slack!=0};
            if(netNow.Count>0)n.Aim(latest.Hull,netNow.At(0).Top);
            return n;
        }
        // summary: Tab is held. The next step on top, then what is worth knowing at this point of the set.
        void HaulHud(float w,bool summary)
        {
            var s=HaulNow;
            if(s==null || chartOpen || wheel || latest.Fishing.Busy(Me))return;
            const float width=316; // Same column width as the voice and caption tiles.
            float x=w-width-18,y=ColumnTop;
            void Row(string text,Color tint,DeckIcon icon){Tile(x,y,width,32,text,tint,icon,16);y+=37;}
            // No tip for a ghost or hands busy with other work, or while the net's last state is missing, old or from another trip.
            var self=latest.Get(Me);
            bool known=netNow.Tick!=0 && netNow.Epoch==latest.Epoch && !NetStale;
            // With the harpoon in hand, or with tips off, only what is urgent.
            if(known && (!TipHidden && !HarpoonMine || s.Overboard || !s.Powered || s.Phase==HaulPhase.Spare) && (self.Mode==Mode.Helm || self.Mode==Mode.Deck && (AtNetControl || LineHandsFree(self))))Row(HaulGuide.Step(s,Sight(s)),
                s.Overboard || !s.Powered || s.Phase==HaulPhase.Spare || s.Phase==HaulPhase.Pursing?honey:seaGlass,DeckIcon.Net);
            string inside=known?HaulGuide.Inside(s,netNow.Length):null; // Whether there are fish in the net.
            if(inside!=null)Row(inside,s.Netted==0?honey:seaGlass,DeckIcon.Fish);
            if(s.Phase>=HaulPhase.Gathering && s.Phase!=HaulPhase.Spare && s.Escaped>0)Row("Some dived out before it shut",honey,DeckIcon.Fish);
            if(summary && s.IcedBig+s.IcedHerring>0) // A count, only while Tab is held.
                Row($"Kept  {Prices.Count(NetHaul.Large,s.IcedBig)} {MenuWords.Fish(NetHaul.Large).ToLowerInvariant()}  {Prices.Count(MarketFish.Herring,s.IcedHerring)} herring    {s.Boxes} boxed",seaGlass,DeckIcon.Ice);
            if(s.Phase==HaulPhase.Ready && board?.Contract.Fish==MarketFish.Salmon && Region.Water is SoundingMap)
            {
                var at=latest.Hull.Origin;var spot=SalmonRun.Spots.OrderBy(p=>Inlet.Range(at,p.Point)).First(); // Closest charted place on the salmon's way.
                Row($"Salmon   {spot.Name}   {Inlet.Range(at,spot.Point):F0} m   {Soundings.Bearing(spot.Point-at):000}°",seaGlass,DeckIcon.Fish);
            }
            else if(s.Phase==HaulPhase.Ready && HerringGround.All.Length>0)
            {
                var at=latest.Hull.Origin;var g=HerringGround.All[HerringGround.Nearest(at)]; // Closest charted herring ground.
                float range=Inlet.Range(at,g.Point);
                Row(range<=HerringGround.Width?$"Herring   On {g.Name}":$"Herring   {g.Name}   {range:F0} m   {Soundings.Bearing(g.Point-at):000}°",seaGlass,DeckIcon.Fish);
            }
            // A floating label, so the skipper can circle back to the end of the net.
            if(!known || s.Phase!=HaulPhase.Setting || netNow.Count==0)return;
            V end=netNow.At(0).Top,gap=end-latest.Hull.World(NetGear.Roller);gap.Y=0; // Marker, and its level distance from the roller.
            PinWorld(end.U()+Vector3.up*1.6f,$"Net marker   {gap.Length():F0} m",seaGlass);
        }
        // Works out where the fish in the closed net are, for ShowHaul and for the school that FishView draws. Call before view.fish draws.
        void GatherFish()
        {
            var s=HaulNow;var fish=view.fish;
            if(s==null || s.Pocket==0 || netNow.Count==0 || netNow.Epoch!=latest.Epoch){fish.netRoom=0;return;}
            System.Span<V> floats=stackalloc V[netNow.Count]; // Tops of the net, world metres.
            for(int i=0;i<floats.Length;i++)floats[i]=netNow.At(i).Top;
            V middle=NetMiddle();
            float ease=fish.netRoom==0?1:1-Mathf.Exp(-6*Time.deltaTime); // Share of the way to the newest shape. Guests get ten of those a second.
            fish.netMiddle=Vector3.Lerp(fish.netMiddle,middle.U(),ease);
            fish.netRoom=Mathf.Lerp(fish.netRoom,NetBall.Room(floats,middle),ease);
        }
        void ShowHaul()
        {
            var s=HaulNow;
            if(s==null || latest.DayClock<0 || latest.RecoveryClock.Active){haulView?.Hide();return;}
            if(haulView==null)haulView=new NetCatchView(view,p=>ocean.DisplayHeight(p.N()));
            haulView.Show(s,display,Me,eyes.transform,view.fish.netMiddle,view.fish.netRoom);
            HaulSounds(s);
        }
        void HaulSounds(HaulState s)
        {
            int iced=s.IcedBig+s.IcedHerring; // Fish iced so far this trip.
            if(s.Phase!=heardPhase)
            {
                if(s.Phase==HaulPhase.Pursing)Spot("Latch",NetGear.Roller,.8f,Bus.Gear,"Marker hooked");
                else if(s.Phase==HaulPhase.Gathering && heardPhase==HaulPhase.Pursing)Spot("Clunk",NetGear.Roller,.8f,Bus.Gear,"Bottom shut");
            }
            if(s.Scoop>heardScoop)Spot("Splash",new V(-2.4f,.5f,-4.4f),.35f);
            else if(s.Scoop<heardScoop && s.Phase!=HaulPhase.Spare)Spot("Slap1",NetHaul.Well,.8f);
            if(iced>heardIced)Spot("Slap1",IceStation.Opening,.5f); // Into the tub. DeckSound plays the ice when it is added.
            if(s.Boxes==heardBoxes+1)Spot("Latch",Deck.Pad(6-s.Boxes),.8f,Bus.Gear,"Box secured");
            heardBoxes=s.Boxes;heardPhase=s.Phase;heardScoop=s.Scoop;heardIced=iced;
        }
    }
}
