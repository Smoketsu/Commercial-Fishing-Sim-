using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Measures the campaign without Unity. No argument: every boat sails to every ground and home, and only trips with trouble are printed.
    // "day": the table of what two scripted players earn in each job's day. "day 6": the same with four more people standing on the deck of the rods, ring net and pots. "GullInlet/TinMinnow/Pollock": prints one trip as it is sailed.
    // "captain": the shopping and signing of CampaignSmoke without the sailing. It fails when the scripted captain cannot work every kind of job.
    public static class CampaignTrial { public static void Main(string[] args)=>Scenarios.CampaignTrialMain(args); }
    public static partial class Scenarios
    {
        static Boat BoatOf(CatchPlan p)=>p.Heron?Boat.BlueHeron:p.Buy==Installation.Northbound?Boat.Northbound:Boat.TinMinnow;
        static bool trace; // Print the way she sails.
        // Steers b to a place, world metres, and returns the ticks it took. helm: the scripted helmsman, with Arrived, Lost and Stops.
        static int SailTo(PathBoat b,V to,out CampaignHelm helm)
        {
            helm=new CampaignHelm(to);int t=0;
            while(t<40000 && !helm.Arrived && !helm.Lost){helm.Step(b.Hull,b.W.Bottom,ref b.W.Throttle,ref b.W.Rudder);b.Step();t++;if(trace && t%100==0)Console.WriteLine($"{t/50}s {b.Hull.Origin.X:F0},{b.Hull.Origin.Z:F0} hdg {b.Hull.Heading:F0} v {b.Hull.Velocity.Length():F1} thr {b.W.Throttle:F2} rud {b.W.Rudder:F2} deep {b.W.Bottom(b.Hull.Origin):F1} stops {helm.Stops}");}
            return t;
        }
        // Plays the books of one test company with the scripted captain, and returns the contracts it took until everything was worked, or 0 when it never was.
        // first: first number of the company's id, which decides the offers. most: the last contract that may complete it. say: print each contract.
        static int Captained(int first,int most,bool say)
        {
            var p=Tester();var captain=new CampaignCaptain();
            typeof(Commercial).GetField("Id").SetValue(p.Book.Trade,new Guid(first,7,9,1,2,3,4,5,6,7,8)); // As in CampaignSmoke.
            for(;p.Book.Period<most;)
            {
                while(captain.Buy(p.Book) is Installation item)
                    Check(p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,item,Commercial.Cost(item),x=>true),"cannot buy "+item);
                bool signing=p.Book.Continue;     // False only for contract one.
                int offer=signing?captain.Sign(p.Book):0;
                var c=signing?p.Book.Offers()[offer]:p.Book.Contract;var plan=CampaignCaptain.Plan(p.Book,c);
                var kit=p.Book.Trade.KitFor(c.Fish,RailKit.None); // What Tin Minnow sails with.
                Check(BoatOf(plan)!=Boat.TinMinnow || Commercial.KitOf(plan.Buy)==(kit is RailKit.Squid or RailKit.Tuna?RailKit.None:kit),$"{plan.Gear} planned for {c.Fish}, but {kit} is fitted");
                for(int day=1;day<=c.Days;day++)
                {
                    Check(p.Depart(1,p.Book.Revision,offer),"depart");
                    Fishery state=default;
                    if(plan.Gear=="Rods")
                    {
                        var boat=new Trip().w;Check(boat.TestFill(c.Fish==MarketFish.Pollock,CampaignCaptain.RodSize(c,plan)),"rod boxes"); // As in CampaignSmoke.
                        state=boat.Fishing;
                    }
                    else
                        foreach(var box in CampaignCaptain.Catch(c,plan,0,p.Book.Trade.Capacity))
                            Check(p.TransferCargo(p.Book.Generation,p.Book.CargoRevision,ref state,box),$"box {box[0].Slot} of {c.Fish}");
                    ReturnToBuyer(p);
                    Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),state) && p.Pay(1,p.Book.Revision,new[]{25}),"sold and paid");
                    Check(p.Book.Last.Gross>=plan.Day*Region.Of(c.Region).Share/100*7/8,$"${p.Book.Last.Gross} is no good day's money for {c.Fish} in {c.Region}"); // As CampaignSmoke asks.
                }
                Check(p.Book.Stage==TripStage.Cleared,$"${p.Book.Banked} of ${c.Target} for {c.Fish} in {c.Region} with {plan.Gear}");
                captain.Cleared(c,plan);
                if(say)Console.WriteLine($"{p.Book.Period,2} {c.Region} {c.Fish} with {plan.Gear}, {c.Days} days, cash ${p.Book.Cash}");
                if(captain.Everything)return p.Book.Period;
            }
            if(say)Console.WriteLine("never worked: "+string.Join(", ",CatchPlan.All.Select(x=>x.Gear).Distinct().Where(g=>!captain.Gear.Contains(g))));
            return 0;
        }
        static void CaptainMain()
        {
            int took=Captained(Smoke,17,true);    // Most less Beyond in CampaignSmoke, which plays three contracts more before contract 20.
            var all=Enumerable.Range(0,61).Select(n=>n==Smoke?0:Captained(n,40,false)).ToArray(); // 40 is CampaignMost in SeaTrial.TestCampaign.
            Console.WriteLine($"CampaignSmoke works everything in {took} contracts. Of 60 other companies {all.Count(n=>n>0)} do within 40, the quickest: "+
                string.Join(", ",Enumerable.Range(0,all.Length).Where(n=>all[n]>0).OrderBy(n=>all[n]).Take(5).Select(n=>$"{n} in {all[n]}")));
            Check(took>0 && all.Count(n=>n>0)>30,"the scripted captain does not get through the campaign");
        }
        const int Smoke=15;                       // First number of the company's id in CampaignSmoke.
        public static void CampaignTrialMain(string[] args)
        {
            if(args.Length>0 && args[0]=="day")
            {
                string only=null;              // "day GullInlet" measures one region, so several can run side by side.
                for(int i=1;i<args.Length;i++)if(int.TryParse(args[i],out int n))hands=n;else only=args[i];
                DayMain(only);return;
            }
            if(args.Length>1 && args[0]=="trip") // "trip BellBank": a whole day aboard the Blue Heron that nets every kind, near the harbor and far out.
            {
                Region.Use((RegionId)Enum.Parse(typeof(RegionId),args[1]));Deck.Use(Boat.BlueHeron);
                foreach(bool far in new[]{false,true})for(int seed=1;seed<=3;seed++)
                {
                    int sale=RingDay(Harbor.DayTicks-3000,0,seed*83,far,out string note);
                    Console.WriteLine($"{args[1]} {(far?"far ":"near")} ${sale} | {note}");
                }
                return;
            }
            if(args.Length>0 && args[0]=="captain"){CaptainMain();return;}
            trace=args.Length>0;
            foreach(var place in Region.All)foreach(Boat boat in Enum.GetValues(typeof(Boat)))
            {
                Region.Use(place.Id);Deck.Use(boat);
                foreach(var fish in place.Fish)
                {
                    if(!CatchPlan.All.Any(p=>p.Fish==fish && BoatOf(p)==boat))continue;
                    if(trace && args[0]!=place.Id+"/"+boat+"/"+fish)continue;
                    var job=new Contract(place.Id,fish,3,100,default,default);
                    foreach(var s in JobChart.Spots(job))
                    {
                        var b=new PathBoat(Harbor.Berth){Burst=true};b.Keys.Panel=0;
                        int t=SailTo(b,s.Point,out var there),u=SailTo(b,Harbor.Berth,out var home);
                        string note=$"{place.Id} {boat} {fish} {s.Name}: {Inlet.Range(s.Point,Harbor.Berth):F0} m, out {t/3000f:F1} min {there.Stops} stops {there.Arrived}, home {u/3000f:F1} min {home.Stops} stops {home.Arrived}, in berth {Harbor.Inside(b.Hull)} off {Harbor.Offset(b.Hull)}, blows {b.W.Aground} {b.W.Risk.End}";
                        if(there.Stops+home.Stops>0 || !there.Arrived || !home.Arrived || !Harbor.Inside(b.Hull))Console.WriteLine(note);
                    }
                }
            }
        }
    }
}
