using System;
using System.Collections.Generic;
using System.Linq;
using Minnow.Heron;
using Minnow.Longline;
using Minnow.Pots;
using V=System.Numerics.Vector3;
using Chore=Minnow.Heron.Job;

namespace Minnow
{
    // What two scripted players bring in within a time at the ground. Each method returns the dollars in the hold.
    // ticks: time at the ground, 50 to a second. kind: school to fish for. fish: the same as the market names it. ground: the place, world metres.
    // seed: chooses where the schools are. note: what was caught, for the table.
    // The boat is put beside the fish each time, so finding them and lining up are not measured.
    public static partial class Scenarios
    {
        static int hands=2; // Players aboard. The first two work, the rest stand where they came aboard.
        static int Money(MarketFish fish,int count)=>Prices.Of(fish,Prices.Now)*count/100;
        // Two rods on the starboard side. The boat is put beside the school before each cast.
        static int RodDay(int ticks,StockKind kind,int seed,out string note)
        {
            var w=new Watch();for(ulong id=1;id<=(ulong)hands;id++)w.Join(id);w.StartTrip(seed);w.EnableGrounds(seed);
            var bots=new[]{new TestCrew(3){Job=TestJob.Work},new TestCrew(4){Job=TestJob.Work}};var keys=new Command[6];
            Frame At(V p)=>new Frame(p+V.UnitY*.8f,System.Numerics.Quaternion.Identity,V.Zero,V.Zero,p);
            var hull=At(Harbor.Berth);int moves=0; // At: a still boat at a place. moves: times she went to another school.
            for(int t=0;t<ticks;t++)
            {
                if(t%50==0)
                {
                    bool busy=false;for(int n=3;n<5;n++)busy|=w.Fishing.At(n).Fishing;
                    V? spot=TestCrew.Beside(w.Grounds,kind); // The best school that feeds, or null.
                    if(!busy && spot is V to && Inlet.Range(hull.Origin,to)>2){hull=At(to);moves++;}
                }
                for(int i=0;i<2;i++)
                {
                    keys[i]=bots[i].Step(t+1,w.Crew[i],w.Fishing,hull,w.Cargo,w.IceOpen);
                    if(bots[i].OpenIce)w.Act(i,ActionKey.OpenIce,hull);
                    if(bots[i].Act is FishAction act)w.FishRequest((ulong)i+1,act,bots[i].ActRail,bots[i].ActRevision,hull);
                }
                w.Tick(keys,hull,hull,sea);
            }
            note=$"{w.Fishing.Hold.Total} fish, {w.Grounds.Captured} caught, {moves} moves";
            return Harbor.Secured(w.Fishing.Hold)+Harbor.Price(w.Fishing.Hold.CurrentCents,false);
        }
        static int NetDay(int ticks,StockKind kind,int seed,out string note)
        {
            int left=ticks,sets=0,fish=0;note=""; // left: ticks still to fish. fish: iced so far, at most the 24 that six boxes hold.
            for(;left>0 && fish<24;sets++)
            {
                // A fresh boat each set. The school of the last one is left alone.
                var day=new Watch();day.Join(1);day.FitNet(true,true);day.EnableGrounds(seed);
                var ids=day.Grounds.Groups.Where(g=>g.Species==kind).Select(g=>g.Id).ToArray();
                var b=new NetBoat(seed,ids[sets%ids.Length],kind){Script=new NetCrew()};int t=0;
                while(!b.Script.Done && t<left){b.Step();t++;}
                left-=t+500; // Ten seconds to line up with the next school.
                int got=b.Kit.Big+b.Kit.Herring;fish+=got;note+=$"{got} in {t/3000f:F1} min, ";
            }
            return Money(kind==SalmonRun.Kind?MarketFish.Salmon:MarketFish.Herring,Math.Min(24,fish));
        }
        // One set after another on a fresh school. The net lies for four minutes, then one person hauls it and ices the fish.
        static int GillDay(int ticks,StockKind kind,int seed,out string note)
        {
            int left=ticks,fish=0;note="";  // left: ticks still to fish. fish: iced so far, at most the 24 that six boxes hold.
            for(int set=0;left>GillSoak && fish<24;set++)
            {
                var b=new GillBoat(hands,kind,33,seed+set);
                b.Set();b.Script=()=>b.Go(0,0);b.Run(GillSoak); // She waits beside it with the engine idling.
                b.Hull=new Frame(b.Rig.Node(GillRig.Panels)+new V(3,.8f,3),b.Hull.Rotation,V.Zero,V.Zero,b.Hull.Origin); // Back at the last marker.
                b.HaulAlone(0);
                left-=b.Tick+1500;          // Half a minute to go round to the marker and on to the next school.
                int got=b.Rig.Iced(0)+b.Rig.Iced(1)+b.Rig.Tally(Berth.Well); // The last few in the pen are iced on the way.
                if(left>=0)fish+=got;note+=$"{got} in {b.Tick/3000f:F1} min, ";
            }
            return Money((MarketFish)(byte)kind,Math.Min(24,fish)); // Both enums number these fish alike.
        }
        const int GillSoak=12000;           // Ticks that a net lies in a scripted day.
        static int LineDay(int ticks,V ground,int seed,out string note)
        {
            var b=new DeckKitScenarios.Boat(ground-Soundings.Unit(40)*24,40,seed);b.Helm(1);
            var helm=new LineCrew();var hands=new LineCrew();var view=new KitPacket();int sets=1;
            for(int i=0;i<ticks;i++)
            {
                var s=b.Kit.Gear;
                if(s.Epoch>sets){sets++;note="";helm=new LineCrew();hands=new LineCrew();}
                if(s.Tick%5==0)view.Read(KitPacket.Write(b.Kit,1));
                if(view.Line!=null)
                {
                    var self=b.W.Crew[1];
                    b.Keys[1]=hands.Deckhand(self.Ack+1,self,view.Line,2,b.W.Cargo,b.W.IceOpen,view.Full,out var act,out int hook,out bool ice);
                    if(ice)b.W.Act(1,ActionKey.OpenIce,b.H.Pose);
                    if(act!=Act.None)b.Kit.Request(2,view.Line.Epoch,view.Line.Revision,view.Line.Crew[2].Lease,view.Line.Crew[2].Seq+1,act,hook);
                }
                (b.W.Throttle,b.W.Rudder)=helm.Helm(b.H.Pose,s,40);
                b.Step();
            }
            note=$"{b.Kit.Cod} cod, {b.Kit.Halibut} halibut in {b.Kit.Gear.Epoch-1} sets and part of one";
            return Money(MarketFish.Cod,b.Kit.Cod)+Money(MarketFish.Halibut,b.Kit.Halibut);
        }
        // kind: the only school to net, or 0 for a whole trip that takes every kind and sails from school to school. Then ticks is the whole day, and
        // far chooses schools from 900 m out instead of those within 700 m. The sale goes by every fish's size, each box rounded as at the pier.
        static int RingDay(int ticks,StockKind kind,int seed,bool far,out string note)
        {
            const float pace=4.6f*Motor.Dt; // Metres sailed in one tick at 4.6 m a second.
            bool trip=kind==0;V at=Harbor.Berth;int target=-1,stops=0;var used=new HashSet<int>();var hold=new CommercialHold(1,CommercialHold.Racks); // at: where she lies. target: school of this haul. used: schools already netted.
            bool Commit(CargoItem[] box)=>hold.Transfer(1,hold.Revision,box.Max(f=>f.Ice),0,box);
            var t=new HeronTrip(hands,seed);var ship=t.Ship;var live=new ShipPacket();var guest=new ShipPacket();
            HeronCrew stower=null,hand=null;int hauls=0,before=0; // before: boxes in the racks when this haul began.
            int Best()
            {
                if(!trip)return t.W.Grounds.Groups.Where(g=>g.Species==kind).OrderByDescending(g=>g.Feeding).First().Id;
                if(target<0)
                {
                    var next=t.W.Grounds.Groups.Skip(1).Where(g=>!g.Bottom && !used.Contains(g.Id) && g.Species is StockKind.Mackerel or StockKind.Herring or StockKind.Pollock && g.Stock>=12 &&
                        (far?Inlet.Range(g.Center,Harbor.Berth)>=900:Inlet.Range(g.Center,Harbor.Berth)<700)).OrderBy(g=>Inlet.Range(g.Center,at)).FirstOrDefault();
                    if(next==null)return -1;
                    target=next.Id;used.Add(target);ticks-=(int)(Inlet.Range(next.Center,at)/pace);at=next.Center;stops++;
                }
                return target;
            }
            for(int tick=1;tick<=ticks && !(ship.Full && stower!=null && stower.Done && ship.Plant.Raw==0);tick++) // Full counts fish still on the benches, so finish those too.
            {
                if(hand==null || stower.Done && hand.AtNet==false && ship.Plant.NetPhase==0 && ship.Plant.Raw==0){int bay=Array.FindIndex(ship.Plant.Count,n=>n==0);if(bay<0)break;hauls++;target=-1;before=ship.Plant.Count.Sum();stower=new HeronCrew(true,4,bay);hand=new HeronCrew(false,8);ship.Stow(Commit);}
                live.Follow(ship,1);byte[] data=ShipPacket.Write(ship,1);
                if(tick%4==1)guest.Read(data);else guest.Plant?.Step();
                bool work=ship.Plant.Raw+ship.Plant.Sorted+ship.Plant.Cut+ship.Plant.Waiting>0 || Array.Exists(ship.Plant.Crew,h=>h.Box) || ship.Plant.Drop>0;
                Chore a=Chore.None;bool altA=false;
                if(work || ship.Plant.Count.Sum()>before)t.Inputs[0]=stower.Step(tick,t.W.Crew[0],live,0,out a,out altA);else t.Inputs[0]=default;
                t.Inputs[1]=hand.Step(tick,t.W.Crew[1],guest,1,out var b,out bool altB);
                if(a!=Chore.None)t.Do(1,a,altA);
                if(b!=Chore.None)t.Do(2,b,altB);
                if(tick%50==0 && hand.AtNet){int to=Best();if(to<0 || trip && ticks-tick<Inlet.Range(at,Harbor.Berth)/pace)break;t.Park(to);}
                t.Run(1);
            }
            ship.Stow(Commit);note=$"{hauls} hauls by {t.W.Fishing.Hold.Clock/3000f:F1} min, aboard {ship.Aboard}, booked {ship.Booked}, caught {t.W.Grounds.Captured}, raw {ship.Plant.Raw}";
            if(trip)note+=$", {stops} schools, "+string.Join(" ",hold.Items.GroupBy(f=>f.Kind).Select(g=>g.Count()+" "+g.Key));
            return hold.Batches(hold.Clock).Sum(b=>Harbor.Price(b.Cents,false));
        }
        // Four pots out, 14 m apart. Each one that comes up goes over the side again in the same place as soon as its basket is in a well.
        static int CrabDay(int ticks,V ground,int seed,out string note)
        {
            var t=new CrabTrip(hands,seed);var ship=t.Ship;var log=new List<string>(); // log: minutes at which each basket was latched.
            var hold=new CommercialHold(1,20);
            int well=0,was=-1;const int pots=4;CrabCrew New(bool winch)=>new CrabCrew(winch,well,pots); // well: place for the next basket. was: pots down when the boat was last moved. 
            var winch=New(true);var guide=New(false);
            for(int k=1;k<=ticks && well<NorthboundShip.Baskets;k++)
            {
                int down=ship.Pots.Count(p=>p.State==CrabPotState.Down);
                if(ship.Rail<0 && ship.Table==0)
                {
                    if(well==0 && down<pots && down!=was){t.Hull=Ship(ground+V.UnitZ*14*(down-1.5f));was=down;}
                    else if(down==pots)
                    {
                        // Over the pot that went down first.
                        var next=ship.Pots.Where(p=>p.State==CrabPotState.Down).OrderBy(p=>p.Since).First();
                        if(Inlet.Range(next.Point,t.Hull.World(NorthboundHull.Launcher))>2)t.Hull=Ship(next.Point-Fishery.Flat(t.Hull.Direction(NorthboundHull.Launcher)));
                    }
                }
                t.Inputs[0]=winch.Step(k,t.W.Crew[0],ship,0,ship.Hooks(t.Hull),false,out var job);if(job!=CrabJob.None)t.Do(1,job);
                t.Inputs[1]=guide.Step(k,t.W.Crew[1],ship,1,ship.Hooks(t.Hull),false,out job);if(job!=CrabJob.None)t.Do(2,job);
                t.Run();ship.Stow(crab=>hold.Transfer(1,hold.Revision,t.W.Fishing.Hold.Clock,0,crab));
                if(CrabCrew.Stowed(ship,well))
                {
                    log.Add($"{k/3000f:F1}");well++;winch=New(true);guide=New(false);
                }
            }
            note="baskets latched at "+string.Join(" ",log)+$" min, {hold.Aboard} crab";
            return hold.Batches(t.W.Fishing.Hold.Clock).Sum(x=>x.Cents)/100;
        }
        static int SquidDay(int ticks,int seed,out string note)
        {
            var b=new SquidBoat(2,seed);b.Stand(0,SquidRig.BoxFeet);var lamps=LampHand(1);var jig=Jigger(1,3,19);b.Script=x=>{lamps(x);jig(x);};b.Run(ticks);b.Rig.Stow(null,true);
            note=$"{b.Rig.Iced} tens iced";return Money(MarketFish.Squid,b.Rig.Iced);
        }
        static int TunaDay(int ticks,int seed,out string note)
        {
            var b=new TunaBoat(2,seed);b.Script=TunaCrew();var hold=new CommercialHold(1,6);
            while(b.Tick<ticks){b.Run(50);b.Rig.Stow(box=>hold.Transfer(1,hold.Revision,b.W.Fishing.Hold.Clock,0,box),false);}
            b.Rig.Stow(box=>hold.Transfer(1,hold.Revision,b.W.Fishing.Hold.Clock,0,box),true);
            note=$"{b.Rig.Boxes} tuna";return hold.Batches(b.W.Fishing.Hold.Clock).Sum(x=>x.Cents)/100;
        }
        static int ShrimpDay(int ticks,int seed,out string note)
        {
            var t=Shrimping(seed);int patches=2;LandShrimp(t,patches,null);int used=t.W.Fishing.Hold.Clock;
            note=$"one landing of {t.Ship.Booked} boxes took {used/3000f:F1} min, walking not counted";
            return used<=ticks?Money(MarketFish.Shrimp,t.Ship.Booked*4):0;
        }
        static int ScallopDay(int ticks,int seed,out string note)
        {
            var t=Dredging(seed);int sold=LandScallops(t,2,null),used=t.W.Fishing.Hold.Clock; // Two beds are one load. sold: scallops.
            note=$"one landing of {t.Ship.Booked} boxes took {used/3000f:F1} min, walking not counted";
            return used<=ticks?Money(MarketFish.Scallop,sold):0;
        }
        // Two hauls of bait on the way out, then one player on a pole and one on the bait, from school to school. Boxes are stowed before moving on.
        // The sale counts the fish in each box, because the last box of a school is often part full, and only boxes stowed in time.
        static int PoleDay(int ticks,int seed,out string note)
        {
            const int detour=3000,between=2500; // Ticks to steer to the bait and off again, and from one school to the next, 230 m.
            var t=new HeronTrip(hands,seed);t.Run(1);Net(t);Net(t);t.Run(detour);
            var rig=t.Ship.Plant.Poles;int landed=0,schools=0,sold=0,sale=0;note=""; // sold: fish booked in time. sale: what they bring, dollars, by grade and with each box rounded, as at the pier.
            bool Book(CargoItem[] box){if(t.W.Fishing.Hold.Clock<=ticks){sold+=box.Length;sale+=Harbor.Price(box.Sum(c=>c.Cents(t.W.Fishing.Hold.Clock,Prices.Now)),false);}return true;}
            foreach(int school in Enumerable.Range(1,t.W.Grounds.Groups.Length-1).Where(g=>t.W.Grounds.Groups[g].Species==PoleRig.Skipjack))
            {
                int left=ticks-t.W.Fishing.Hold.Clock,before=t.Ship.Booked; // Ticks left at the ground, and boxes stowed so far.
                if(left<6000 || rig.Bait==0 || t.Ship.Full)break;
                landed+=Poled(t,school,left/2,Book);schools++;note+=$"{t.Ship.Booked-before} boxes by {t.W.Fishing.Hold.Clock/3000f:F1} min, ";
                if(t.W.Fishing.Hold.Clock>ticks)note+="LATE, ";
                t.Run(between);
            }
            note+=$"{sold} of {landed} fish from {schools} schools, {rig.Bait} scoops left";
            return sale;
        }
        // Every job of the desk at every ground it can name: the way there and home is sailed, and the rest of the day two scripted players fish.
        // "ok" means all three seeds made the most a contract asks for a day, "mean" only their average, "SHORT" neither.
        // only: the one region to measure, or null for all.
        static void DayMain(string only)
        {
            foreach(var place in Region.All.Where(r=>only==null || r.Id.ToString()==only))foreach(var fish in place.Fish)foreach(var plan in CatchPlan.All.Where(p=>p.Fish==fish))
            {
                Region.Use(place.Id);var boat=BoatOf(plan);Deck.Use(boat);
                var spots=new HashSet<string>();
                for(int d=2;d<=4;d++)foreach(TripWeather w in place.Weather)foreach(var th in place.Threats.Where(x=>x.Fish==fish).Select(x=>x.Kind).Append(ThreatKind.None))
                {
                    if(!(JobChart.Pick(new Contract(place.Id,fish,d,100,w,th)) is JobSpot s) || !spots.Add(s.Name))continue;
                    Deck.Use(boat);
                    var b=new PathBoat(Harbor.Berth){Burst=true};b.Keys.Panel=0;
                    int sail=SailTo(b,s.Point,out var there)+SailTo(b,Harbor.Berth,out var home);
                    int left=Harbor.DayTicks-sail-3000;       // A minute to cast off, tie up and look around.
                    int need=plan.Day*place.Share/100*7/8;    // The most a contract asks for one day, dollars.
                    string note="";int got=0;var all=new List<int>();
                    for(int seed=1;seed<=3;seed++)
                    {
                        Deck.Use(boat);var kind=fish==MarketFish.Salmon?SalmonRun.Kind:Enum.TryParse<StockKind>(fish.ToString(),out var k)?k:default;
                        try
                        {
                            got=plan.Gear switch
                            {
                                "Rods"=>RodDay(left,kind,seed*83,out note),"Net"=>NetDay(left,kind,seed*83,out note),
                                "Gillnet"=>GillDay(left,kind,seed*83,out note),"Longline kit"=>LineDay(left,s.Point,seed*83,out note),"Northbound crab pots"=>CrabDay(left,s.Point,seed*83,out note),
                                "Jig lines at night"=>SquidDay(left,seed*83,out note),"Tuna rods and harpoon"=>TunaDay(left,seed*83,out note),
                                "Blue Heron shrimp net"=>ShrimpDay(left,seed*83,out note),"Blue Heron dredge"=>ScallopDay(left,seed*83,out note),"Blue Heron poles"=>PoleDay(left,seed*83,out note),_=>RingDay(left,kind,seed*83,false,out note)
                            };
                        }
                        catch(Exception e){note="FAILED "+e.Message;got=0;}
                        all.Add(got);
                    }
                    string rods="";
                    if(plan.Gear=="Longline kit"){Deck.Use(boat);rods=$" | rods only ${RodDay(left,Enum.Parse<StockKind>(place.Rod.ToString()),83,out _)}";}
                    Console.WriteLine($"{(all.Min()>=need?"ok   ":all.Average()>=need?"mean ":"SHORT")} {place.Name} | {fish} | {plan.Gear} | {s.Name} | sail {sail/3000f:F1} min{(there.Arrived && home.Arrived?"":" LOST")} | fish {left/3000f:F1} min | ${string.Join("/$",all)} of ${need}{rods} | {note}");
                }
            }
        }
    }
}
