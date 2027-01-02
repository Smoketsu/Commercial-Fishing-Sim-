using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The pelicans of the harbor and their raid on the catch. See Docs/Pelicans.md.
    public static partial class Scenarios
    {
        // Every trip of every region has pelicans near the berth: more when they are after the catch, and in the same places on every computer.
        static void PelicansWait()
        {
            int raids=0;const int trips=300; // Trips with a raid, and all of them.
            for(int seed=1;seed<=trips;seed++)if(PelicanRaid.Due(seed*7919))raids++;
            Check(raids*PelicanRaid.Odds>trips*.7f && raids*PelicanRaid.Odds<trips*1.3f && !PelicanRaid.Due(0),$"{raids} raids in {trips} trips");
            var tops=Quayside.Props.Where(b=>b.Name=="Edge post").Select(b=>new V(b.Centre.X,b.Centre.Y+b.Size.Y/2,b.Centre.Z)).ToArray(); // Middle of each post's top, from the berth.
            foreach(var place in birdPlaces)for(int seed=0;seed<30;seed++)
            {
                var life=new BirdLife(place,seed);V away=new V(9000,0,9000); // No boat near.
                System.Collections.Generic.List<Sighting> Pod()=>BirdsNear(life,Harbor.Berth,400,5,away).Where(b=>b.Kind==BirdKind.BrownPelican).ToList();
                var pod=Pod();
                Check(pod.Count==(PelicanRaid.Due(seed)?PelicanRaid.Most:2),$"{place}, seed {seed}: {pod.Count} pelicans");
                Check(BirdsNear(life,Harbor.Berth,400,5,away).GroupBy(b=>b.Id).All(g=>g.Count()==1),"two birds share a number");
                for(int i=0;i<pod.Count;i++)
                {
                    Check(life.Roost(i,5,away)==pod[i].Point,"a raider starts from another place than its perch");
                    if(pod[i].Perched)Check(tops.Any(t=>V.Distance(Harbor.Berth+t+V.UnitY*(.13f*1.26f),pod[i].Point)<.03f),"a pelican sits beside its post");
                    for(int j=0;j<i;j++)Check(V.Distance(pod[i].Point,pod[j].Point)>1,"two pelicans in one place");
                }
                life.Flown=1;Check(Pod().Count==pod.Count-1,"a raider is also still on its perch");
            }
        }
        // They land where people can walk to, under the open sky, on every boat with every kit.
        static void PelicanLandings()=>OnBoats(()=>
        {
            var deck=Walk(Deck.Landing,false).Keys.Select(c=>new V(c.x*cell,0,c.z*cell)).ToList(); // Everywhere a person can go.
            foreach(var p in PelicanRaid.Landings)
            {
                Check(!Deck.Blocked(p,1.78f,0) && MathF.Abs(Deck.Floor(p))<.001f,$"{Deck.Boat}: something stands at {p}");
                Check(!Deck.Blocked(p,4,0),$"{Deck.Boat}: something hangs over {p}");
                Check(deck.Any(d=>V.Distance(d,p)<.8f),$"{Deck.Boat}: nobody gets to {p}");
                if(Deck.Boat==Boat.TinMinnow)foreach(RailKit kit in Enum.GetValues(typeof(RailKit)))Check(!Rigging.Blocked(kit,p,1.78f),$"{kit} stands at {p}");
                Check(PelicanRaid.Landings.All(q=>q==p || V.Distance(p,q)>1),"two landing places in one");
                if(Deck.Boat!=Boat.TinMinnow)continue;
                V feet=p+V.Normalize(new V(0,0,-2.2f)-p)*.5f; // Where PelicanSmoke stands for a slap, deck metres.
                Check(Deck.Supported(feet) && !Deck.Blocked(feet,1.8f,0) && !Rigging.Blocked(RailKit.None,feet,1.8f),$"no room beside {p}");
            }
        });
        // A raid with nobody slapping, one where each bird is slapped as it lands, and what a slap needs.
        static void PelicanRaids()=>OnBoats(()=>
        {
            foreach(int players in new[]{1,2,6})
            {
                Watch Crewed()
                {
                    var w=new Watch();
                    for(int i=1;i<=players;i++)w.Join((ulong)i);
                    w.Reset();w.Fishing.TripSeed=players;return w;
                }
                var idle=Crewed();int fish=40,ticks=0; // fish: aboard. ticks: how long it lasted.
                Check(!idle.StartRaid(PelicanRaid.Least-1) && idle.StartRaid(fish) && !idle.StartRaid(fish),"start");
                int birds=Enumerable.Range(0,PelicanRaid.Most).Count(i=>idle.Raid[i].Act==PelicanAct.Come);
                Check(birds==Math.Clamp(players+2,3,6),"birds for this crew");
                while(!idle.StepRaid(()=>{fish--;return MarketFish.Cod;}))
                {
                    ticks++;Check(ticks<PelicanRaid.Spare,"it never ends");
                    var down=Enumerable.Range(0,PelicanRaid.Most).Select(i=>idle.Raid[i]).Where(b=>b.Act is PelicanAct.Dive or PelicanAct.Grab).ToList();
                    Check(down.Select(b=>b.Spot).Distinct().Count()==down.Count,"two on one spot");
                }
                Check(40-fish==idle.Raid.Stolen && idle.Raid.Stolen==8,$"{idle.Raid.Stolen} fish gone with nobody to stop them");
                Check(idle.Raid.Stage==RaidStage.Over && !idle.StepRaid(()=>MarketFish.Cod),"over once");

                var w=Crewed();w.StartRaid(40);
                while(!w.StepRaid(()=>MarketFish.Cod))for(int i=0;i<PelicanRaid.Most;i++)
                {
                    if(w.Raid[i].Act!=PelicanAct.Grab)continue;
                    w.Crew[0].Pos=w.Raid[i].Spot+V.UnitZ*3;w.Swat(0);Check(w.Raid[i].Act==PelicanAct.Grab,"slapped from 3 m away");
                    w.Crew[0].Pos=w.Raid[i].Spot+V.UnitZ;
                    w.Box.Owner=w.Crew[0].Id;w.Swat(0);Check(w.Raid[i].Act==PelicanAct.Grab,"slapped with a tote in the arms");w.Box.Owner=0;
                    int nerve=w.Raid[i].Nerve;w.Swat(0);
                    Check(w.Raid[i].Act==PelicanAct.Rise && w.Raid[i].Nerve==nerve-1 && w.Raid[i].By==1,"a slap sends it up");
                }
                Check(w.Raid.Stolen==0 && Enumerable.Range(0,PelicanRaid.Most).All(i=>w.Raid[i].Nerve==0),$"{w.Raid.Stolen} stolen, or a bird left without its three slaps");
                Check(Enumerable.Range(0,PelicanRaid.Most).All(i=>w.Raid[i].Act==PelicanAct.Away && idle.Raid[i].Act==PelicanAct.Away),"a bird is still in the air at the sale");
                Check(w.Raid.Age<PelicanRaid.Long,"beaten early, so the sale goes on early");
                w.Reset();Check(w.Raid.Stage==RaidStage.None,"new trip");
            }
        });
        // The birds move smoothly from their perch to the deck and back, and turn no somersaults.
        static void PelicanFlight()=>OnBoats(()=>
        {
            var w=new Watch();w.Join(1);w.Reset();w.StartRaid(40);
            var hull=new Frame(Harbor.Berth+V.UnitY*.8f,System.Numerics.Quaternion.Identity,V.Zero,V.Zero,default);V roost=Harbor.Berth+new V(-11.76f,1.5f,5);
            var was=w.Raid.Show(0,0,hull,roost,7);float fastest=0;   // was: a tick ago. fastest: metres a tick.
            Check(V.Distance(was.Point,roost)<.2f && was.Kind==BirdKind.BrownPelican && was.Id==7,"it starts from its perch");
            bool landed=false;
            while(!w.StepRaid(()=>MarketFish.Cod))                   // Slaps nobody, so the first bird does everything it can do.
            {
                if(w.Raid.A.Act==PelicanAct.Away)break;
                var now=w.Raid.Show(0,0,hull,roost,7);
                fastest=MathF.Max(fastest,V.Distance(now.Point,was.Point));
                Check(MathF.Abs(now.Heading.Length()-1)<.001f && MathF.Abs(now.Heading.Y)<.6f,"heading "+now.Heading);
                if(now.Perched){landed=true;Check(MathF.Abs(hull.Local(now.Point).Y-.13f*1.26f)<.01f,"it stands on deck");}
                was=now;
            }
            Check(landed && fastest*50<32,$"{Deck.Boat}: {fastest*50} m/s");
        });
        // Rod fish in boxes, a net box on its pad and two net fish still in the tub, for the ring net and the gillnet. The pelicans take five, and the rest is sold. A real raid takes one of nine fish at most, so this tries the books and not a raid.
        static void PelicanMixed()
        {
            using var old=new OldPrices();
            foreach(bool gill in new[]{false,true})
            {
                var p=Tester();var kind=gill?MarketFish.Cod:MarketFish.Herring; // kind: what the net has caught.
                int seat=gill?0:1;         // Crew slot of whoever packs. The ring net's boat has her skipper at the wheel.
                Check(p.TestGear(gill?Installation.Gillnet:Installation.Net,true) && p.Depart(1,p.Book.Revision),"depart");
                var ring=gill?null:new NetBoat();var drift=gill?new GillBoat(1):null; // The boat, one or the other.
                var net=ring?.Kit;var rig=drift?.Rig;var w=gill?drift.W:ring.W;   // Her gear and her watch.
                w.Fishing=RodLoad(2);w.Fishing.Hold.Clock=0;w.IceOpen=true;
                bool Book(CargoItem[] box)=>p.TransferCargo(p.Book.Generation,p.HoldRevision,ref w.Fishing,box);
                void Ice(int first,int count) // Net fish go from the hands into the tub. first: number of the first one.
                {
                    for(int i=first;i<first+count;i++)
                        if(gill)((List<GillRig.Fish>)rig.All).Add(new GillRig.Fish{Group=1,Sample=i,Lot=1+i,Size=FishMark.Usual,Kind=kind,At=Berth.Held,Seat=seat,Air=0});
                        else ((List<NetHaul.Fish>)net.All).Add(new NetHaul.Fish{Group=1,Sample=i,Offset=i,Lot=1,Size=FishMark.Usual,Kind=kind,At=Berth.Held,Seat=seat,Air=0});
                    w.Crew[seat].Board(ChestFeet);ulong id=w.Crew[seat].Id;
                    Check(gill?rig.Request(id,GillAct.Ice,Dock()):net.Request(id,HaulAct.Ice),"into the tub");
                }
                void Stow(bool seal){if(gill)rig.Stow(Book,seal);else net.Stow(Book,seal);}
                Ice(0,4);PackNet(w,seat,()=>Stow(false));Ice(4,2);
                Check(p.Book.LoadCount==4 && w.Fishing.Hold.Netted && w.Fishing.Hold.Count==2 && p.Loot(w.Fishing)==9,"three of the box and six of the rods', not those in the tub: "+p.Loot(w.Fishing));
                for(int n=0;n<5;n++)Check(p.Steal(ref w.Fishing,MarketFish.Mackerel)==(n<3?kind:MarketFish.Mackerel),"theft "+n);
                Check(p.Book.LoadCount==1,"the books after the thefts");
                Check(w.Fishing.Hold.Netted && w.Fishing.Hold.Net==kind && w.Fishing.Hold.Count==2 && w.Fishing.Hold.ReservedSlots==2,"the tub is as it was");
                ReturnToBuyer(p);Stow(true);
                Check(w.Fishing.Hold.Count==0 && !w.Fishing.Hold.Netted && (gill?rig.Tally(Berth.Iced):net.Count(Berth.Iced))==0,"the tub is empty");
                Check(p.Book.LoadCount==3 && p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),w.Fishing),"sold "+p.Error);
                var last=p.Book.Last;       // The receipt.
                Check(last.Deposited==9 && last.Boxes.Sum()==6*Prices.Rod(Prices.First) && last.RodLoss==0 && last.Cargo.All(c=>c.Kind==kind) && last.Cargo.Select(c=>c.Count).OrderBy(n=>n).SequenceEqual(new[]{1,2}),$"{last.Deposited} paid for");
                Check(last.Gross==(gill?270:263),"$"+last.Gross); // Six rod fish at $25, and three cod at $40 or herring at $37.50 with the odd half dollars rounded up.
            }
        }
        // What they take is missing from the sale and from both kinds of hold, and the books still open afterwards.
        static void PelicanLedger()
        {
            Company saved=null; // The last commit.
            var p=Tester(1,b=>{saved=b;PortCodec.ReadReport(PortCodec.Report(b));});
            Check(p.TestGear(Installation.Net,true) && p.Depart(1,p.Book.Revision),"depart");
            var f=RodLoad(2);                       // Eight fish in two rod boxes, beside three boxes of herring.
            f.Hold.Clock=0;
            Check(p.TransferCargo(p.Book.Generation,0,ref f,LoadBoxes(3,MarketFish.Herring)),"cargo");
            Check(p.Loot(f)==15 && f.Hold.ReservedSlots==3 && p.Book.LoadCount==12,"loot "+p.Loot(f));
            for(int n=1;n<=15;n++)
            {
                Check(p.Steal(ref f,MarketFish.Mackerel)==(n<=9?MarketFish.Herring:MarketFish.Mackerel) && p.Loot(f)==15-n,"theft "+n);
                Check(p.Book.LoadCount==Math.Max(3,12-n) && p.Book.LoadGrams==500*p.Book.LoadCount && f.Hold.ReservedSlots==3 && f.Hold.Slots==2,"books after "+n);
            }
            Check(p.Steal(ref f,MarketFish.Mackerel)==0 && f.Hold.Total==2 && f.Hold.StoredCents==f.Hold.BatchCents(0)+f.Hold.BatchCents(1),"one left in each box");
            Check(p.TransferCargo(p.Book.Generation,p.HoldRevision,ref f,new CargoItem(99,0,9,9,MarketFish.Herring,0,500,Custody.Box,3,0)),"the net's next box still fits");
            // A theft while the sixth pad is kept for net fish that are iced but in no box yet. After it the crew sells, and the save opens again.
            string dir=Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N")),file=Path.Combine(dir,"company"); // Throwaway save.
            try
            {
                p=Tester(1,b=>PortCodec.Save(file,b));f=default;
                Check(p.TestGear(Installation.Net,true) && p.Depart(1,p.Book.Revision) && p.TransferCargo(p.Book.Generation,0,ref f,LoadBoxes(5,MarketFish.Herring)),"five boxes");
                f.Hold.ReservedSlots=6;             // As the net's Reserve leaves it.
                Check(p.Steal(ref f,MarketFish.Mackerel)==MarketFish.Herring && f.Hold.ReservedSlots==6 && f.Hold.Full,"a theft gives away a pad that iced fish need");
                Check(p.TransferCargo(p.Book.Generation,p.HoldRevision,ref f,new CargoItem(98,0,9,8,MarketFish.Herring,0,500,Custody.Box,5,0)) && p.Book.LoadCount==20,"the sixth box");
                ReturnToBuyer(p);
                Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),f) && p.Book.Last.Deposited==20,"sold without the stolen herring");
                var back=PortCodec.Load(file);
                Check(back.Last.Deposited==20 && back.Last.Gross==p.Book.Last.Gross,"the receipt opens again");
            }
            finally{if(Directory.Exists(dir))Directory.Delete(dir,true);}

            // Sold with one rod fish gone, out of a box with a mix of prices.
            p=Tester(1,b=>{saved=b;PortCodec.ReadReport(PortCodec.Report(b));});
            Check(p.TestGear(Installation.Net,true) && p.Depart(1,p.Book.Revision),"depart again");
            f=default;
            foreach(int old in new[]{0,FishMark.GradeTicks,2*FishMark.GradeTicks,2*FishMark.GradeTicks}){f.Hold.Clock=2*FishMark.GradeTicks;f.Hold.Land(2*FishMark.GradeTicks-old);} // old: ticks since it was caught.
            f.Hold.Freeze();f.Hold.Latch();
            Check(f.Hold.BatchCents(0)==1600+1300+800+800,"mixed box "+f.Hold.BatchCents(0));
            Check(p.Steal(ref f,MarketFish.Pollock)==MarketFish.Pollock && f.Hold.BatchCents(0)==3400 && f.Hold.InSlot(0)==3,"an average one goes");
            ReturnToBuyer(p);
            Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),f) && p.Book.Last.Deposited==3 && p.Book.Last.Boxes[0]==3400 && p.Book.Last.RodLoss==1400,"sale without it, "+p.Book.Last.RodLoss); // Three quarters of 4500 cents, and of the 1900, in steps of 50 lost by lying warm.
            Check(!p.Frozen && saved!=null && p.Steal(ref f,MarketFish.Mackerel)==0,"nothing to take after the sale");

            // Two full boxes of the largest trophies, whose amounts need all their bits. A theft from one leaves the other alone.
            f=default;f.Hold.Clock=1;
            for(int n=0;n<8;n++){f.Hold.Land(1,0,FishMark.Steps);if(n%4==3){f.Hold.Freeze();f.Hold.Latch();}}
            int top=FishMark.Worth(Prices.Rod(Prices.Now),FishMark.Steps,3); // Cents for one of them.
            for(int n=1;n<=6;n++)
                Check(f.Hold.Steal() && f.Hold.BatchCents(1)==top*Math.Max(1,4-n) && f.Hold.BatchCents(0)==top*Math.Min(4,7-n) && f.Hold.StoredCents==top*(8-n) && f.Hold.Total==8-n && f.Hold.Spoiled==0,"trophy "+n);
            Check(!f.Hold.Steal(),"one trophy left in each box");

            var heavy=new CommercialHold(3,6);
            Check(heavy.Transfer(3,0,0,0,LoadBoxes(2,MarketFish.Halibut)) && heavy.Loot==0 && heavy.Steal()==0 && heavy.Count==8,"a halibut is too heavy");
        }
        // The sale never waits while the boat could be lost, and nothing is taken from a boat that is off her lines.
        static void PelicanSafety()
        {
            Watch Crewed(){var w=new Watch();w.Join(1);w.Reset();return w;}
            foreach(var harm in new Action<Watch>[]{w=>w.Risk.Water.Holes=Bilge.Port,w=>w.Risk.Water.Left=1,w=>w.Risk.Practice(false),w=>w.Risk.End=Loss.Flood}) // Leak, water, squall, lost.
            {
                var w=Crewed();harm(w);
                Check(!w.StartRaid(40) && w.Raid.Stage==RaidStage.None,"a raid holds up the sale of a boat in danger");
                w=Crewed();Check(w.StartRaid(40),"start");
                while(w.Raid.A.Act!=PelicanAct.Grab || w.Raid.A.Left>1)Check(!w.StepRaid(()=>MarketFish.Cod),"it goes on");
                harm(w);Check(w.StepRaid(()=>{Check(false,"stolen from a boat in danger");return 0;}) && !w.Raid.Busy,"she sells at once");
                Check(!w.StepRaid(()=>MarketFish.Cod),"only once");
            }
            var p=Tester();Check(p.Depart(1,p.Book.Revision) && !p.Moored(Dock()),"not tied up yet");
            ReturnToBuyer(p);
            Check(p.Moored(Dock()) && !p.Moored(Dock(99)) && !p.Moored(Dock(0,9)) && p.Book.Tied,"off her lines, before the books have noticed");
            // Refused after a raid: the crew is told for a while, nothing holds up the second try, and that one goes through.
            var crew=Crewed();crew.StartRaid(40);
            while(!crew.StepRaid(()=>MarketFish.Cod)){}
            Check(!p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(99),default) && p.Book.Stage==TripStage.Sailing,"sold off her lines");
            crew.RefuseSale();
            Check(!crew.Raid.Busy && crew.Raid.Left==PelicanRaid.Told && !crew.StartRaid(40),"a second raid on one trip");
            for(int i=1;i<=PelicanRaid.Told+1;i++)Check(!crew.StepRaid(null) && crew.Raid.Left==Math.Max(0,PelicanRaid.Told-i),"told for 400 ticks, and no sale by itself");
            Check(crew.Raid.Stage==RaidStage.Refused,"still refused");
            Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),default) && p.Book.Stage==TripStage.Settlement,"the second try");
            foreach(bool tied in new[]{true,false})
            {
                var lines=new DangerLines();lines.NotSold(tied);
                Check(lines.Count==1 && lines.At(0).Text.Split(' ').Length<=8,"what to do after a refused sale");
            }
        }
        // Whoever holds gear, a patch or the shark harpoon slaps nothing.
        static void PelicanHands()
        {
            var tuna=new TunaState();Check(!Watch.GearInHand(0,null,null,null,null) && !Watch.GearInHand(0,new HaulState(),new SquidState(),tuna,new GillState()),"empty hands");
            var haul=new HaulState();haul.Held[2]=1;
            var tens=new SquidState();tens.Held[2]=1;var lamp=new SquidState{LampHand=3};var jig=new SquidState();jig.Lines[4].Owner=3;
            var gill=new GillState();gill.Caught.Add(new GillState.Fish{Kind=MarketFish.Cod,At=Berth.Held,Seat=2});
            var rod=new TunaState();rod.Owner[1]=3;
            Check(new Func<int,bool>[]{i=>Watch.GearInHand(i,haul,null,null,null),i=>Watch.GearInHand(i,null,tens,null,null),i=>Watch.GearInHand(i,null,lamp,null,null),
                i=>Watch.GearInHand(i,null,jig,null,null),i=>Watch.GearInHand(i,null,null,null,gill),i=>Watch.GearInHand(i,null,null,rod,null),
                i=>Watch.GearInHand(i,null,null,new TunaState{Harpooner=3},null),i=>Watch.GearInHand(i,null,null,new TunaState{Gaffer=3},null),
                i=>Watch.GearInHand(i,null,null,new TunaState{Haulers=4},null),i=>Watch.GearInHand(i,null,null,new TunaState{Ice=4},null)}
                .All(busy=>Enumerable.Range(0,6).All(i=>busy(i)==(i==2))),"whose hands are full"); // The third crew slot has it each time.
            var w=new Watch();w.Join(1);w.Reset();w.StartRaid(40);
            while(w.Raid.A.Act!=PelicanAct.Grab)w.StepRaid(()=>MarketFish.Cod);
            w.Crew[0].Pos=w.Raid.A.Spot+V.UnitZ;
            Check(!w.Swat(0,line:true) && !w.Swat(0,haul:new HaulState{Held={[0]=1}}),"gear in hand");
            foreach(var held in new[]{new Command{Keys=Buttons.Reel},new Command{Keys=Buttons.Work},new Command{Panel=1}})Check(!w.Swat(0,held),"slapped while working");
            w.Slap=new SlapRound{A=1,B=2,Phase=SlapPhase.Asked};
            foreach(var phase in new[]{SlapPhase.Counting,SlapPhase.Shown,SlapPhase.Slapping}){w.Slap.Phase=phase;Check(!w.Swat(0),"slapped in the middle of rock paper scissors");}
            w.Slap.Phase=SlapPhase.Asked;
            w.Threat.Harpooner=1;Check(!w.Swat(0),"slapped with the harpoon in hand");w.Threat.Harpooner=0;
            w.Crew[0].Patch=1;Check(!w.Swat(0),"slapped with a patch in hand");w.Crew[0].Patch=0;
            Check(w.Swat(0,new Command{Keys=Buttons.Sprint|Buttons.Duck|Buttons.Ease}),"free hands and the right button down, with an invitation waiting");
            // Whoever hauls the gillnet has empty hands and still no hand free.
            var b=new GillBoat(1);b.W.StartRaid(40);
            while(b.W.Raid.A.Act!=PelicanAct.Grab)b.W.StepRaid(()=>MarketFish.Cod);
            b.Stand(0,b.W.Raid.A.Spot);b.Keys[0].Keys=Buttons.Reel;
            Check(!Watch.GearInHand(0,null,null,null,b.Seen) && !b.W.Swat(0,b.Keys[0],gill:b.Seen),"slapped while hauling the gillnet");
            b.Keys[0].Keys=0;Check(b.W.Swat(0,b.Keys[0],gill:b.Seen),"let go of the hauler");
        }
    }
}
