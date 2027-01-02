using System;
using Minnow.Pots;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2;
using Chore=Minnow.Heron.Job; // Minnow.Job is a crew role. This one is a station on the Heron.
using Minnow.Heron;

namespace Minnow
{
    // The two bigger boats. The player brings her to the fish and holds her still, and the deckhand does the rest.
    public sealed partial class Deckhand
    {
        // Fish in the ring worth a haul: one box, or what the bait tank still has room for when that is less.
        int Enough=>w.Ship.Plant.Poles is PoleRig rig?Math.Clamp(PoleRig.Tank-rig.Bait,1,HeronShip.PerBox):HeronShip.PerBox;
        const int patience=1500;                  // Ticks the ring net waits in the water for more fish, 30 seconds.
        public MarketFish Target;                 // What the contract asks for, so that it can fit the shrimp net or the dredge.
        int inWater;                              // Ticks the net has lain in the water.
        int neutral;                              // Ticks the engine has been in neutral while nothing holds the dredge.
        const int stopped=250;                    // So many of those mean that the skipper wants the dredge up, 5 seconds. Less is the pause that frees it from a boulder.
        bool jammed;                              // It locked the chute to free a jam or mend the handwheel, so it unlocks it again.

        // ---- The Blue Heron ----
        // x, z: model metres, as in HeronDeck. low: in the hold.
        static V Spot(float x,float z,bool low=false)=>new V(x,low?HeronHull.Low:HeronDeck.Height(x,z,false),z-HeronHull.Mid);
        readonly BenchHand hand=new BenchHand();  // Plays the games at the three benches.
        // Walks to a station and presses its key. alt: R instead of E.
        void Do(ref Command cmd,V at,Chore job,bool alt=false){if(Go(ref cmd,at) && Ready())w.ShipRequest(Id,++click,job,alt,hull);}
        void Heron(ref Command cmd)
        {
            var ship=w.Ship;var p=ship.Plant;var t=ship.Trawl;
            bool low=Self.Pos.Y<-1,box=Self.Hands==HandPose.Crate; // low: in the hold. box: a crate in its arms.
            inWater=p.NetPhase==2?inWater+1:0;
            if(Self.Hands==HandPose.Pusher){w.Act(slot,ActionKey.Drop,hull);return;}
            var chute=Spot(.4f,8.67f,true);       // Below, where the crates come down.
            int bay=Rack(p);                      // The rack it fills now, or -1 when all are full.
            if(!p.Power && w.Readings.Red==0)
            {
                Doing="Resetting the breaker";
                if(box && !low)Do(ref cmd,Spot(-1.3f,8.17f),Chore.Return); // No crate goes down the ladder in anybody's arms.
                else if(box)w.Act(slot,ActionKey.Drop,hull);else Do(ref cmd,Spot(1.36f,5.4f,true),Chore.Power);
                return;
            }
            bool broken=p.Fault!=0 || p.Damage;   // The chute is jammed, or a crate broke its handwheel. Both need the feed locked and somebody below.
            if(broken || jammed)
            {
                Doing=p.Damage?"Mending the handwheel":"Freeing the chute";
                if(box && low){Shelve(ref cmd,p,bay);return;}
                if(box){Do(ref cmd,Spot(-1.3f,8.17f),Chore.Return);return;}
                if(broken && !p.Locked){jammed=true;Do(ref cmd,Spot(.6f,8.67f),Chore.Lock);return;}
                if(broken)
                {
                    if(!Go(ref cmd,chute))return;
                    var job=p.Context(slot);
                    if(job==Chore.Wind)cmd.Keys=Buttons.Work;else Do(ref cmd,chute,job);
                    return;
                }
                if(p.Locked)Do(ref cmd,Spot(.6f,8.67f),Chore.Unlock);else jammed=false;
                return;
            }
            if(!box && Bait(ref cmd,ship))return;
            if(low)
            {
                Doing="Stowing boxes";
                if(box){Shelve(ref cmd,p,bay);return;}
                int crate=Array.FindIndex(p.Loose,c=>c.On); // A crate on the hold floor.
                if(crate>=0 && bay>=0)
                {
                    var at=Spot(p.Loose[crate].X,p.Loose[crate].Z,true);
                    if(Go(ref cmd,at,1) && Ready())w.ShipRequest(Id,++click,Chore.Pickup,false,hull);
                    return;
                }
                if(p.Waiting>0 && bay>=0){if(Go(ref cmd,chute) && p.Drop<=0)Do(ref cmd,chute,Chore.Take);return;}
                if(Shutting(ref cmd,p))return;
            }
            else
            {
                // Down when two crates wait, when no more are coming, or when it left a rack open.
                bool more=p.Raw+p.Sorted+p.Cut>0;
                if(!box && (p.Waiting==2 || !more && p.Waiting>0 || !more && Array.Exists(p.Loose,c=>c.On)) && bay>=0){Doing="Stowing boxes";Go(ref cmd,chute);return;}
                if(!box && !more && p.Waiting==0 && Shutting(ref cmd,p))return;
            }
            Doing="Working the catch";
            if(box){if(Go(ref cmd,Spot(.6f,8.67f)) && p.CanFeed && Ready())w.ShipRequest(Id,++click,Chore.Load,false,hull);return;}
            if(p.NetPhase==2 && Haul(ship)){Winch(ref cmd,ship);return;}
            if(p.NetPhase==3 && t.On){Doing=t.Dredging?"Clear of the dredge":"Clear of the cod end";Go(ref cmd,Spot(2.6f,3.2f));return;}
            if(t.Landed && !t.Open){Doing=t.Dredging?"Dumping the dredge":"Untying the cod end";Do(ref cmd,Spot(Minnow.Heron.HeronTrawl.Knot.X,Minnow.Heron.HeronTrawl.Knot.Y),Chore.Untie);return;}
            if(t.Landed || t.Loose.Exists(f=>f.Fall==0)){Toss(ref cmd,t);return;}
            if(t.Table.Busy)
            {
                Doing="Sorting shrimp";
                if(Go(ref cmd,Spot(-1.4f,5.17f)))Pick(ref cmd,t.Table,HeronHull.Mid,ShrimpTable.Top,ShrimpTable.Left-.15f);
                return;
            }
            if(t.Shuck.Busy)
            {
                Doing="Shucking scallops";
                if(Go(ref cmd,Spot(-1.4f,5.17f)))Open(ref cmd,t.Shuck);
                return;
            }
            int bench=p.Raw>0?0:p.Sorted>0?1:p.Cut>0?2:-1; // The bench it works at, as in HeronDeck.Bench. It finishes one before it goes to the next.
            if(bench>=0)
            {
                var at=Spot(-1.3f,5.17f+1.5f*bench);
                if(Go(ref cmd,at) && !hand.Step(ref cmd,t,bench,slot,Self.Pos+V.UnitZ*HeronHull.Mid) && bench>0)Do(ref cmd,at,bench==1?Chore.Cut:Chore.Pack);
                return;
            }
            Winch(ref cmd,ship);
        }
        // Throws bait and runs the spray while somebody fishes with a pole. False when nobody does, there is nothing to throw it to, or the hold takes no more of that school.
        bool Bait(ref Command cmd,HeronShip ship)
        {
            var p=ship.Plant;var rig=p.Poles;
            if(rig==null || rig.School==0 || rig.Bait==0 || !Array.Exists(rig.Poles,x=>x.Seat>=0) || ship.PoleRoom(rig.School)<=rig.Flying)return false;
            if(Self.Pos.Y<-1 && Shutting(ref cmd,p))return true; // Below, it shuts the open rack before it goes up.
            Doing="Throwing bait";
            var at=Spot(PoleRig.Well.X,PoleRig.Well.Y);
            if(!rig.Spray)Do(ref cmd,at,Chore.Spray,true);else if(rig.Frenzy<.6f)Do(ref cmd,at,Chore.Chum);else Go(ref cmd,at);
            return true;
        }
        // The rack to fill: the shorter of two, one on each side, so that she stays level. The others when those are full.
        static int Rack(Minnow.Heron.HeronWatch p)
        {
            int best=-1;
            for(int k=0;k<12;k++)
            {
                int b=k/2+(k%2==0?0:6);           // 0, 6, 1, 7 and so on.
                if(p.Count[b]>=8)continue;
                if(!p.Shut[b])return b;           // One it has open already.
                if(best<0 || k<2 && p.Count[b]<p.Count[best])best=b;
            }
            return best;
        }
        static V Bay(int b)=>Spot(b<6?-.45f:.45f,HeronDeck.BayZ[b],true);
        void Shelve(ref Command cmd,Minnow.Heron.HeronWatch p,int bay)
        {
            Doing="Stowing boxes";
            if(bay<0 || !Go(ref cmd,Bay(bay)))return;
            if(p.Shut[bay]){Do(ref cmd,Bay(bay),Chore.Gate,true);return;}
            if(p.Gate[bay]>=.97f)Do(ref cmd,Bay(bay),Chore.Stow);
        }
        // Shuts a rack that stands open, because only what lies behind a shut gate is booked. False when all are shut.
        bool Shutting(ref Command cmd,Minnow.Heron.HeronWatch p)
        {
            int b=Array.FindIndex(p.Shut,x=>!x);
            if(b<0)return false;
            Doing="Shutting a rack";Do(ref cmd,Bay(b),Chore.Release,true);
            return true;
        }
        // Counts how long the skipper has had the engine in neutral. Runs in every tick, whatever the deckhand is doing, so that two stops never add up.
        void CountNeutral(HeronShip ship)
        {
            const float idle=.05f; // Largest engine setting that is neutral, forward or back. Not 0, because no key sets the lever there: W and S move it by .011 a tick. Not the .1 that frees a boulder, because she tows at about a knot with it.
            neutral=ship.Plant.NetPhase==2 && !ship.Trawl.Fast && MathF.Abs(ship.Plant.Throttle)<=idle?neutral+1:0;
        }
        // The net in the water should come in now.
        bool Haul(HeronShip ship)
        {
            var p=ship.Plant;var t=ship.Trawl;float knots=MathF.Abs(p.Knots);
            // The trawl comes in once the skipper stops, or when it holds all that there is room for. The dredge is towed so slowly that its speed says nothing.
            if(t.Dredging)return knots<3 && (t.Broke || !t.Fast && t.Bag>0 && (neutral>=stopped || t.Stuffed || t.BoxCount()>=HeronShip.MaxBoxes-(ship.Aboard-t.BoxCount())));
            if(t.On)return t.Bag>0 && (knots<1 || t.Stuffed || t.BoxCount()>=HeronShip.MaxBoxes-(ship.Aboard-t.BoxCount())) && knots<3;
            return knots<3 && (inWater>150 && ship.InRing>=Enough && ship.Whole || inWater>patience); // The whole school, unless the last of it stays away.
        }
        void Winch(ref Command cmd,HeronShip ship)
        {
            var p=ship.Plant;var t=ship.Trawl;var at=Spot(.3f,1.45f); // Beside the winch controls.
            bool fast=MathF.Abs(p.Knots)>=3;     // It does not work the winch at this speed. The winch itself starts at up to 3 knots.
            if(p.NetPhase==2){Doing=Haul(ship)?"Hauling the net":t.Fast?"Fast on a boulder. Engine to neutral":t.Dredging?"Tow the dredge slowly. Engine to neutral to haul":t.On?"Tow the net, then stop":fast && (ship.InRing>=Enough || inWater>patience)?"Slow down to haul the net":"Waiting for fish in the ring";if(Haul(ship))Do(ref cmd,at,Chore.Net);return;}
            if(p.NetPhase!=0){Doing="At the net";return;}
            if(ship.Full){Doing="The hold is full";return;}
            if(p.Poles?.Bait>0 && p.Poles.School>0){Doing="Take a pole and fish";return;}
            if(p.Poles?.Bait==PoleRig.Tank){Doing="The bait tank is full";return;}
            if(t.Mend.Wanted){Doing="Waiting for the net to be mended";return;} // It never sends anybody over the side.
            bool shrimp=Target==MarketFish.Shrimp && !t.Shrimping && ShrimpGround.Here;
            if(shrimp || Target==MarketFish.Scallop && !t.Dredging && ScallopGround.Here){Doing=shrimp?"Fitting the shrimp net":"Fitting the dredge";Do(ref cmd,at,t.Next,true);return;}
            bool there=t.On?ship.SchoolRange>0 && ship.SchoolRange<80:ship.InRing>=Enough; // Fish are where the net can take them.
            Doing=!there?t.Dredging?"Take the boat over a scallop bed":"Waiting for a school":fast?"Slow down to shoot the net":"Shooting the net";
            if(there && !fast)Do(ref cmd,at,Chore.Net);
        }
        // Throws loose fish into the hatch by hand.
        void Toss(ref Command cmd,Minnow.Heron.HeronTrawl t)
        {
            Doing="Clearing the deck";
            var here=Self.Pos+V.UnitZ*HeronHull.Mid;
            if(Self.Pos.Y>=-1 && t.Nearest(here)>=0){if(wait==0 && w.ShipRequest(Id,++click,Chore.Toss,true,hull))wait=76;return;}
            V best=Self.Pos;float near=99;        // The closest place from which one can be reached.
            foreach(var f in t.Loose)
            {
                if(f.Fall!=0)continue;
                for(int k=0;k<8;k++)
                {
                    var at=Spot(f.At.X+.55f*MathF.Cos(k*.785f),f.At.Y+.55f*MathF.Sin(k*.785f));
                    float d=Footpath.Range(Self.Pos,at);
                    if(d<near && Deck.Supported(at) && !Deck.Blocked(at,1.78f,0)){near=d;best=at;}
                }
            }
            if(near<99)Go(ref cmd,best);
        }

        // Clears a sorting table with the hand: takes one stray after the other from behind and carries it past the rim.
        // mid: from deck metres forward to the table's own. top: height of the table. over: across the boat, just past the rim they go over.
        int beat;                                 // Ticks spent on the stray it reaches for, or holds.
        bool holding;                             // That stray was in its hand in the last tick.
        void Pick(ref Command cmd,SortTable table,float mid,float top,float over)
        {
            int k=Array.FindIndex(table.Strays,c=>c.On && c.Seat==slot);
            if(k>=0!=holding){holding=!holding;beat=0;}
            beat++;
            if(k<0)k=Array.FindIndex(table.Strays,c=>c.On && c.Seat<0 && c.Air==0);
            if(k<0)return;
            var s=table.Strays[k];
            Point(ref cmd,holding?new F(over,s.At.Y):s.At-SortTable.Way(s.Yaw)*.08f,mid,top);
            if(holding?beat<15:beat%40>=20)cmd.Keys=Buttons.Reel; // Every grab is a new press.
        }

        // Looks at a place on a table, which puts the hand there. spot: that place. mid, top: as in Pick.
        void Point(ref Command cmd,F spot,float mid,float top)
        {
            var to=spot-new F(Self.Pos.X,Self.Pos.Z+mid); // From the feet to it.
            cmd.Yaw=MathF.Atan2(to.X,to.Y)*57.29578f;
            cmd.Pitch=MathF.Atan2(SortTable.Eye-top-SortTable.Over,to.Length())*57.29578f;
        }
        int stage;                                // Of the scallop in its hand in the last tick, -1 without one.
        // Shucks one scallop after the other: slides the knife to and fro at a safe .6 metres a second, and flicks at 2 to open the shell.
        void Open(ref Command cmd,ShuckTable table)
        {
            int k=table.Held(slot),now=k<0?-1:table.Shells[k].Stage;
            if(now!=stage){stage=now;beat=0;}
            beat++;
            if(k<0)k=Array.FindIndex(table.Shells,s=>s.On && s.Seat<0);
            if(k<0)return;
            float along=now<0?0:now==Shell.Slit?beat*.04f:.12f*MathF.Sin(beat*.1f); // Metres from the middle of the shell.
            Point(ref cmd,table.Shells[k].At+new F(0,along),HeronHull.Mid,ShrimpTable.Top);
            if(now>=0 || beat%40>=20)cmd.Keys=Buttons.Reel;
        }

        // ---- The Northbound ----
        const float apart=15;                     // Metres between two pots.
        void Do(ref Command cmd,V at,CrabJob job){if(Go(ref cmd,at) && Ready())w.CrabRequest(Id,++click,job,hull);}
        void Northbound(ref Command cmd)
        {
            var s=w.Crab;bool low=Self.Pos.Y<-1;  // low: below deck.
            int held=s.Held(slot);
            int At(BasketPlace place)=>Array.FindIndex(s.Live,b=>b.Place==place);
            if(held>=0)
            {
                Doing="Carrying a basket";
                if(!low){if(At(BasketPlace.Receiver)<0)Do(ref cmd,NorthboundHull.Intake,CrabJob.Lower);else w.Act(slot,ActionKey.Drop,hull);return;}
                for(int n=0;n<NorthboundShip.Baskets;n++)if(s.InWell(n)<0){Do(ref cmd,NorthboundHull.Well(n%NorthboundShip.Wells),CrabJob.Seat);return;}
                return;
            }
            if(!s.Power && w.Readings.Red==0){Doing="Resetting the breaker";Do(ref cmd,NorthboundHull.Service,CrabJob.Power);return;} // Before the pot, because the rail and the breaker are two places.
            // Crab without water loses half its price in a minute, so these two come before the pot.
            if(s.Blocked){Doing="Clearing the return pipe";Do(ref cmd,NorthboundHull.Valve,CrabJob.Clear);return;}
            for(int n=0;n<NorthboundShip.Baskets;n++)
            {
                int b=s.InWell(n);
                if(b>=0 && !s.Live[b].Latched){Doing="Latching a well";Do(ref cmd,NorthboundHull.Well(n%NorthboundShip.Wells),CrabJob.Latch);return;}
            }
            bool holds=s.Inside>=0 || s.Open && s.AnyJar && !s.Pots[s.Rail].Bait; // For a crewmate's bait. It looks after the crab below meanwhile, and never tips anybody over the side.
            if(s.Rail>=0 && !holds)
            {
                Doing="Working a pot";
                if(!Go(ref cmd,NorthboundHull.Guide))return;
                Look(ref cmd,NorthboundHull.Launcher);
                if(s.Context(slot,Self.Pos,false,false,out _)==CrabJob.Lead && Ready())w.CrabRequest(Id,++click,CrabJob.Lead,hull);
                cmd.Keys=CrabCrew.Hold(s.Pose,true)|CrabCrew.Hold(s.Pose,false); // Alone at the rail it works both controls.
                return;
            }
            if(At(BasketPlace.Receiver)>=0){Doing="Taking a basket below";Do(ref cmd,NorthboundHull.Receiver,CrabJob.Take);return;}
            if(holds){Doing="Waiting for the bait";if(Go(ref cmd,NorthboundHull.Guide))Look(ref cmd,NorthboundHull.Launcher);return;}
            int dropped=At(BasketPlace.Deck);
            if(dropped>=0){Doing="Picking up a basket";if(Go(ref cmd,s.Live[dropped].Point,.6f) && Ready())w.CrabRequest(Id,++click,CrabJob.Pickup,hull);return;}
            if(s.Table>0 && !s.Full)
            {
                Doing="Sorting crab";
                if(!Go(ref cmd,NorthboundHull.Sorting))return;
                if(s.Back.Count>0)Pick(ref cmd,s.Back,NorthboundHull.Mid,CrabTable.Top,CrabTable.Right+.15f);
                else Do(ref cmd,NorthboundHull.Sorting,CrabJob.Sort);
                return;
            }
            if(s.Full){Doing="The live wells are full";return;}
            bool slow=Fishery.Flat(hull.Velocity).Length()<NorthboundShip.WorkSpeed;
            int down=0,used=0,stowed=0;           // Pots in the water, baskets in use, and pots aboard.
            foreach(var q in s.Pots)if(q.State==CrabPotState.Down)down++;else if(q.State==CrabPotState.Aboard)stowed++;
            foreach(var b in s.Live)if(b.Place!=BasketPlace.None)used++;
            bool more=stowed>0 && down+used<NorthboundShip.Baskets; // Another pot can go down.
            V rail=hull.World(NorthboundHull.Launcher);
            int near=CrabGround.Nearest(rail);    // Crab ground closest to the launcher.
            if(s.Hooks(hull))
            {
                Doing=!s.BuoyDone?more && s.Spare(near)>0?"Move on for the next pot":"Pot still filling":slow?"Lifting a pot":"Slow down to lift the pot";
                if(s.BuoyDone && slow)Do(ref cmd,NorthboundHull.Guide,CrabJob.Recover);
                else Go(ref cmd,NorthboundHull.Guide);
                return;
            }
            bool ground=CrabGround.Here && Inlet.Range(rail,CrabGround.All[near].Point)<=CrabGround.Radius-1;
            bool empty=s.BuoyDone && s.BuoyCrab==0; // The pots in the water stand where no crab are left.
            if(!more){Doing=empty?"No crab left there, fetch the pots":"Pots are down";Go(ref cmd,NorthboundHull.Guide);return;}
            bool clear=s.BuoyRange<0 || s.BuoyRange>=apart; // Far enough from the pot that the readout names.
            if(ground && s.Spare(near)<=0){Doing=s.BuoyRange>=0 && !empty?"Pots are down":"No crab left here, try another ground";Go(ref cmd,NorthboundHull.Guide);return;}
            Doing=!ground?"Waiting for crab ground":!clear?"Move on for the next pot":slow?"Ready with the next pot":"Slow down to set a pot";
            if(ground && slow && clear)Do(ref cmd,NorthboundHull.Guide,CrabJob.Launch);
        }
        // How close another pot may be comes from the readout, which names the fullest pot. shortcut: with two pots down the other one may lie nearer, give NorthboundShip a nearest pot when that matters
    }
}
