using System;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Tin Minnow's gear: rods, the net, squid, tuna and the gillnet. The longline lives in its own assembly, so it works that one through Line, see LineHand.
    public sealed partial class Deckhand
    {
        public NetHaul Net;                       // The net's catch while the net is fitted, else null.
        public SquidRig Squid;                    // The jigging gear while it is fitted, else null.
        public TunaRig Tuna;                      // The tuna gear while it is fitted, else null.
        public GillRig Gill;                      // The gillnet while it is fitted, else null.
        public ILine Line;                        // The longline while it is fitted, else null.
        NetCrew netCrew;                          // Works through one set of the net. A new one for each set.

        // The longline as the deckhand uses it.
        public interface ILine
        {
            // Works the line for a tick. False once the set is hauled, iced and stowed. seq: input number. slot: its crew slot. hull: the boat.
            bool Step(int seq,int slot,Watch w,Frame hull,ref Command cmd);
            // Lets go of the hauler and puts down any fish. True once it holds nothing of the line's.
            bool Free(int slot,Watch w);
        }

        void Small(ref Command cmd)
        {
            if(Net!=null)NetSet(ref cmd);
            else if(Squid!=null)Jig(ref cmd);
            else if(Tuna!=null)BigFish(ref cmd);
            else if(Gill!=null){if(!Gillnet(ref cmd))Rods(ref cmd);}
            else if(Line!=null && onLine)LongLine(ref cmd);
            else if(Line==null || Line.Free(slot,w))Rods(ref cmd);
        }
        // One set of the longline while the player steers. Then it takes up a rod again.
        void LongLine(ref Command cmd)
        {
            if(w.Fishing.Owned(Id)>=0 || w.Fishing.Hold.Carrier==Id){FreeHands(ref cmd);return;} // The rod first.
            Doing="Working the longline";onLine=Line.Step(seq,slot,w,hull,ref cmd);
        }
        // Lets go of the gear of this file. True once it holds none of it.
        bool FreeGear(ref Command cmd)
        {
            if(w.NetRig?.Owner==Id){if(Ready())w.NetRequest(Id,NetOrder.Release,w.NetRig.Revision);return w.NetRig.Owner!=Id;}
            Net?.SetDown(slot);                   
            Gill?.PutBack(slot);
            if(Squid!=null)
            {
                int n=JigLine();                  // The line it has in hand, or -1.
                if(n>=0)Squid.Request(Id,SquidAct.Line,n);
                if(Squid.LampHand==Id)Squid.Request(Id,SquidAct.Lamps,0);
                if(Squid.Held(slot)>0)Squid.Request(Id,SquidAct.Drop,0);
            }
            if(Tuna!=null)
            {
                foreach(int n in new[]{TunaRig.First,TunaRig.Second})if(Tuna.At(n).Owner==Id)Tuna.Request(Id,TunaAct.Rod,n);
                if(Tuna.Harpooner==Id)Tuna.Request(Id,TunaAct.Harpoon,0);
                if(Tuna.Gaffer==Id)Tuna.Request(Id,TunaAct.Gaff,0);
                if((Tuna.Haulers&1<<slot)!=0)Tuna.Request(Id,TunaAct.Haul,0);
            }
            return Line==null || Line.Free(slot,w);
        }

        // Rods. One fish after the other, and each box of four iced, shut and carried to its pad.
        void Rods(ref Command cmd)
        {
            var fish=w.Fishing;var box=fish.Hold;
            int mine=fish.Owned(Id);var rod=fish.At(mine); // The rod or fish it has, or -1.
            if(rod.Phase==RodPhase.Held)
            {
                if(!RodFish.Sells(fish.Kind(rod))){Doing="Throwing a fish back";if((Self.Pos.Z<.5f || Go(ref cmd,AftDeck,.4f)) && Ready())w.FishRequest(Id,FishAction.Deposit,mine,rod.Revision,hull);}
                else if(box.Room){Doing="Icing a fish";Deposit(ref cmd,mine,rod);}
                else if(Ready())w.FishRequest(Id,FishAction.DropFish,mine,rod.Revision,hull);
                return;
            }
            if(mine>=0){Fight(ref cmd,mine,rod);return;}
            if(box.Carrier==Id)
            {
                Latch(ref cmd);return;
            }
            int loose=fish.ClosestFish(Self.Pos,w.Cargo);  // A fish flapping on the deck.
            for(int n=0;n<6 && loose<0;n++)if(fish.At(n).Phase==RodPhase.Loose)loose=n;
            for(int n=0;n<6 && loose<0;n++)if(fish.At(n).Phase==RodPhase.Swing)loose=n; // Or one still swinging aboard. With another rod in hand it would slip out at the stern.
            if(loose>=0 && box.Room)
            {
                Doing="Picking up a fish";var f=fish.At(loose);
                if(Fishery.CanGrab(Self.Pos,f,w.Cargo)){if(Ready())w.FishRequest(Id,FishAction.GrabFish,loose,f.Revision,hull);}
                else Go(ref cmd,Fishery.Flat(f.Point),.3f);
                return;
            }
            if(box.Carrier==0 && box.Count>0 && (box.Stage!=Pack.Filling || box.Count>=4 && fish.Pending==0))
            {
                PackBox(ref cmd);return;
            }
            if(box.Full){Doing="Every box is full";return;}
            if(Harbor.Speed(hull)>3 || !Aim(fish,-1,out int best,out _,out _)){Doing="Waiting for feeding fish";return;}
            Doing="Taking a rod";
            if(Go(ref cmd,Deck.Casting(best)) && Ready())w.FishRequest(Id,FishAction.Take,best,fish.At(best).Revision,hull);
        }
        static readonly V AftDeck=new V(.6f,0,-1); // On the open deck behind the wheelhouse, whose walls would stop a fish thrown from inside.
        // Carries the box in its arms to the pad.
        void Latch(ref Command cmd)
        {
            var box=w.Fishing.Hold;Doing="Stowing a box";
            if(Go(ref cmd,Aside(Deck.Pad(box.Pad))) && Ready())w.FishRequest(Id,FishAction.Stow,-1,box.Revision,hull);
        }
        // The next step for the box in the ice chest: ice, lid, and into its arms.
        void PackBox(ref Command cmd)
        {
            var box=w.Fishing.Hold;Doing="Packing a box";
            if(AtChest(ref cmd) && Ready())w.FishRequest(Id,box.Next,-1,box.Revision,hull);
        }
        // Stands beside a pad rather than on a box that may lie there. pad: deck metres.
        static V Aside(V pad)=>new V(MathF.Sign(pad.X)*.3f,0,pad.Z);
        // At the ice chest with the lid open. Walks there and opens it first.
        bool AtChest(ref Command cmd)
        {
            if(!Go(ref cmd,Chest))return false;
            Look(ref cmd,IceStation.Opening);
            if(w.IceOpen)return true;
            if(Ready())w.Act(slot,ActionKey.OpenIce,hull);
            return false;
        }
        void Deposit(ref Command cmd,int n,Rod rod)
        {
            if(AtChest(ref cmd) && Ready())w.FishRequest(Id,FishAction.Deposit,n,rod.Revision,hull);
        }
        // n: the rod it has. rod: its state.
        void Fight(ref Command cmd,int n,Rod rod)
        {
            var fish=w.Fishing;void Ask(FishAction act){if(Ready())w.FishRequest(Id,act,n,rod.Revision,hull);}
            Doing="Fishing";
            if(!Go(ref cmd,Deck.Casting(n),.5f))return;
            cmd.Yaw=n<3?-90:90;
            if(rod.Challenger!=0){Ask(FishAction.Accept);return;}  // The player wants this rod.
            switch(rod.Phase)
            {
                case RodPhase.Dip:Ask(FishAction.Strike);return;
                case RodPhase.Fighting:
                    Doing="Fighting a fish";
                    // Gives line while the fish runs. Otherwise winds, and pumps the rod: lifts it, then lowers it. A greenhorn only winds.
                    // An old hand also keeps the rod pointed at the fish, so every lift gains line.
                    cmd.Keys=rod.Surge?rod.Slack>.08f?0:Buttons.Ease:Buttons.Reel;
                    if(who!=Hire.Greenhorn)cmd.Pitch=rod.Surge?Self.Pitch:7+7*MathF.Cos(seq*.08f);
                    if(who==Hire.OldHand){V to=rod.Point-hull.World(Deck.Socket(n));cmd.Yaw=MathF.Atan2(to.X,to.Z)*57.29578f-hull.Heading;} // to: from the rod to the fish.
                    return;
                case RodPhase.Alongside:
                    Ask(fish.CanLift?FishAction.Lift:FishAction.Rack); // With no room in the box, the fish stays on the line until it is packed.
                    return;
                case RodPhase.Waiting:
                    // The boat has left this cast behind.
                    if(V.Distance(rod.Point,Fishery.Flat(hull.World(Deck.Socket(n))))>24)Ask(FishAction.Cut);
                    return;
            }
            bool full=fish.Hold.Full || fish.Hold.Stage!=Pack.Filling || fish.Hold.Count+fish.Pending>=4;
            if(full || Harbor.Speed(hull)>3 || !Aim(fish,n,out _,out float yaw,out float pitch)){Ask(FishAction.Rack);return;}
            cmd.Yaw=yaw;cmd.Pitch=pitch;
            // The host casts the way it already looks, so it asks only once it does.
            if(MathF.Abs(Danger.Delta(yaw,Self.Yaw))<2 && MathF.Abs(pitch-Self.Pitch)<2 && fish.FeedingAt(Fishery.CastPoint(Self,n,hull))>=0)Ask(FishAction.Cast);
        }
        // Finds a cast that lands on feeding fish. only: the rod it has, or -1 to choose a free one. best: the rod. yaw, pitch: where to look, degrees.
        bool Aim(Fishery fish,int only,out int best,out float yaw,out float pitch)
        {
            best=-1;yaw=pitch=0;float least=99;   // least: metres from the closest such cast to the middle of its school.
            for(int n=0;n<6;n++)
            {
                if(only>=0?n!=only:Rigging.Masked(w.Fitted,n) || fish.At(n).Handling || fish.At(n).Owner!=0 || fish.At(n).Fishing)continue;
                float side=n<3?-1:1;V from=hull.World(Deck.Socket(n));
                for(int i=0;i<fish.SchoolCount;i++)
                {
                    V to=fish.Centre(i)-from;to.Y=0;
                    float far=to.Length(),reach=Math.Clamp(far,5.5f,18.5f); // Metres to the school, and how far it can cast that way.
                    float way=MathF.Atan2(to.X,to.Z)*57.29578f-hull.Heading; // Measured from the bow.
                    way=side*90+Math.Clamp(Danger.Delta(way,side*90),-55,55); // Rods cast out over their own rail.
                    float a=(way+hull.Heading)*.017453293f;
                    V land=from+new V(MathF.Sin(a),0,MathF.Cos(a))*reach;
                    float off=Fishery.Flat(land-fish.Centre(i)).Length();
                    if(off>=least || off>fish.Group(i).Radius(i)*.8f || fish.FeedingAt(land)<0)continue;
                    least=off;best=n;yaw=way;pitch=(11-reach)/.11f;
                }
            }
            return best>=0;
        }

        // The net. Works the winch and the catch through one set while the player steers the ring, then stands by.
        void NetSet(ref Command cmd)
        {
            Doing="Working the net";
            var rig=w.NetRig;
            // A rod fish that is not iced yet holds the pad of its box, and gives it back if it gets away. So nothing is thrown away before that is settled.
            bool unsettled=w.Fishing.Pending>0 && w.Fishing.Hold.Count==0;
            if(Net.Full)                          // No fish of any kind has a box any more.
            {
                bool fish=Net.Count(Berth.Pocket)+Net.Count(Berth.Scoop)+Net.Count(Berth.Well)+Net.Count(Berth.Deck)+Net.Held(slot)>0; // Some still wait for one.
                fish|=w.Fishing.Hold.Netted;      // The last box is not on its pad yet.
                if(!fish && rig.Count==0 && netCrew.Fresh){Doing=unsettled?"Waiting for the rod fish":"Every box is full";FreeGear(ref cmd);return;}
                if(fish)Doing=unsettled?"Waiting for the rod fish":w.Fishing.Hold.Netted?"Packing a box":"Letting extra fish go";
            }
            if(unsettled && Net.Held(slot)>0 && Net.Room(Net.HeldKind(slot))==0)Doing="Waiting for the rod fish"; // Only the kind in its arms has no box.
            if(rig.Owner!=0 && rig.Owner!=Id && Net.Count(Berth.Well)+Net.Count(Berth.Deck)+Net.Held(slot)==0 && w.Fishing.Hold.Carrier!=Id && (Net.Tub==0 || Net.Tub<4 && !Net.Packing)){Doing="You have the winch";return;}
            var next=netCrew.Deckhand(seq,Self,slot,rig.Drive,rig.Load,rig.Owner==Id,rig.MarkerReady,HaulState.From(Net,seq,0),w.Fishing,w.Cargo,w.IceOpen,
                out var order,out var act,out var pack,out bool ice);
            if(netCrew.Waits)Doing="Waiting for your fish";
            if(netCrew.AtWinch && !netCrew.Waits && !netCrew.Done && rig.Owner!=0 && rig.Owner!=Id){Doing="You have the winch";return;} // The other kind of fish stays where it is until those for the box are in.
            cmd=next;
            if(order!=null)w.NetRequest(Id,order.Value,rig.Revision);
            if(act!=HaulAct.None && !(unsettled && act is HaulAct.Open or HaulAct.Toss))Net.Request(Id,act);
            if(pack!=null)w.FishRequest(Id,pack.Value,-1,w.Fishing.Hold.Revision,hull);
            if(ice)w.Act(slot,ActionKey.OpenIce,hull);
            if(!netCrew.Done)return;
            netCrew=new NetCrew{Pause=Pause};Working=false;  // The net is home. The player says when to shoot it again.
        }

        bool lid;                                 // It opened the ice chest for the net's fish, so it shuts it again after the last one.
        (int,MarketFish)? shut;                   // The box it closes part-full, see CatchHold.Box: the fish it carried did not go in, and nothing more was coming for it.
        // The gillnet. It picks and ices fish whenever they come over the rail. Told to haul the net, it also hooks a marker and runs the hauler while
        // the player steers. False when there is nothing to do at the net, so it can fish with a rod.
        bool Gillnet(ref Command cmd)
        {
            int held=Gill.Held(slot),stuck=Gill.Tally(Berth.Scoop),well=Gill.Tally(Berth.Well); // Fish in its arms, in the mesh over the pen, and in the pen.
            bool hauls=Gill.Stage==GillStage.Hauling;
            var box=w.Fishing.Hold;
            // Fish for the box in the chest are still on their way: mate: in a crewmate's arms. more: there, in the pen, in the mesh or farther along the net. They go first, because a box closed early may cost the others their pad.
            // surplus: the pen is full of the other kind, which has no box left. Those go over the side to make room.
            // shortcut: with a box left for the other kind, a full pen closes the box in the chest, because fish can't be put down anywhere else. Lay them on deck, as at the ring net, if that costs too much.
            bool surplus=Gill.PenFull && Gill.Tub>0 && Gill.Room(box.Net==MarketFish.Cod?MarketFish.Pollock:MarketFish.Cod)==0;
            bool comes=hauls || onLine && Gill.Stage==GillStage.Fishing; // comes: the net comes in, or will once the marker is hooked again.
            bool mate=Gill.Goes(Berth.Held),more=mate || Gill.Goes(Berth.Well) || (Gill.Goes(Berth.Scoop) || comes && Gill.Goes(Berth.Pocket)) && (!Gill.PenFull || surplus);
            if(onLine && !hauls && held+stuck+well==0 && Gill.Stage==GillStage.Aboard)onLine=false; // The net is home and every fish is in the tub or boxed. It packs the last box without an order.
            if(box.Carrier==Id){Latch(ref cmd);return true;}
            // A net box is packed when it is full, begun, or no more fish are coming. AtChest may have to open the lid for it.
            if(held==0 && w.Fishing.Owned(Id)<0 && box.Carrier==0 && box.Count>0 && (shut==box.Box && !more || Gill.Tub==4 || Gill.Packing || Gill.Tub>0 && !hauls && !more))
            {
                bool closed=!w.IceOpen;PackBox(ref cmd);lid|=closed && w.IceOpen;return true;
            }
            if(lid && !hauls && held+stuck+well==0 && !box.Netted)
            {
                bool shared=w.Fishing.Pending>0;  // Someone else stands at the chest or has a rod fish for it.
                for(int i=0;i<6;i++)shared|=i!=slot && w.Crew[i].Id!=0 && w.Crew[i].Mode==Mode.Deck && Fishery.AtIce(w.Crew[i].Pos,w.Cargo);
                if(!w.IceOpen || shared)lid=false;
                else
                {
                    Doing="Closing the ice chest";
                    if(Go(ref cmd,Chest) && Ready())w.Act(slot,ActionKey.CloseIce,hull);
                    return true;
                }
            }
            if(mate && !hauls && held+stuck+well==0 && w.Fishing.Owned(Id)<0){Doing="Waiting for your fish";return true;}
            if(!onLine && !hauls && held+stuck+well==0)return false;
            if(w.Fishing.Owned(Id)>=0){FreeHands(ref cmd);return true;} // The rod first.
            if(held>0)
            {
                bool room=Gill.Room(Gill.HeldKind(slot))>0,fits=Gill.Space(Gill.HeldKind(slot))>0; // room: a box is left for them. fits: they go in the tub now.
                Doing=room?"Icing fish":"Letting extra fish go";
                if(!room && w.Fishing.Pending>0 && w.Fishing.Hold.Count==0){Doing="Waiting for the rod fish";return true;} // It gives its pad back if it gets away.
                bool closed=!w.IceOpen,there=AtChest(ref cmd);lid|=closed && w.IceOpen; // closed: the lid was shut before this tick.
                if(room && !fits && (w.Fishing.Pending>0 || box.Carrier!=0 || box.Count==0)){Doing="Waiting for the tub";return true;} // Rod fish are on their way to it, or a crewmate carries it.
                if(there && Ready())
                {
                    if(room && !fits && !more)shut=box.Box; // Another kind is in the tub, and nothing more is coming for it. That box is packed first.
                    Gill.Request(Id,!room?GillAct.Toss:fits?GillAct.Ice:GillAct.Drop,hull);
                }
                return true;
            }
            Doing="Working the net";
            if(!Go(ref cmd,NetFeet))return true;
            Look(ref cmd,GillGear.Mesh);
            if((well>=GillRig.Armful || well>0 && stuck==0 && !hauls) && (!more || surplus || Gill.Goes(Berth.Well))){if(Ready())Gill.Request(Id,GillAct.Take,hull);return true;}
            if(stuck>0 && Ready())Gill.Request(Id,GillAct.Pull,hull);
            if(!onLine)return true;
            if(hauls){if(!Gill.Jammed)cmd.Keys=Buttons.Reel;}
            else if(Gill.Stage==GillStage.Fishing)
            {
                Doing="Waiting for a marker";
                if(GillRig.Hookable(Gill.Node(0),Gill.Node(Gill.Count-1),hull)>=0 && Ready())Gill.Request(Id,GillAct.Hook,hull);
            }
            return true;
        }
        public static readonly V NetFeet=new V(-1.05f,0,-3.1f); // Between the hauler and the fish pen, in reach of both. Deck metres.

        // Squid. Gathers them under the lamps, then jigs, and ices what it lands.
        int JigLine(){for(int n=0;n<6;n++)if(Squid.Lines[n].Owner==Id)return n;return -1;}
        bool leftArm;                             // The arm that pulled last.
        bool gathered;                            // Enough squid are under the boat to leave the lamps.
        int pull;                                 // Ticks until the next pull.
        void Jig(ref Command cmd)
        {
            int n=JigLine();                      // The line it has, or -1.
            if(Squid.Held(slot)>0)
            {
                Doing="Icing squid";
                if(AtChest(ref cmd) && Ready())Squid.Request(Id,Squid.Room>0?SquidAct.Ice:SquidAct.Drop,0);
                return;
            }
            if(n<0)for(int k=0;k<6;k++)           // A basket worth carrying, or all that is left when the boxes are nearly full.
                if(Squid.Basket(k)>=SquidRig.Armful && Squid.Lines[k].Owner==0 && Squid.Room>0)
                {
                    Doing="Fetching a basket";
                    if(Go(ref cmd,Deck.Casting(k),.4f) && Ready())Squid.Request(Id,SquidAct.Take,k);
                    return;
                }
            if(Squid.Room==0){if(n>=0){if(Ready())Squid.Request(Id,SquidAct.Line,n);}Doing="Every box is full";return;}
            if(Squid.School==0 || Harbor.Speed(hull)>SquidRig.Calm){Doing="Waiting for squid ground";gathered=false;if(n>=0 && Ready())Squid.Request(Id,SquidAct.Line,n);return;}
            if(Squid.LampHand==0 || Squid.LampHand==Id)
            {
                // Four lamps bring them in. Two keep most of them, at a depth the lines reach sooner.
                if(Squid.Gather>.9f)gathered=true;else if(Squid.Gather<.3f)gathered=false;
                int want=gathered?2:SquidRig.Lamps;
                if(!gathered || Squid.Lit!=want || Squid.LampHand==Id)
                {
                    Doing="At the lamps";
                    if(n>=0){if(Ready())Squid.Request(Id,SquidAct.Line,n);return;}
                    if(!Go(ref cmd,SquidRig.BoxFeet))return;
                    Look(ref cmd,SquidRig.Box);
                    if(Squid.LampHand!=Id){if(Ready())Squid.Request(Id,SquidAct.Lamps,0);return;}
                    if(Squid.Lit!=want)
                    {
                        if(wait>0)return;
                        Squid.Request(Id,want>Squid.Lit?SquidAct.LampUp:SquidAct.LampDown,0);wait=SquidRig.Startle+5; // Faster would scare them.
                    }
                    else if(gathered && Ready())Squid.Request(Id,SquidAct.Lamps,0);
                    return;
                }
            }
            if(n<0)
            {
                Doing="Taking a line";
                int pick=-1;                      // The free line on the side the squid are on, the middle one first.
                foreach(int k in Squid.Side<0?new[]{1,0,2,4,3,5}:new[]{4,3,5,1,0,2})
                    if(pick<0 && Squid.Lines[k].Owner==0 && Squid.Lines[k].Phase!=JigPhase.Rerig && Squid.Basket(k)<SquidRig.BasketHolds)pick=k;
                if(pick>=0 && Go(ref cmd,Deck.Casting(pick)) && Ready())Squid.Request(Id,SquidAct.Line,pick);
                return;
            }
            Doing="Jigging for squid";
            var l=Squid.Lines[n];cmd.Yaw=n<3?-90:90;cmd.Pitch=Self.Pitch;
            if(l.Phase==JigPhase.Rail){cmd.Keys=Buttons.Duck;return;} // They squirt as they come over.
            if(!(l.Wet || l.Squid>0) && Squid.Basket(n)>=SquidRig.Armful){if(Ready())Squid.Request(Id,SquidAct.Take,n);return;}
            if(l.Phase==JigPhase.Haul || l.Phase==JigPhase.Tangle || l.Phase==JigPhase.Down && (l.Squid>=5 || l.Depth>Squid.Deep+1.5f))
            {
                if(--pull>0)return;
                pull=20;leftArm=l.Phase==JigPhase.Down || !leftArm;cmd.Keys=leftArm?Buttons.Reel:Buttons.Ease;return;
            }
            if(l.Phase!=JigPhase.Down)return;
            if(l.Depth<MathF.Min(Squid.Deep-.5f,SquidRig.Deepest-.1f) && l.Depth<Soundings.Depth(hull.Origin)-1.1f){cmd.Keys=Buttons.Ease;return;}
            // A stroke every 1.6 seconds: up 14 degrees in four ticks, then slowly down.
            int beat=seq%80;cmd.Pitch=beat<4?14-3.5f*(beat+1):MathF.Min(14,(beat-3)*.25f);
        }

        // Tuna. Does alone whatever part of the job the player is not doing: bait and slick, the rod, the harpoon, the gaff, the rope and the ice.
        Buttons lastPull;                         // Button of its last pull on the tail rope.
        bool pressed;                             // A button was down in the last tick, because turns and pulls count presses.
        void BigFish(ref Command cmd)
        {
            var s=TunaState.From(Tuna,w,hull,seq,0);int me=slot+1; // me: its crew slot as the state counts them.
            V rail=TunaRig.Held(s.Socket);rail=new V(MathF.Sign(rail.X)*1.88f,0,rail.Z); // Beside the fish. A throw counts from 1.8 m out, so it walks up to .06 m of this.
            bool rod=s.Winds(slot),was=pressed;pressed=false;
            void Ask(TunaAct act,int n=0){if(Ready())Tuna.Request(Id,act,n);}
            bool Press(ref Command c,Buttons b){if(was)return false;c.Keys=b;pressed=true;return true;}
            if(s.Harpooner==me && s.Stage!=TunaStage.Side){Ask(TunaAct.Harpoon);return;}
            switch(s.Stage)
            {
                case TunaStage.None:
                    if(s.Landed>=TunaRig.Limit || !Tuna.Open){Doing="No room for another tuna";return;}
                    if(!s.Near){Doing="Waiting for tuna ground";return;}
                    for(int k=0;k<2;k++)
                        if(s.Use[k]==RodUse.Ready)
                        {
                            Doing="Baiting a rod";int n=k==0?TunaRig.First:TunaRig.Second;
                            if(Go(ref cmd,Deck.Casting(n)))Ask(TunaAct.Bait,n);
                            return;
                        }
                    Doing="Chumming for tuna";
                    if(!Go(ref cmd,TunaRig.TubFeet))return;
                    Look(ref cmd,TunaRig.Tub);
                    if(wait==0){Tuna.Request(Id,TunaAct.Chunk,-1);wait=80;}
                    return;
                case TunaStage.Fight:case TunaStage.Circle:
                    int other=1-s.Corner,line=other==0?TunaRig.First:TunaRig.Second; // The other rod, in the way of the fish.
                    if(s.Use[other]==RodUse.Soak && s.Stage==TunaStage.Fight && !rod){Doing="Clearing the other line";if(Go(ref cmd,Deck.Casting(line)))Ask(TunaAct.Clear,line);return;}
                    if(!rod)
                    {
                        if(s.Owner[s.Corner]!=0){Doing="Ready with the harpoon";Go(ref cmd,TunaRig.RackFeet);return;} // The player has the rod.
                        Doing="Taking the rod";if(Go(ref cmd,Deck.Casting(s.Socket)))Ask(TunaAct.Rod,s.Socket);return;
                    }
                    Doing="Fighting a tuna";cmd.Yaw=s.Corner==0?-90:90;
                    if(seq%10!=0)return;                  // Almost as fast as the reel counts turns, see TunaRig.TurnGap.
                    if(s.Stage==TunaStage.Circle){if(s.Lifting)Press(ref cmd,Buttons.Reel);}
                    else if(s.Running && !s.Light && s.Strain>1 || !s.Running && s.Light || s.Running && s.Light && s.Strength<.7f)Press(ref cmd,Buttons.Ease);
                    else if(!s.Running || s.Loose)Press(ref cmd,Buttons.Reel);
                    return;
                case TunaStage.Side:
                    Doing="Harpooning a tuna";
                    if(s.Harpooner!=0 && s.Harpooner!=me){Doing="You have the harpoon";return;}
                    if(rod){Ask(TunaAct.Rod,s.Socket);return;}
                    if(s.Harpooner==0){if(Go(ref cmd,TunaRig.RackFeet,.4f))Ask(TunaAct.Harpoon);return;}
                    if(!Go(ref cmd,rail,.06f))return;
                    V d=V.Normalize(TunaRig.Shoulder(s.At)-(Self.Pos+V.UnitY*SortTable.Eye));
                    cmd.Yaw=MathF.Atan2(d.X,d.Z)*57.29578f;cmd.Pitch=MathF.Asin(-d.Y)*57.29578f;
                    if(!s.Flying && Ready())Press(ref cmd,Buttons.Reel);
                    return;
                case TunaStage.Dart:Doing="Gaffing a tuna";if(Go(ref cmd,rail,.06f)){Look(ref cmd,s.At);Ask(TunaAct.Gaff);}return;
                case TunaStage.Gaffed:Doing="Roping a tuna";if(Go(ref cmd,rail,.06f)){Look(ref cmd,s.At);Ask(TunaAct.Rope);}return;
                case TunaStage.Roped:
                    if(!s.Cut){Doing="Bleeding a tuna";if(Go(ref cmd,rail,.06f)){Look(ref cmd,s.At);Ask(TunaAct.Bleed);}return;}
                    if(s.Bled<1){Doing="Letting it bleed";Go(ref cmd,TunaRig.Gate);return;}
                    Doing="Hauling a tuna aboard";
                    if(!Go(ref cmd,TunaRig.Gate,.3f))return;
                    if(!s.Hauls(slot)){Ask(TunaAct.Haul);return;}
                    if(seq%16==0){lastPull=lastPull==Buttons.Reel?Buttons.Ease:Buttons.Reel;Press(ref cmd,lastPull);}
                    return;
                case TunaStage.Deck:
                    Doing="Icing a tuna";
                    if(s.Guts<TunaRig.Cuts){if(Go(ref cmd,TunaRig.Bed,.4f)){Look(ref cmd,s.At);Ask(TunaAct.Gut);}}
                    else if(s.HasIce(slot)){if(Go(ref cmd,TunaRig.Bed,.4f))Ask(TunaAct.Pack);}
                    else if(AtChest(ref cmd))Ask(TunaAct.TakeIce);
                    return;
            }
        }
    }
}
