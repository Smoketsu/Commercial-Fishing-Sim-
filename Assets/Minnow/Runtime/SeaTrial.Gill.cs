using System;
using System.Linq;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Fishing with the gillnet on Tin Minnow. GillRig owns the rules on the host.
    // This file fits the gear, carries orders and state between players, and shows keys, prompts and the signs of a catch. Guide: Docs/Gillnets.md.
    public sealed partial class SeaTrial
    {
        const float NewFish=4;                // Seconds that a fresh catch stays marked on the panel and at the marker.
        const float OnCod=30,OnPollock=60;    // Metres from the middle of a ground within which the tip says to set the net. Cod keep to the middle, pollock roam.
        bool gillPractice;                    // Hosting or joining the gillnet practice, without a company.
        GillRig gill;                         // Host only. The live gear of the current trip, null when none is fitted.
        GillState gillSeen=new GillState();   // What this screen knows about the net.
        GillView gillView;                    // Hauler, pen, net, markers and fish. Built the first time the gear is seen.
        bool gillChanged;                     // An order was accepted since the last packet.
        GillStage sentGill,heardGill;         // Stage in the last packet that went reliably, and the last one this screen made a sound for.
        int heardGillSea,heardHang,heardPen,heardGillIced,heardGillBoxes; // Trip from 1, the fish in the mesh, in the pen and iced, and the boxes latched, when this screen last made a sound.
        byte heardStruck,heardBitten;         // The net's two counters then.
        int fresh;                            // Fish that swam into the net in the last few seconds.
        float freshUntil;                     // Unscaled time in seconds until which they count as new.
        bool heardSeal;                       // A seal was there at the last sound.
        (MarketFish Fish,JobSpot[] Spots)[] gillGrounds; // Charted grounds of each fish the net catches.
        RegionId gillGroundsOf;               // The region they belong to.

        // The gear's state on this trip, or null when there is none.
        GillState GillNow=>Rigged==RailKit.Gill && gillSeen.Tick!=0 && gillSeen.Sea==latest.Epoch?gillSeen:null;
        public GillState LatestGill=>gillSeen;

        public void HostGillTrial()
        {
            if(!int.TryParse(testSeed,out practiceSeed)){status="Enter an integer seed";return;}
            dynamicPractice=true;
            Connect(true,gillnet:true);
        }
        void RemoveGill()
        {
            gillView?.Dispose();gillView=null;
            gillPractice=false;gill=null;gillSeen=new GillState();gillChanged=false;sentGill=heardGill=GillStage.Aboard;heardGillSea=fresh=0;
            sim.FitGill(false);
        }

        // Host, before the crew and stock clocks move on. Puts finished boxes in the company's books.
        // seal: also close part-full boxes, for a sale or the end of the day.
        void StowGill(bool seal)
        {
            if(gill==null || !gill.For(sim.Grounds))return;
            Func<CargoItem[],bool> commit=null; // Practice only counts boxes.
            if(company?.Book.Trade!=null)commit=box=>CommitLanding(company.Book.Generation,LandingRevision,box);
            int before=gill.Boxes;
            gill.Stow(commit,seal);
            gillChanged|=before!=gill.Boxes;
        }
        // Host, straight after the crew tick on the same hull pose.
        void StepGill(Frame pose)
        {
            if(sim.Fitted!=RailKit.Gill || sim.Grounds==null){gill=null;return;}
            if(gill==null || !gill.For(sim.Grounds))gill=new GillRig(sim); // A new trip has new fish.
            gill.Step(pose,commands);
        }
        // Host, after the hull forces. The net pulls the boat toward itself while it runs out too fast or comes in.
        void LoadGill(Frame pose)
        {
            if(gill==null)return;
            vessel.body.AddForceAtPosition(gill.Pull.U(),pose.World(GillGear.Guide).U());
            // Vessel already weighs boxes that are in the company's books.
            gill.Loads((at,kg)=>vessel.body.AddForceAtPosition(Physics.gravity*kg,pose.World(at).U()),company!=null);
        }
        public void HandleGill(ulong id,GillAct act,int seenEpoch)
        {
            if(gill==null || !net.IsServer || !Sailing || returnClock.Active || seenEpoch!=epoch || !gill.For(sim.Grounds))return;
            gillChanged|=gill.Request(id,act,vessel.Pose);
        }
        void ShareGill()
        {
            if(gill==null){if(gillSeen.Tick!=0)gillSeen=new GillState();return;}
            bool more=gill.Struck!=gillSeen.Struck || gill.Bitten!=gillSeen.Bitten; // A fish swam in, or a seal took one, since the last tick.
            gillSeen=GillState.From(gill,tick,epoch);
            if(net.ConnectedClientsIds.Count<2)return;
            // Changes go reliably at once. In between, ten full copies a second may be lost safely.
            if(gillChanged || more || sentGill!=gillSeen.Stage)
            {
                gillChanged=false;sentGill=gillSeen.Stage;
                local.GillChangeRpc(gillSeen.Write());
            }
            else if(tick%5==2)local.GillMotionRpc(gillSeen.Write());
        }
        public void ReadGill(byte[] data)
        {
            if(net.IsServer || data==null || data.Length>GillState.MostBytes)return;
            var next=GillState.Read(data);
            if(next.Tick>gillSeen.Tick && next.Sea>=gillSeen.Sea)gillSeen=next;
        }

        // True when the gear used this frame's keys. The camera and walking still work.
        // The mouse button of the hauler is not read here: it travels in every Command and the host turns the hauler.
        bool GillInput(Sailor self,Keyboard k)
        {
            var s=GillNow;int seat=LineSeat();
            if(s==null || seat==0 || !Application.isFocused || self.Mode!=Mode.Deck)return false;
            if(net.IsHost && company==null && gill!=null && k.deleteKey.wasPressedThisFrame)
            {
                gill.SwitchedOff=!gill.SwitchedOff;gillChanged=true;
                return true;
            }
            if(!LineHandsFree(self))return false;
            // A person in trouble always comes before the fish.
            if(k.eKey.isPressed)
            {
                var person=Focus(self);
                if(CrewRules.Rescue(person)){StartGrip(self,person);return true;}
            }
            string words=GillGuide.Find(self,s,seat-1,latest.Hull,latest.Cargo,latest.Ice!=0,out var use,out var take,out var drop,out var cut);
            if(words==null)return false;
            bool Send(bool pressed,GillAct act)
            {
                if(!pressed || act==GillAct.None)return false;
                local.GillOrderRpc(act,latest.Epoch);return true;
            }
            int held=s.Held(seat-1,out _);    // Fish in this player's arms.
            if(k.eKey.wasPressedThisFrame && held>0 && latest.Ice==0 && Fishery.AtIce(self.Pos,latest.Cargo))
            {
                local.UseRpc(ActionKey.OpenIce);return true;
            }
            bool hauls=held==0 && s.Stage==GillStage.Hauling && GillGear.AtRail(self.Pos); // The left button runs the hauler.
            if(hauls && raised)CancelPass();  // Raised hands would keep the left button from the host.
            if(Send(k.eKey.wasPressedThisFrame,use) || Send(k.rKey.wasPressedThisFrame,take) || Send(k.gKey.wasPressedThisFrame,drop) ||
                Send(k.xKey.wasPressedThisFrame,cut))return true;
            // E and R never reach the ballast, chest lid or rods behind the prompt, and the mouse belongs to the hauler.
            return hauls || k.eKey.wasPressedThisFrame || k.rKey.wasPressedThisFrame;
        }
        string GillHint(Sailor self,string fallback)
        {
            var s=GillNow;int seat=LineSeat();
            if(s==null)return fallback;
            string words=seat==0 || !LineHandsFree(self)?null:GillGuide.Find(self,s,seat-1,latest.Hull,latest.Cargo,latest.Ice!=0,out _,out _,out _,out _);
            return words??(GillGuide.Holds(self,s,latest.Cargo)?fallback?.Replace(Watch.Shifting,GillGuide.RunsOut):fallback);
        }
        // The closest charted ground of a fish, and how far it is in metres. False when this water has none.
        // The charts come from the job desk, see JobChart.Spots.
        bool NearestGill(MarketFish fish,V at,out JobSpot spot,out float range)
        {
            if(gillGrounds==null || gillGroundsOf!=Region.Now.Id)
            {
                gillGroundsOf=Region.Now.Id;
                gillGrounds=GillRig.Kinds.Select(f=>(f,Region.Now.Fish.Contains(f)?JobChart.Spots(new Contract(gillGroundsOf,f,0,0,default,default)):Array.Empty<JobSpot>())).ToArray();
            }
            spot=default;range=float.MaxValue;
            foreach(var (kind,spots) in gillGrounds)
                if(kind==fish)foreach(var s in spots)
                {
                    float d=Inlet.Range(at,s.Point);
                    if(d<range){range=d;spot=s;}
                }
            return range<float.MaxValue;
        }
        static float OnGround(MarketFish fish)=>fish==MarketFish.Cod?OnCod:OnPollock;
        // summary: Tab is held. The next step on top, then what the net holds, then the way to the fish or to the net.
        void GillHud(float w,bool summary)
        {
            var s=GillNow;int seat=LineSeat();
            if(s==null || seat==0 || chartOpen || wheel)return;
            bool rod=latest.Fishing.Busy(Me); // Fishing with a rod while the net lies. Then only trouble gives a tip, but the counts and markers stay.
            const float width=316;            // Same column width as the voice and caption tiles.
            float x=w-width-18,y=ColumnTop;
            void Row(string text,Color tint,DeckIcon icon){Tile(x,y,width,32,text,tint,icon,16);y+=37;}
            var self=latest.Get(Me);V at=latest.Hull.Origin;
            bool ground=GillRig.Kinds.Any(f=>NearestGill(f,at,out _,out float far) && far<=OnGround(f)); // On a charted ground of a fish it catches.
            bool alarm=s.Overboard || s.Seal || s.Rushed || s.Jammed || s.Stage==GillStage.Hauling && !s.Powered; // Something needs doing at once.
            if((alarm || !TipHidden && !rod) && (self.Mode==Mode.Helm || self.Mode==Mode.Deck && (rod || LineHandsFree(self))))
                Row(GillGuide.Step(s,seat-1,latest.Pilot==Me,latest.Pilot!=0,latest.Hull,ground),alarm?honey:seaGlass,DeckIcon.Net);
            bool more=fresh>0 && Time.unscaledTime<freshUntil; // Fish have just swum in.
            string gain=$"+{fresh*100/GillRig.MostFish}%"; // How much fuller the net is for it.
            string inside=GillGuide.Inside(s);
            if(inside!=null)Row(more?$"{inside}    {gain}":inside,more?honey:seaGlass,DeckIcon.Fish);
            if(summary)Row($"Kept  {Prices.Count(MarketFish.Cod,s.Iced[0])} cod  {Prices.Count(MarketFish.Pollock,s.Iced[1])} pollock    {s.Boxes} boxed",seaGlass,DeckIcon.Ice);
            if(s.Stage==GillStage.Aboard)
                foreach(var fish in GillRig.Kinds)
                {
                    if(board?.Trade!=null && GillRig.Kinds.Contains(board.Contract.Fish) && fish!=board.Contract.Fish || !NearestGill(fish,at,out var spot,out float range))continue; // A contract shows only its own fish.
                    string name=MenuWords.Fish(fish);
                    Row(range<=OnGround(fish)?$"{name}   On {spot.Name}":$"{name}   {spot.Name}   {range:F0} m   {Soundings.Bearing(spot.Point-at):000}°",seaGlass,DeckIcon.Fish);
                }
            // Floating labels, so the skipper finds the ends of the net again. The one that a fish has just pulled at says so.
            for(int end=0;end<2;end++)
            {
                if(s.Nodes.Length==0 || end==0 && s.Stage==GillStage.Hauling || end==1 && s.Stage==GillStage.Running)continue; // That one is aboard.
                V place=s.Nodes[end==0?0:s.Nodes.Length-1];
                bool pulled=more && s.Last>(s.Nodes.Length-1)*GillRig.Pitch/2==(end==1);
                float range=Inlet.Range(place,latest.Hull.World(GillGear.Guide));
                place.Y=0;
                PinWorld(place.U()+Vector3.up*1.9f,pulled?$"Net marker   {range:F0} m   {gain}":$"Net marker   {range:F0} m",pulled?honey:seaGlass);
            }
        }
        void ShowGill()
        {
            var s=GillNow;
            if(PortKit==RailKit.Gill)s=idleGill??=new GillState{Powered=true}; // In port the net lies in its bin.
            else if(s==null || latest.DayClock<0 || latest.RecoveryClock.Active){gillView?.Hide();return;}
            if(gillView==null)gillView=new GillView(view,p=>ocean.DisplayHeight(p.N()));
            gillView.Show(s,display,Me,eyes.transform,Level(Bus.Gear));
            if(s==idleGill)return;
            GillSounds(s);
            if(s.Speed<=0)return;
            // The first one who stands at the hauler has a hand on its lever.
            for(int i=0;i<6;i++)
            {
                var hand=display.At(i);
                if(hand.Id==0 || hand.Mode!=Mode.Deck || !GillGear.AtRail(hand.Pos) || s.Held(i,out _)>0)continue;
                if(hand.Id!=Me)view.ReachRod(i,gillView.RailGrip,gillView.LeverGrip);
                else if(!display.Fishing.Busy(Me) && Mouse.current!=null && Mouse.current.leftButton.isPressed)view.fish.HoldLever(eyes.transform,view.hull,gillView.RailGrip,gillView.LeverGrip);
                else continue;
                return;
            }
        }
        GillState idleGill;                   // A stowed net to draw in port.
        void GillSounds(GillState s)
        {
            bool first=heardGillSea!=s.Sea+1;heardGillSea=s.Sea+1; // Nothing that happened before this player arrived is news.
            int hang=s.Count(Berth.Scoop),pen=s.Count(Berth.Well),iced=s.Iced[0]+s.Iced[1];
            if(first)fresh=0;
            else
            {
                V Beside(float arc)           // The deck rail nearest to a place on the net, for the sound of a splash out there. arc: metres along it.
                {
                    V way=latest.Hull.Local(s.Place(arc,latest.Hull.World(GillGear.Guide)));way.Y=0;
                    float far=way.Length();return far<3?way:way*(3/far);
                }
                if(s.Struck!=heardStruck)
                {
                    int more=(byte)(s.Struck-heardStruck); // Fish that swam in since the last frame. The counter runs round after 255.
                    fresh=Time.unscaledTime<freshUntil?fresh+more:more;freshUntil=Time.unscaledTime+NewFish;
                    Spot("Splash",Beside(s.Last),.3f);Caption("Fish swam into the net");
                }
                if(s.Bitten!=heardBitten){Spot("Splash",Beside(s.Last),.45f,Bus.Environment);Caption("A seal took some fish");}
                else if(s.Seal && !heardSeal)Caption("A seal at the net");
                if(s.Stage!=heardGill)
                {
                    if(s.Stage==GillStage.Running)Spot("Splash",GillGear.Guide,.5f,Bus.Gear,"Marker over the side");
                    else if(s.Stage==GillStage.Fishing)Spot(heardGill==GillStage.Running?"Splash":"Clunk",GillGear.Guide,.6f,Bus.Gear,heardGill==GillStage.Running?"The net is set":"The net is off the hook");
                    else if(s.Stage==GillStage.Hauling)Spot("Latch",GillGear.Guide,.8f,Bus.Gear,"Marker hooked");
                    else Spot("Clunk",GillGear.Guide,.8f,Bus.Gear,"All of the net is in");
                }
                if(hang>heardHang)Spot("Fish0",GillGear.Mesh,.45f,Bus.Gear,"Fish at the rail");
                if(pen>heardPen)Spot("Slap1",GillGear.Pen.Centre,.8f);
                if(iced>heardGillIced)Spot("Slap1",IceStation.Opening,.5f); // Into the tub. DeckSound plays the ice when it is added.
                if(s.Boxes>heardGillBoxes)Spot("Latch",Deck.Pad(6-s.Boxes),.8f,Bus.Gear,"Box secured");
            }
            heardStruck=s.Struck;heardBitten=s.Bitten;heardGill=s.Stage;heardHang=hang;heardPen=pen;heardGillIced=iced;heardGillBoxes=s.Boxes;heardSeal=s.Seal;
        }
    }
}
