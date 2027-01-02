#if DEVELOPMENT_BUILD
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Minnow.Longline;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The campaign case of the scripted two-player test: an ordinary company from contract one, with a host and one to five guests. Docs/CrewTests.md explains it.
    // The first day of every new region, boat and kind of job is worked: the host steers out and home, and both fish until the first catch is booked.
    // The rest of that day's money, and the other days, are put in the hold, because a whole day takes 21 minutes.
    // The host and the first guest do the work. Further guests only stand aboard, get paid, and join again with the rest.
    // The host decides everything. It leaves one empty file for each step in its report folder, and every guest does the steps in order.
    public sealed partial class SeaTrial
    {
        const int CampaignMost=40;       // Contracts before the test ends without having worked everything. Three companies in four are offered it all by then.
        const int CampaignWage=25;       // Dollars paid to each player every day.
        const float CampaignPatience=1500; // Seconds a player waits for the other's next step. A day at sea is 1,260.
        CampaignHelm testHelm;           // Steers the host's boat. Null when nobody sails her.
        int testStep;                    // Steps given by the host so far, or done by the guest.

        // The host's next step for the guest. step: a kind of gear from CatchPlan, or stop, leave, close, open, paid or end.
        void CampaignTell(string step)=>File.WriteAllText(Path.Combine(testDir,$"step-{++testStep}-{step}"),"");
        // The guest's next step, or null while the host has not given it.
        string CampaignHeard()
        {
            string start=$"step-{testStep+1}-"; // Beginning of its file's name.
            string file=Directory.GetFiles(Path.Combine(testDir,"..","Host"),start+"*").FirstOrDefault();
            return file==null?null:Path.GetFileName(file).Substring(start.Length);
        }
        void CampaignDid()=>File.WriteAllText(Path.Combine(testDir,"did-"+testStep),""); // This guest's mark that it has done a step.
        // The host waits until every guest has done the last step.
        IEnumerator CampaignFollow(float seconds=120)
        {
            var marks=TestGuests.Select(g=>Path.Combine(testDir,"..",g,"did-"+testStep)).ToArray();
            return Until(()=>marks.All(File.Exists),"a guest did not finish step "+testStep,seconds);
        }

        // Puts this window's script for a kind of gear to work. gear: CatchPlan.Gear, or null to stop and only put away a fish that is on deck or in hand.
        void CampaignWork(string gear)
        {
            lineDrill=null;netCrew=null;shipDrill=null;trawlDrill=null;crabDrill=null;
            drillHost=testHost;drillWorking=gear!=null;
            if(testSeat is not ("Host" or "Guest")){testCrew=new TestCrew{Job=TestJob.Wait};return;} // The deck scripts are written for two.
            testCrew=new TestCrew(testHost?4:3){Job=gear==null?TestJob.Stow:gear=="Rods"?TestJob.Work:TestJob.Wait};
            if(gear=="Net")netCrew=new NetCrew();
            else if(gear=="Longline kit")lineDrill=new LineCrew();
            else if(gear=="Northbound crab pots")crabDrill=new CrabCrew(testHost);
            else if(gear is "Blue Heron net" or "Blue Heron ring net")shipDrill=new HeronCrew(testHost,DrillCatch);
        }
        // The scripts for these exist only outside Unity, or a person has to pick the catch by hand.
        static bool CampaignScripted(CatchPlan plan)=>!(plan.Gear is "Jig lines at night" or "Tuna rods and harpoon" or "Gillnet" or "Blue Heron shrimp net" or "Blue Heron dredge" or "Blue Heron poles");
        // What this window sees after payday. Both write it, and pair.py compares them.
        void CampaignBooks()=>TestNote($"day-{board.Period}-{board.Last.Day}",$"{board.Stage} gross {board.Last.Gross} sold {board.Last.Deposited} cash {board.Cash} wallets {string.Join("/",board.Members.Select(m=>m.Wallet))}");

        IEnumerator CampaignGuest()
        {
            while(true)
            {
                string step=null;
                yield return Until(()=>(step=CampaignHeard())!=null,"no step after "+testStep,CampaignPatience);
                testStep++;
                if(step=="leave"){if(testSeat=="Guest")yield return TestDrop(10);}
                else if(step=="close")
                {
                    net.Shutdown();
                    while(running || net.ShutdownInProgress)yield return null;
                    CampaignDid();
                    float limit=Time.realtimeSinceStartup+120; // For the host to open the company again.
                    while(CampaignHeard()!="open" && Time.realtimeSinceStartup<limit)yield return null;
                    testStep++;
                    yield return TestConnect();
                    TestNote("reopened",$"{board.Stage} period {board.Period} cash {board.Cash}");
                }
                else if(step.StartsWith("paid"))
                {
                    int due=int.Parse(step.Substring(5)); // Version of the books that has the wages in it.
                    yield return Until(()=>board.Generation>=due,"never saw payday",30);
                    CampaignBooks();
                }
                else if(step=="stop" || step=="end")CampaignWork(null);
                else CampaignWork(step);
                CampaignDid();
                if(step=="end")yield break;
            }
        }

        // Sends one order as the desk does, once a second until it has worked. seat, a: see PortOrder. all: also what B to F say, the other players' wages.
        IEnumerator CampaignOrder(PortAction action,Func<bool> done,int seat=0,int a=0,int all=0)
        {
            float next=0; // Earliest time to send it again.
            return Until(()=>{
                if(done())return true;
                if(Time.realtimeSinceStartup>=next && !company.Frozen)
                {
                    next=Time.realtimeSinceStartup+1;
                    local.PortRpc(new PortOrder{Action=action,Seat=seat,A=a,B=all,C=all,D=all,E=all,F=all,Revision=board.Revision,Trip=board.Generation,Lines=board.Lines});
                }
                return false;
            },$"no answer to {action} {company?.Error}",30);
        }
        // The host takes the wheel, or leaves it.
        IEnumerator CampaignWheel(bool take)
        {
            float next=0; // Earliest time to try again.
            return Until(()=>{
                if((sim.Pilot==Me)==take)return true;
                if(Time.realtimeSinceStartup<next)return false;
                next=Time.realtimeSinceStartup+.5f;
                if(take)
                {
                    int rod=sim.Fishing.Owned(Me); // Full hands cannot take the wheel. -1 for none.
                    if(rod>=0)sim.FishRequest(Me,FishAction.Rack,rod,sim.Fishing.At(rod).Revision,vessel.Pose);
                    if(sim.Crew[0].Hands>=HandPose.Crate)sim.Act(0,ActionKey.Drop,vessel.Pose);
                    sim.Crew[0].Board(Deck.Pilot);
                }
                sim.Act(0,ActionKey.Use,vessel.Pose);
                return (sim.Pilot==Me)==take;
            },$"wheel, {(take?"take":"leave")}: hands {sim.Crew[0].Hands}, rod {sim.Fishing.Owned(Me)}, {sim.Crew[0].Mode}, pilot {sim.Pilot}",10);
        }
        // Steers to a place, as a player would. If that fails the run goes on from there, and the report says so. name: for the report.
        IEnumerator CampaignSail(V to,string name)
        {
            yield return CampaignWheel(true);
            float from=Time.realtimeSinceStartup;
            var helm=testHelm=new CampaignHelm(to);
            for(float limit=from+600;!helm.Arrived && !helm.Lost && running && Sailing && Time.realtimeSinceStartup<limit;)yield return null;
            testHelm=null;sim.Throttle=sim.Rudder=0;
            string end=helm.Arrived?"arrived":$"FAILED at {vessel.Pose.Origin.X:F0} {vessel.Pose.Origin.Z:F0}"; // Metres east and north.
            TestNote("sail-"+name,$"{end} in {Time.realtimeSinceStartup-from:F0} s, {helm.Stops} stops for land");
            if(!helm.Arrived && Sailing){PutBoat(to,0);yield return new WaitForSecondsRealtime(2);}
        }
        // Both players work the day's gear until the first of the catch is in the company's books. spot: the ground the job names.
        IEnumerator CampaignFish(CatchPlan plan,V spot)
        {
            string gear=plan.Gear;
            var kind=plan.Fish==MarketFish.Salmon?SalmonRun.Kind:Enum.TryParse<StockKind>(plan.Fish.ToString(),out var k)?k:default; // Its schools. Crab have none.
            float from=Time.realtimeSinceStartup,next=0; // When it began, and the earliest time to move the boat again.
            Func<bool> done;                             // The first catch is booked.
            if(gear=="Net")
            {
                // As in NetHaulDrill: 19 m east of a school, so a turn to port goes round it.
                var school=sim.Grounds.Groups.Where(g=>g.Species==kind).OrderBy(g=>Inlet.Range(g.Center,spot)).First();
                PutBoat(Fishery.Flat(school.Center+school.Velocity*30)+V.UnitX*19,0);
                bool set=false; // The ring has been closed.
                done=()=>{var s=HaulNow;set|=s?.Phase>=HaulPhase.Pursing;return set && s?.Phase==HaulPhase.Ready && s.InWell+s.OnDeck.Count+s.Held.Sum(n=>n)==0;};
            }
            else if(gear=="Longline kit")
            {
                PutBoat(spot-Soundings.Unit(DrillCourse)*24,DrillCourse);
                yield return Until(()=>Rope!=null,"no longline aboard",10);
                int first=Rope.Epoch; // Number of the line worked now. The guest racks a fresh one at the end.
                done=()=>Rope!=null && Rope.Epoch>first;
            }
            else
            {
                yield return CampaignWheel(false);
                if(gear=="Rods")
                {
                    sim.Crew[0].Board(Deck.Spawn(0)); // Out of the cabin. TestCrew walks in straight lines.
                    done=()=>sim.Fishing.Hold.Slots>0;
                }
                else if(gear=="Northbound crab pots")
                {
                    PutBoat(spot,DrillCourse);
                    sim.Crew[0].Board(Deck.Spawn(0)); // Straight down to the working deck.
                    done=()=>{if(Crab!=null && Crab.Rail<0 && Crab.BuoyRange>=0 && Crab.BuoyCrab<NorthboundShip.PerBasket)Crab.Ripen();return Crab?.Booked>0;}; // No soaking.
                }
                else done=()=>shipSeen.Booked>0 && shipSeen.Booked>=shipSeen.Aboard;
            }
            CampaignTell(gear);CampaignWork(gear);
            yield return Until(()=>{
                if(done())return true;
                if(!Sailing)return true; // The trip was lost. The books say how.
                if(Time.unscaledTime<next)return false;
                if(gear=="Rods" && !sim.Fishing.At(3).Fishing && !sim.Fishing.At(4).Fishing)
                {
                    if(TestCrew.Beside(sim.Grounds,kind) is V at && Inlet.Range(vessel.Pose.Origin,at)>2){next=Time.unscaledTime+1;PutBoat(at,0);}
                }
                else if(shipDrill!=null && Plant!=null && shipSeen.InRing<DrillCatch && Plant.NetPhase is 0 or 2 && Plant.NetTime<=0 && Plant.Made==0)
                {
                    next=Time.unscaledTime+3;
                    var school=sim.Grounds.Groups.Where(g=>g.Species==kind).OrderByDescending(g=>g.Feeding).First(); // The net ring goes over its middle.
                    PutBoat(Fishery.Flat(school.Center)-Fishery.Flat(V.Transform(HeronShip.RingCentre,System.Numerics.Quaternion.CreateFromAxisAngle(V.UnitY,DrillCourse*Mathf.Deg2Rad))),DrillCourse);
                }
                return false;
            },"nothing caught with "+gear,900);
            TestNote("fished-"+Region.Now.Id+"-"+gear.Replace(' ','-'),$"{(Sailing?"booked":"LOST")} in {Time.realtimeSinceStartup-from:F0} s");
            CampaignTell("stop");CampaignWork(null);
            yield return CampaignFollow();
            yield return Until(()=>!Sailing || sim.Fishing.Pending==0 && sim.Fishing.Hold.Carrier==0,"a fish stayed on deck",60);
        }
        // Fills the hold up to a good day's catch. True when that worked.
        bool CampaignFill(CatchPlan plan)
        {
            StowLast(); // Books what the crew iced, part-full boxes too. Otherwise it would find its place taken when the catch is sold.
            if(plan.Gear=="Rods")return sim.TestFill(company.Book.Contract.Fish==MarketFish.Pollock,CampaignCaptain.RodSize(company.Book.Contract,plan,8));
            return CampaignCaptain.Catch(company.Book.Contract,plan,sim.Fishing.Hold.Clock,company.Book.Trade?.Capacity??6,company.Inventory(),8)
                .All(box=>CommitLanding(company.Book.Generation,LandingRevision,box));
        }

        // The whole campaign, from joining to the last contract. The host's window runs it.
        IEnumerator CampaignHost()
        {
            yield return Until(()=>board.Online==testSize,"a guest never joined",150*(testSize-1));
            yield return new WaitForSecondsRealtime(3); // Let the second window finish loading.
            var captain=new CampaignCaptain();
            var sailed=new HashSet<(RegionId,Boat)>(); // Coasts already sailed, and in which boat.
            bool left=false,closed=false;              // The guest has been away, and the company has been opened again.
            while(!captain.Everything && company.Book.Period<(company.Book.Continue?CampaignMost:CampaignMost+1))
            {
                while(captain.Buy(company.Book) is Installation item)
                {
                    yield return CampaignOrder(PortAction.Install,()=>company.Book.Trade.Owns(item),(int)item,Commercial.Cost(item));
                    TestNote("bought-"+item,Commercial.Cost(item));
                }
                int offer=company.Book.Continue?captain.Sign(company.Book):0; // Contract one is not a choice.
                var plan=CampaignCaptain.Plan(company.Book,company.Book.Continue?company.Book.Offers()[offer]:company.Book.Contract);
                var boat=CampaignCaptain.BoatOf(plan);
                int days;                              // Length of this contract.
                do
                {
                    if(TwoBoats(company.Book)) // The captain's choice of boat.
                    {
                        Request(PortAction.Rail,(int)(plan.Heron?RailKit.Drum:RailKit.None));
                        yield return new WaitForSecondsRealtime(.5f);
                    }
                    yield return CampaignOrder(PortAction.Depart,()=>company.Book.Stage==TripStage.Sailing,offer);
                    var job=company.Book.Contract;days=job.Days;
                    int day=company.Book.Last.Day;
                    yield return Until(()=>board.Stage==TripStage.Sailing && latest.DayClock>0 && Region.Now.Id==job.Region && Deck.Boat==boat,"never sailed",60);
                    yield return new WaitForSecondsRealtime(2);
                    var spot=Fishery.Flat(JobChart.Pick(job).Value.Point); // The ground the job sheet names.
                    bool fresh=day==1 && !(captain.Gear.Contains(plan.Gear) && captain.Places.Contains(job.Region) && captain.Boats.Contains(boat)); // Something here is new.
                    bool sail=fresh && sailed.Add((job.Region,boat));
                    string name=$"{job.Region}-{boat}";
                    if(sail)yield return CampaignSail(spot,name+"-out");
                    else {PutBoat(spot,0);yield return CampaignWheel(true);yield return new WaitForSecondsRealtime(1);}
                    if(!left && company.Book.Period==2)
                    {
                        left=true;CampaignTell("leave");
                        yield return Until(()=>board.Online==testSize-1,"guest never left",30);
                        yield return CampaignFollow();
                    }
                    if(fresh && Sailing && CampaignScripted(plan))yield return CampaignFish(plan,spot);
                    if(Sailing)
                    {
                        TestNote($"filled-{company.Book.Period}-{day}",CampaignFill(plan));
                        if(sail)yield return CampaignSail(Harbor.Berth,name+"-home");
                        yield return CampaignWheel(false);
                        if(!sail)PutBoat(Harbor.Berth,0);
                    }
                    // Tie up and sell. A trip that was lost, or that ran out of time, is settled already.
                    yield return Until(()=>!Sailing || Harbor.Safe(vessel.Pose,sim.DockRank),"never lay still at the pier",60);
                    if(Sailing)
                    {
                        yield return CampaignOrder(PortAction.Tie,()=>company.Book.Tied || company.Book.Stage!=TripStage.Sailing);
                        yield return CampaignOrder(PortAction.Bell,()=>company.Book.Stage!=TripStage.Sailing);
                    }
                    yield return Until(()=>board.Stage==TripStage.Settlement && !returnClock.Active,"no sale",60);
                    var sale=board.Last;
                    if(sale.Late || sale.Disaster!=Loss.None)TestNote($"trouble-{company.Book.Period}-{day}",$"{job.Region} {plan.Gear} late {sale.Late} {sale.Disaster}");
                    int wage=Math.Min(CampaignWage,sale.Gross/testSize); // For each player.
                    yield return CampaignOrder(PortAction.Payroll,()=>company.Book.Stage!=TripStage.Settlement,0,wage,wage);
                    yield return Until(()=>board.Generation==company.Book.Generation,"books not shared",10);
                    CampaignTell("paid-"+company.Book.Generation);CampaignBooks();
                    yield return CampaignFollow();
                    if(company.Book.Stage==TripStage.Failed)
                    {
                        EndTest($"failed: ${company.Book.Banked} of ${job.Target} for {job.Fish} in {job.Region}");
                        while(true)yield return null; // Nothing more happens while the game closes.
                    }
                }while(!company.Book.Continue && !company.Book.Finished);
                captain.Cleared(company.Book.Contract,plan);
                TestNote("cleared-"+company.Book.Period,$"{company.Book.Contract.Fish} in {company.Book.Contract.Region} with {plan.Gear}, {days} days");
                if(!company.Book.Continue)break;
                if(closed || company.Book.Period<2)continue;
                // Everybody leaves, and the company is opened from its save.
                closed=true;
                string books=$"{board.Stage} period {board.Period} cash {board.Cash}";
                CampaignTell("close");
                yield return CampaignFollow();
                net.Shutdown();
                while(running || net.ShutdownInProgress)yield return null;
                yield return TestConnect();
                TestNote("reopened",$"{board.Stage} period {board.Period} cash {board.Cash}");
                TestNote("same-books",books==$"{board.Stage} period {board.Period} cash {board.Cash}");
                CampaignTell("open");
                yield return CampaignFollow();
            }
            TestNote("regions",string.Join(" ",captain.Places.OrderBy(p=>p)));
            TestNote("boats",string.Join(" ",captain.Boats.OrderBy(b=>b)));
            TestNote("jobs",string.Join(", ",captain.Gear.OrderBy(g=>g)));
            TestNote("everything",captain.Everything);
            CampaignTell("end");
            yield return CampaignFollow();
        }
    }
}
#endif
