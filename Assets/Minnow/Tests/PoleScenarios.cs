using System;
using System.IO;
using System.Linq;
using Minnow.Heron;
using V=System.Numerics.Vector3;
using Chore=Minnow.Heron.Job;

namespace Minnow
{
    // Pole-and-line fishing for skipjack in Noio Bay: the grounds, the bait, the frenzy, the swing and what lands on deck.
    public static partial class Scenarios
    {
        // Runs a test aboard the Blue Heron in Noio Bay and puts the usual boat and region back.
        static void OnNoio(Action test)=>OnHeron(()=>
        {
            Region.Use(RegionId.NoioBay);
            try{test();}finally{Region.Use(RegionId.GullInlet);}
        });
        static int First(HeronTrip t,StockKind kind)=>Array.FindIndex(t.W.Grounds.Groups,g=>g.Species==kind); // First school of a kind.
        // Lies still metres east of the middle of a school.
        static void Beside(HeronTrip t,int school,float metres=8)=>t.Hull=Hull(t.W.Grounds.Groups[school].Center+V.UnitX*metres);
        // One haul of the ring net over a school of bait.
        static void Net(HeronTrip t)=>t.Haul(First(t,PoleRig.Nehu));

        // A scripted fisher: looks at the water, and flicks the view up lag ticks after a bite shows.
        sealed class Fisher
        {
            readonly HeronTrip trip;readonly ulong id;readonly int pole,lag;int seen; // seen: ticks since the bite came up.
            float pitch=30;                             // Degrees below level.
            public Fisher(HeronTrip trip,ulong id,int pole,int lag=15){this.trip=trip;this.id=id;this.pole=pole;this.lag=lag;}
            public void Stand(){trip.Stand(id,PoleRig.Rail[pole].X,PoleRig.Rail[pole].Y);trip.Must(id,Chore.TakePole);}
            public void Step(int tick)
            {
                var p=trip.Ship.Plant.Poles.Poles[pole];
                seen=p.Phase==PolePhase.Bite?seen+1:0;
                pitch=seen>lag?MathF.Max(-20,pitch-5):MathF.Min(30,pitch+4);
                trip.Inputs[trip.W.Find(id)]=new Command{Seq=tick,Yaw=90,Pitch=pitch};
            }
        }

        static void PoleGrounds()=>OnNoio(()=>
        {
            var map=NoioBay.Map;
            foreach(var g in NoioFish.Sea)
            {
                Check(NoioBay.Routes.Any(r=>map.Leg(r[^1],g.Point)),g.Name+" cannot be reached");
                for(int d=0;d<360;d+=10)Check(map.Depth(g.Point+Soundings.Unit(d)*(NoioFish.SeaRange+PoleRig.Reach))>8,g.Name+" has a reef in the way at "+d);
                Check(NoioFish.At(g.Point)==PoleRig.Skipjack,"guests take it for bait");
            }
            foreach(var g in NoioFish.Bay)
            {
                Check(NoioBay.Routes.Any(r=>r.Any(turn=>map.Leg(turn,g.Point))),g.Name+" cannot be reached");
                for(int d=0;d<360;d+=10)Check(map.Depth(g.Point+Soundings.Unit(d)*22)>4,g.Name+" is too shallow at "+d);
                Check(NoioFish.At(g.Point)==PoleRig.Nehu,"guests take it for skipjack");
            }
            foreach(int seed in new[]{1,83,977})
            {
                var day=map.Open(seed);
                for(int t=0;t<30000;t++)
                {
                    day.Advance(Harbor.Berth,0,0);
                    if(t%500==0)foreach(var s in day.Groups.Skip(1))Check(s.Feeding>0==(s.Species==PoleRig.Skipjack) && s.Velocity.Length()<1,"birds over "+s.Species+", speed "+s.Velocity.Length());
                }
            }
        });
        // Bait: into the tank and never into a box, no more than fits, and half of it dies without water.
        static void PoleBait()=>OnNoio(()=>
        {
            var t=new HeronTrip(2);t.Run(1);
            var plant=t.Ship.Plant;var rig=plant.Poles;
            t.Stand(1,PoleRig.Well.X,PoleRig.Well.Y);Check(!t.Do(1,Chore.Chum),"no bait yet");
            Net(t);
            Check(rig.Bait==PoleRig.Tank && plant.Raw==0 && t.Ship.Aboard==0 && t.Ship.Trawl.Loose.Count==0,"one haul fills the tank, got "+rig.Bait+" and boxes "+plant.Raw);
            rig.Fill(-5);int left=t.W.Grounds.Captured;Net(t); // The next one takes no more than there is room for.
            Check(rig.Bait==PoleRig.Tank && t.W.Grounds.Captured==left+5,"a full tank, got "+rig.Bait);
            plant.Power=false;t.Run(PoleRig.DryTicks-5);Check(rig.Bait==PoleRig.Tank,"a short outage does no harm");
            plant.Power=true;t.Run(1000);plant.Power=false;t.Run(900);Check(rig.Bait==PoleRig.Tank,"they recover while the water runs");
            t.Run(200);Check(rig.Bait==PoleRig.Tank/2,"half die without water, left "+rig.Bait);
            plant.Power=true;t.Stand(1,PoleRig.Well.X,PoleRig.Well.Y);
            Check(t.Do(1,Chore.Chum) && !t.Do(1,Chore.Chum) && rig.Bait==PoleRig.Tank/2-1,"one scoop at a time");
            Check(rig.Frenzy==0,"nobody there to eat it");
            // Two players who both want the spray on don't switch it off again.
            t.Stand(2,PoleRig.Well.X+.5f,PoleRig.Well.Y);t.Must(1,Chore.Spray,true);
            Check(!t.Do(2,Chore.Spray,true) && rig.Spray,"the second press leaves the spray on");
            t.Must(2,Chore.StopSpray,true);Check(!rig.Spray,"the spray stops");
            // The warning is about the outage, not about the minute after it.
            plant.Power=false;t.Run(400);Check(rig.Line(plant).StartsWith("No water"),"a warning during the outage");
            plant.Power=true;t.Run(1);Check(rig.Dry>250 && !rig.Line(plant).StartsWith("No water"),"no warning once the water runs");
            // The trawl takes neither the bait nor skipjack, so it stays ashore.
            t.Stand(1,.3f,1.45f);Check(!t.Do(1,Chore.FitTrawl,true),"a trawl in Noio Bay");
            Check(!t.Do(1,Chore.Net,true) && plant.NetPhase==0,"R lets the ring net go");t.Must(1,Chore.Net);
            // Elsewhere there are no poles, and the packet stays as it was.
            Region.Use(RegionId.GullInlet);t=new HeronTrip(1);t.Run(1);Check(t.Ship.Plant.Poles==null && Seen(t).Plant.Poles==null,"poles outside Noio Bay");
        });
        // The frenzy: starts with bait, needs a slow boat, ends by itself, and the school stays down for a while.
        static void PoleFrenzy()=>OnNoio(()=>
        {
            var t=new HeronTrip(3);t.Run(1);var rig=t.Ship.Plant.Poles;Net(t);Net(t);
            int school=First(t,PoleRig.Skipjack);
            Beside(t,school);t.Run(1);Check(rig.School==school && rig.Frenzy==0,"in reach");
            t.Hull=Hull(t.W.Grounds.Groups[school].Center,2.5f);t.Run(2);Check(rig.School==0,"a fast boat leaves them behind");
            Beside(t,school,PoleRig.Reach+3);t.Run(1);Check(rig.School==0,"too far off");
            var fisher=new Fisher(t,2,0);fisher.Stand();int tick=1;
            void Go(int ticks,bool feed)
            {
                for(int i=0;i<ticks;i++)
                {
                    Beside(t,school);
                    if(feed && rig.Frenzy<.6f && rig.Bait>0)t.Do(1,Chore.Chum);
                    fisher.Step(tick++);t.Run(1);
                }
            }
            t.Stand(1,PoleRig.Well.X,PoleRig.Well.Y);t.Must(1,Chore.Spray,true);
            Go(600,false);Check(rig.Poles[0].Landed==0,"no bait, no bites");
            int before=rig.Bait;
            for(int i=0;i<PoleRig.Hunger*2 && t.W.Grounds.Groups[school].Alarm<.9f;i++)Go(1,true);
            Check(rig.School==0 && t.W.Grounds.Groups[school].Feeding==0,"they go down as suddenly as they came, and the birds leave");
            Check(rig.Poles[0].Landed>=8,"fish for one pole: "+rig.Poles[0].Landed);
            Check(before-rig.Bait is >=6 and <=14,"scoops for one school: "+(before-rig.Bait));
            Console.WriteLine($"      One school: {rig.Poles[0].Landed} fish on one pole, {before-rig.Bait} scoops of bait");
            Go(PoleRig.Away-200,false);Check(rig.School==0,"still down");Go(300,false);Check(rig.School==school,"up again");
        });
        // The swing: too early and too late catch nothing, and a flying fish knocks down whoever stands behind.
        static void PoleSwing()=>OnNoio(()=>
        {
            HeronTrip Fishing(int lag,out Fisher fisher)
            {
                var t=new HeronTrip(3);t.Run(1);Net(t);Beside(t,First(t,PoleRig.Skipjack));
                fisher=new Fisher(t,2,1,lag);fisher.Stand();
                t.Stand(1,PoleRig.Well.X,PoleRig.Well.Y);t.Must(1,Chore.Spray,true);return t;
            }
            PoleRig.Pole Fish(HeronTrip t,Fisher fisher,int ticks,Action each=null)
            {
                var pole=t.Ship.Plant.Poles.Poles[1];
                for(int tick=1;tick<ticks;tick++)
                {
                    Beside(t,First(t,PoleRig.Skipjack));if(t.Ship.Plant.Poles.Frenzy<.6f)t.Do(1,Chore.Chum);
                    fisher.Step(tick);t.Run(1);each?.Invoke();
                }
                return pole;
            }
            var slow=Fishing(PoleRig.BiteTicks+5,out var late);var p=Fish(slow,late,1500);
            Check(p.Landed==0 && p.Lost>2,"too late: they shake off, "+p.Lost);
            var good=Fishing(15,out var quick);int stock=good.W.Grounds.Groups[First(good,PoleRig.Skipjack)].Stock,fell=0;
            good.Stand(3,1.5f,PoleRig.Rail[1].Y);       // Right behind the pole.
            p=Fish(good,quick,1500,()=>{if(good.W.Crew[2].Mode!=Mode.Deck)fell++;});
            Check(p.Landed>3 && fell>0,"a fish hits whoever stands behind, landed "+p.Landed);
            int gone=stock-good.W.Grounds.Groups[First(good,PoleRig.Skipjack)].Stock;
            Check(gone==p.Landed && good.W.Grounds.Captured==p.Landed+PoleRig.Tank,"every fish leaves the school once, "+gone+" of "+p.Landed);
            // Hanging the pole up with a fish in the air and taking it again at once doesn't lose the fish.
            for(int tick=1500;tick<4000 && p.Phase!=PolePhase.Fly;tick++){Beside(good,First(good,PoleRig.Skipjack));if(good.Ship.Plant.Poles.Frenzy<.6f)good.Do(1,Chore.Chum);quick.Step(tick);good.Run(1);}
            Check(p.Phase==PolePhase.Fly,"no fish in the air");
            int lying=good.Ship.Trawl.Loose.Count;       // Fish on deck before this one.
            good.Must(2,Chore.HangPole);good.Run(1);
            Check(!good.Do(2,Chore.TakePole),"took a pole whose fish is in the air");
            good.Run(PoleRig.FlyTicks);
            Check(good.Ship.Trawl.Loose.Count==lying+1,"the fish in the air lands");good.Must(2,Chore.TakePole);
            // Yanking without a bite only costs time.
            var early=Fishing(15,out var idle);early.Must(2,Chore.HangPole);idle.Stand();
            for(int tick=1;tick<400;tick++){early.Inputs[1]=new Command{Seq=tick,Yaw=90,Pitch=tick%40<20?30:-20};early.Run(1);}
            Check(early.Ship.Plant.Poles.Poles[1].Landed==0,"nothing on the hook");
            early.Stand(2,.3f,8);early.Run(2);Check(early.Ship.Plant.Poles.Held(1)<0,"walking off hangs the pole up");
        });
        // The last box of a full hold waits for a fish in the air, also when the school is gone before it lands.
        static void PoleLastBox()=>OnNoio(()=>
        {
            var t=new HeronTrip(2);t.Run(1);var ship=t.Ship;var rig=ship.Plant.Poles;var pole=rig.Poles[1];Net(t);
            int school=First(t,PoleRig.Skipjack),tick=1;
            for(int b=0;b<12;b++)ship.Plant.Count[b]=7; // Made up, so that there is room for twelve more boxes.
            for(int n=0;n<44;n++)                        // Eleven boxes from other schools, dropped through the hatch.
            {
                ship.Trawl.Swing(school+1+n/16,n%16,new System.Numerics.Vector2(0,(HeronTrawl.HatchAft+HeronTrawl.HatchFore)/2),default,0,0);
                if(n%4==3)t.Run(100);                    // Four at once, so that they share a box.
            }
            Toss(t);Check(ship.Plant.Raw==11 && ship.Aboard==95,"eleven boxes, got "+ship.Aboard);
            var fisher=new Fisher(t,2,1);
            for(int want=1;want<=2;want++)               // The first fish goes down the hatch, the second is still in the air.
            {
                t.Stand(1,PoleRig.Well.X,PoleRig.Well.Y);fisher.Stand();
                while(pole.Landed<want)
                {
                    Check(tick<6000,"no fish");Beside(t,school);if(rig.Frenzy<.6f)t.Do(1,Chore.Chum);
                    fisher.Step(tick++);t.Run(1);
                }
                t.Must(2,Chore.HangPole);
                if(want==1){t.Run(PoleRig.FlyTicks);Toss(t);}
            }
            Check(pole.Phase==PolePhase.Fly && ship.Trawl.Loose.Count==0 && ship.Full,"one in the last box and one in the air");
            Beside(t,school,200);t.Run(PoleRig.FlyTicks+5);Toss(t);
            Check(ship.Plant.Raw==12 && ship.Aboard==HeronShip.MaxBoxes && Raw(ship)==46,$"both in the last box, got {ship.Aboard} boxes and {Raw(ship)} fish");
        });
        // Player 1 throws whatever lies on deck into the hatch, as after a tow. Does nothing while the deck is clear.
        static void Toss(HeronTrip t)
        {
            var ship=t.Ship;
            for(int n=0;n<9000 && ship.Trawl.Loose.Count>0;n++)
            {
                if(n%80==0)              // Beside the first of them, as close as one can stand.
                {
                    var f=ship.Trawl.Loose[0];
                    t.W.Crew[0].Board(Enumerable.Range(0,1600).Select(i=>new V(-2.4f+.2f*(i%25),0,.3f+.15f*(i/25)-HeronHull.Mid))
                        .Where(p=>!Deck.Blocked(p,1.78f,0) && Deck.Supported(p)).OrderBy(p=>HeronDeck.Range(p+V.UnitZ*HeronHull.Mid,f.At.X,f.At.Y)).First());
                }
                t.Do(1,Chore.Toss,true);
                t.Run(1);
            }
            Check(ship.Trawl.Loose.Count==0,"fish left on deck: "+string.Join(" ",ship.Trawl.Loose.Select(f=>f.At)));t.Run(5);
        }
        // Two players at one school: player 1 throws the bait and player 2 swings, until it goes down, the bait or room runs out, or ticks are over.
        // Then they clear the deck and stow every box. commit: puts the boxes in a company's books, null only counts them. Returns fish swung aboard.
        static int Poled(HeronTrip t,int school,int ticks,Func<CargoItem[],bool> commit)
        {
            var ship=t.Ship;var rig=ship.Plant.Poles;var fish=t.W.Grounds.Groups[school];int before=rig.Poles[1].Landed;
            Beside(t,school);t.Stand(1,PoleRig.Well.X,PoleRig.Well.Y);if(!rig.Spray)t.Must(1,Chore.Spray,true);
            var fisher=new Fisher(t,2,1);fisher.Stand();int from=t.W.Fishing.Hold.Clock; // from: trip tick on which they began.
            for(int tick=t.Inputs[1].Seq+1;t.W.Fishing.Hold.Clock-from<ticks && fish.Alarm<.9f && fish.Stock>0 && rig.Bait>0 && !ship.Full;tick++)
            {
                Beside(t,school);if(rig.Frenzy<.6f)t.Do(1,Chore.Chum);
                fisher.Step(tick);t.Run(1);
            }
            t.Must(2,Chore.HangPole);t.Hull=Hull(t.Hull.Origin+V.UnitX*200);t.Run(100); // Away from the school, so that its last box closes.
            Toss(t);
            int bay=Array.FindIndex(ship.Plant.Count,0,6,n=>n==0),done=0; // Empty rack for these boxes, and ticks spent on them.
            var stower=new HeronCrew(true,99,bay);var hand=new HeronCrew(false,99); // 99: they never shoot the net.
            var seen=new ShipPacket();                   // What both screens know.
            for(int raw=ship.Plant.Raw;raw>0 && !stower.Done;done++)
            {
                Check(done<20000,"stuck with the boxes");seen.Follow(ship,1);int tick=t.Inputs[1].Seq+1;
                t.Inputs[0]=stower.Step(tick,t.W.Crew[0],seen,0,out var a,out bool altA);if(a!=Chore.None)t.Do(1,a,altA);
                t.Inputs[1]=hand.Step(tick,t.W.Crew[1],seen,1,out var b,out bool altB);if(b!=Chore.None)t.Do(2,b,altB);
                t.Run(1);
            }
            ship.Stow(commit);return rig.Poles[1].Landed-before;
        }
        // A whole trip: three on the poles and one on the bait fill the hold, and every fish reaches a box once.
        static void PoleTrip()=>OnNoio(()=>
        {
            var t=new HeronTrip(4);t.Run(1);var rig=t.Ship.Plant.Poles;var ship=t.Ship;
            Net(t);Net(t);
            var fishers=new[]{new Fisher(t,2,0),new Fisher(t,3,1),new Fisher(t,4,2)};
            foreach(var f in fishers)f.Stand();
            t.Stand(1,PoleRig.Well.X,PoleRig.Well.Y);t.Must(1,Chore.Spray,true);
            int tick=1,most=0,ticks=0;                  // most: longest packet, bytes. ticks: spent beside feeding schools.
            foreach(int school in Enumerable.Range(1,t.W.Grounds.Groups.Length-1).Where(g=>t.W.Grounds.Groups[g].Species==PoleRig.Skipjack))
            {
                if(ship.Full || rig.Bait==0)break;
                int start=tick;
                while(tick-start<8000 && t.W.Grounds.Groups[school].Alarm<.9f && !ship.Full && t.W.Grounds.Groups[school].Stock>0 && rig.Bait>0)
                {
                    Beside(t,school);if(rig.Frenzy<.6f)t.Do(1,Chore.Chum);
                    foreach(var f in fishers)f.Step(tick);
                    tick++;t.Run(1);ticks++;
                    if(tick%50!=0)continue;
                    byte[] data=ShipPacket.Write(ship,1);most=Math.Max(most,data.Length);
                    var seen=Seen(t).Plant.Poles;       // What a guest knows.
                    Check(seen.Bait==rig.Bait && seen.Spray==rig.Spray && seen.School>0==rig.School>0 && MathF.Abs(seen.Frenzy-rig.Frenzy)<.01f &&
                        seen.Poles.Zip(rig.Poles,(a,b)=>a.Seat==b.Seat && a.Phase==b.Phase && a.Landed==b.Landed && a.Lost==b.Lost).All(same=>same),"a guest sees other poles");
                }
            }
            foreach(ulong id in new ulong[]{2,3,4})t.Must(id,Chore.HangPole);
            int landed=rig.Poles.Sum(p=>p.Landed);
            Beside(t,First(t,PoleRig.Skipjack),200);t.Run(100);
            Console.WriteLine($"      Three poles: {landed} fish in {ticks/50} s, {ship.Aboard} boxes, packet up to {most} bytes");
            Check(landed>=24 && ship.Aboard<=HeronShip.MaxBoxes && most<1150,"a fair catch: "+landed);
            // The rest is the trawl's own way: throw what lies about into the hatch.
            Toss(t);
            Check(Raw(ship)==landed && ship.Plant.Raw<=HeronShip.MaxBoxes,"every fish in a box once: "+Raw(ship)+" of "+landed);
        });
        // One player with the deckhand: it nets the bait, throws it, runs the spray and puts the catch away, while the player swings the pole.
        static void SoloPoles()=>OnNoio(()=>
        {
            var b=new HandBoat();b.Hand.Target=MarketFish.Skipjack;var w=b.W;var ship=w.Ship;
            int bait=Array.FindIndex(w.Grounds.Groups,g=>g.Species==PoleRig.Nehu);
            for(int t=0;t<20000 && !(ship.Plant.Poles?.Bait==PoleRig.Tank && b.Hand.Doing=="The bait tank is full");t++)
            {
                if(t%50==0 && ship.Plant.NetPhase is 0 or 2)b.Hull=HandBoat.Still(w.Grounds.Groups[bait].Center-Fishery.Flat(HeronShip.RingCentre));
                b.Run();
            }
            var rig=ship.Plant.Poles;int filled=b.Tick;
            // It also nets the last one, two or three that the tank still has room for.
            for(int room=3;room>0;room--)
            {
                rig.Fill(-room);              // Takes that many out.
                Check(rig.Bait==PoleRig.Tank-room,"room for "+room);
                for(int t=0;t<9000 && rig.Bait<PoleRig.Tank;t++)
                {
                    if(t%50==0 && ship.Plant.NetPhase is 0 or 2)b.Hull=HandBoat.Still(w.Grounds.Groups[bait].Center-Fishery.Flat(HeronShip.RingCentre));
                    b.Run();
                }
                Check(rig.Bait==PoleRig.Tank,$"room for {room} left, the deckhand stops at {rig.Bait}: {b.Hand.Doing}");
            }
            Check(rig.Bait==PoleRig.Tank && ship.Aboard==0,"tank full, got "+rig.Bait+": "+b.Log.Tail);
            int seen=0,shut=0;float pitch=30;      // Ticks since a bite, boxes behind shut gates and where the player looks, degrees below level.
            int Behind()=>Enumerable.Range(0,12).Where(i=>ship.Plant.Shut[i]).Sum(i=>ship.Plant.Count[i]); // Boxes behind shut gates.
            int Swung()=>rig.Poles.Sum(p=>p.Landed); // Fish so far.
            foreach(int school in Enumerable.Range(1,w.Grounds.Groups.Length-1).Where(g=>w.Grounds.Groups[g].Species==PoleRig.Skipjack))
            {
                if(ship.Full || rig.Bait==0)break;
                int before=Swung();                // Fish from the schools before this one.
                if(before>0)                       // On the way there the deckhand stows them all, and is still below when she arrives.
                {
                    b.Hull=HandBoat.Still(Harbor.Berth);b.Until(()=>Behind()>=(before+3)/4 && !Array.Exists(ship.Plant.Shut,x=>!x),20000,"stowed on the way");
                    Check(w.Crew[w.Find(Deckhand.Id)].Pos.Y<-1,"the deckhand is below");
                }
                for(int t=0;t<9000 && w.Grounds.Groups[school].Alarm<.9f && !ship.Full;t++)
                {
                    b.Hull=HandBoat.Still(w.Grounds.Groups[school].Center+V.UnitX*8);
                    if(rig.Held(0)<0 && w.Crew[0].Mode==Mode.Deck && t%50==0){w.Crew[0].Board(new V(PoleRig.Rail[1].X,0,PoleRig.Rail[1].Y-HeronHull.Mid));w.ShipRequest(1,1000000+b.Tick,Chore.TakePole,false,b.Hull);}
                    seen=rig.Poles[1].Phase==PolePhase.Bite?seen+1:0;pitch=seen>18?MathF.Max(-20,pitch-5):MathF.Min(30,pitch+4);
                    b.Keys[0]=new Command{Yaw=90,Pitch=pitch};
                    b.Run();
                }
                Check(Swung()>before,"no help at the next school: "+b.Log.Tail);
            }
            int landed=Swung(),fished=b.Tick;
            b.Hull=HandBoat.Still(Harbor.Berth);
            for(int t=0;t<20000 && shut<(landed+3)/4;t++){b.Run();shut=Behind();}
            b.Run(60);ship.Stow(null);
            Console.WriteLine($"      Tank full after {filled/3000f:F1} min, {landed} fish by {fished/3000f:F1} min, {ship.Booked} boxes booked by {b.Tick/3000f:F1} min");
            Check(b.Log.Saw("Throwing bait") && landed>=12 && ship.Booked>=landed/4,"catch booked, "+landed+" fish and "+ship.Booked+" boxes: "+b.Log.Tail);
        });
        // Places where the deckhand stood for ever: with a crate on deck and no power, at either end of a ladder with a crate at its foot, and below a fish.
        static void SoloUnstuck()=>OnNoio(()=>
        {
            var b=new HandBoat();var w=b.W;b.Run();int slot=w.Find(Deckhand.Id),bait=First(PoleRig.Skipjack); // bait: a skipjack school to throw it to.
            var ship=w.Ship;var p=ship.Plant;var rig=p.Poles;
            int First(StockKind kind)=>Array.FindIndex(w.Grounds.Groups,g=>g.Species==kind);
            bool Low()=>w.Crew[slot].Pos.Y<-1;
            bool Holds(bool low)=>w.Crew[slot].Hands==HandPose.Crate && Low()==low; // A crate in its arms, below or on deck.
            // Drops n fish on deck. x, z: model metres.
            void Fish(int n,float x,float z){for(;n>0;n--)ship.Trawl.Swing(bait,b.Tick%28+n,new System.Numerics.Vector2(x,z),default,0,0);}
            float hatch=(HeronTrawl.HatchAft+HeronTrawl.HatchFore)/2;
            // The power goes while it carries a crate on deck. The crate goes back on the bench and the breaker comes first.
            Fish(4,0,hatch);b.Until(()=>Holds(false),4000,"a crate on deck");
            p.Power=false;b.Until(()=>p.Power,3000,"the breaker, crate in hand");
            // A crate lies at the foot of the forward ladder when somebody takes a pole. E would pick it up. The other ladder has no room for one.
            // early: the pole goes back as soon as the deckhand is up. The crate then blocks the way down, so it takes the other ladder.
            // aside: it asks for the way down from as far off the ladder as it ever does.
            foreach(var (early,aside) in new[]{(false,false),(true,false),(true,true)})
            {
                if(early)Fish(4,0,hatch);
                b.Until(()=>Holds(true),6000,"a crate below");
                w.Crew[slot].Board(new V(-1.22f,HeronHull.Low,13.2f-HeronHull.Mid));b.Run();ship.Drop(slot);b.Run(2);
                int crate=Array.FindIndex(p.Loose,c=>c.On);Check(crate>=0 && Low(),"a crate at the ladder");
                p.Loose[crate]=new FreeBox{X=-.735f,Z=13.2f,Y=.147f,On=true};
                b.Hull=HandBoat.Still(w.Grounds.Groups[bait].Center+V.UnitX*8);rig.Fill(PoleRig.Tank);
                w.Crew[0].Board(new V(PoleRig.Rail[1].X,0,PoleRig.Rail[1].Y-HeronHull.Mid));b.Run();
                Check(w.ShipRequest(1,1000000+b.Tick,Chore.TakePole,false,b.Hull),"takes a pole");
                int thrown=rig.Throws;b.Until(()=>early?!Low():rig.Throws>thrown,3000,"bait with a crate at the ladder");
                if(aside)w.Crew[slot].Board(new V(-.98f,1.08f,13.5f-HeronHull.Mid));
                w.ShipRequest(1,1000000+b.Tick,Chore.HangPole,false,b.Hull);b.Hull=HandBoat.Still(Harbor.Berth);
                b.Until(()=>!p.Loose.Any(c=>c.On) && ship.Aboard==p.Count.Sum() && !p.Shut.Contains(false),9000,$"the crate is stowed after all, early {early}, aside {aside}");
            }
            // A fish lies on deck right above it.
            Fish(1,.3f,9);while(ship.Trawl.Loose.Count==0 || ship.Trawl.Loose[0].Fall>0)b.Run();
            var over=ship.Trawl.Loose[0].At;w.Crew[slot].Board(new V(over.X,HeronHull.Low,over.Y-HeronHull.Mid));b.Run();
            Check(Low() && ship.Trawl.Loose.Count==1,"below, with a fish overhead");
            b.Until(()=>ship.Trawl.Loose.Count==0,3000,"the fish overhead");
        });
        // Somebody fishes with a pole while the hold fills up. The deckhand throws bait until the last box is full, then puts the catch away.
        static void SoloPolesFull()=>OnNoio(()=>
        {
            var b=new HandBoat();var w=b.W;b.Run();var ship=w.Ship;var p=ship.Plant;var rig=p.Poles;
            int school=Array.FindIndex(w.Grounds.Groups,g=>g.Species==PoleRig.Skipjack),dropped=0; // dropped: fish put on deck so far.
            // Drops fish into the hatch until there have been n.
            void Fish(int n){for(;dropped<n;dropped++)ship.Trawl.Swing(school,dropped%32,new System.Numerics.Vector2(0,(HeronTrawl.HatchAft+HeronTrawl.HatchFore)/2),default,0,0);}
            void Stay(Func<bool> done,int limit,string what){for(int t=0;t<limit && !done();t++){b.Hull=HandBoat.Still(w.Grounds.Groups[school].Center+V.UnitX*8);b.Run();}Check(done(),what+": "+b.Log.Tail);} // Beside the school.
            b.Hull=HandBoat.Still(w.Grounds.Groups[school].Center+V.UnitX*8);rig.Fill(PoleRig.Tank);
            w.Crew[0].Board(new V(PoleRig.Rail[1].X,0,PoleRig.Rail[1].Y-HeronHull.Mid));b.Run();
            Check(w.ShipRequest(1,1000000,Chore.TakePole,false,b.Hull),"takes a pole");
            for(int k=0;k<12;k++)p.Count[k]=7; // Made up, so that there is room for twelve more boxes.
            Fish(12*HeronShip.PerBox-1);
            Stay(()=>ship.Full && ship.Trawl.Loose.Count==0,500,"twelve boxes begun");
            int thrown=rig.Throws;Stay(()=>rig.Throws>thrown,3000,"bait for the last place");
            Fish(dropped+1);Stay(()=>ship.PoleRoom(school)==0,500,"the last place is taken");
            thrown=rig.Throws;Stay(()=>b.Hand.Doing=="The hold is full",40000,"the catch is put away");
            Check(rig.Throws==thrown && rig.Bait>0 && rig.School==school && rig.Held(0)>=0,$"{rig.Throws-thrown} scoops thrown with a full hold");
            Check(p.Count.Sum()==HeronShip.MaxBoxes && !p.Shut.Contains(false),"twelve boxes behind shut gates, got "+p.Count.Sum());
        });
        // A damaged packet is refused.
        static void PoleWire()
        {
            byte[] Bytes(PoleRig rig){var s=new MemoryStream();rig.Write(new BinaryWriter(s));return s.ToArray();}
            var good=Bytes(new PoleRig());
            Check(Bytes(PoleRig.Read(new BinaryReader(new MemoryStream(good)))).SequenceEqual(good),"packet");
            foreach(var (at,value) in new[]{(0,(byte)(PoleRig.Tank+1)),(2,(byte)4),(6,(byte)7),(6,(byte)(5<<4))})
            {
                var bad=(byte[])good.Clone();bad[at]=value;
                try{PoleRig.Read(new BinaryReader(new MemoryStream(bad)));Check(false,"reads damage at "+at);}catch(InvalidDataException){}
            }
        }
    }
}
