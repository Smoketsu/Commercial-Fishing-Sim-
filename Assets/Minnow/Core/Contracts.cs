using System;
using System.Collections.Generic;
using System.Linq;

namespace Minnow
{
    // One job the company can sign. Saved whole, so later changes to the generator never alter a signed contract.
    public readonly struct Contract
    {
        public readonly RegionId Region;     // Where it is fished.
        public readonly MarketFish Fish;     // What the buyer asks for.
        public readonly int Days;            // Days to reach the quota, 2 to 4.
        public readonly int Target;          // Quota in dollars, for the crew that signs.
        public readonly TripWeather Weather; // Weather on every day of it.
        public readonly ThreatKind Threat;   // The one threat that may turn up, or None.
        public readonly bool Strict;         // Only Fish counts toward the quota. Other kinds still bring money. False for contract one, and for those signed before this rule: there every sale counts.
        public bool Night=>Fish==MarketFish.Squid; // Squid come to a light only in the dark, so its days at sea are nights.
        public Contract(RegionId region,MarketFish fish,int days,int target,TripWeather weather,ThreatKind threat,bool strict=true)
        {Region=region;Fish=fish;Days=days;Target=target;Weather=weather;Threat=threat;Strict=strict;}
        // Contract one, and every contract from before they were generated.
        public static Contract Classic(int target)=>new Contract(RegionId.GullInlet,MarketFish.Mackerel,3,target,TripWeather.Unsettled,ThreatKind.None,false);
    }

    // A way to fill the hold. One row in All lets the generator ask for that fish.
    public sealed class CatchPlan
    {
        public MarketFish Fish;       // What it catches.
        public string Gear;           // Shown to players.
        public int Day;               // Dollars one good day brings in this fish at fresh prices. Other fish in the same hold don't count toward a quota. Quotas are kept below this.
        public Installation? Buy;     // Gear to buy first. Null when the starting boat already has it.
        public bool Heron;            // Needs the Blue Heron. A plan that buys the Northbound needs her. The rest need Tin Minnow, because her gear fits neither.
        // A company with both big boats has the one that the contract needs each day, see OnlyBoat, so the plans of both are ready.
        public bool Ready(Func<Installation,bool> owns)=>(Buy==null || owns(Buy.Value)) && (Heron?owns(Installation.Heron):
            Buy==Installation.Northbound || !owns(Installation.Heron) && !owns(Installation.Northbound));

        public static readonly CatchPlan[] All={
            // Six boxes of four at $25, less a quarter for the other kinds that take a rod's hook, see RodFish.
            new CatchPlan{Fish=MarketFish.Mackerel,Gear="Rods",Day=450},
            // Two full sets of 12 at $37.50.
            new CatchPlan{Fish=MarketFish.Herring,Gear="Net",Day=900,Buy=Installation.Net},
            // The kit lands two or three fish a set, and a set takes about eight minutes. Two boxes.
            new CatchPlan{Fish=MarketFish.Cod,Gear="Longline kit",Day=320,Buy=Installation.LineKit},
            new CatchPlan{Fish=MarketFish.Halibut,Gear="Longline kit",Day=320,Buy=Installation.LineKit},
            // Twelve boxes from her stern net, a small part of what she can carry.
            new CatchPlan{Fish=MarketFish.Mackerel,Gear="Blue Heron net",Day=1200,Buy=Installation.Heron,Heron=true},
            new CatchPlan{Fish=MarketFish.Herring,Gear="Blue Heron net",Day=1800,Buy=Installation.Heron,Heron=true},
            // Four live baskets of 20 crab at $12.50.
            new CatchPlan{Fish=MarketFish.KingCrab,Gear="Northbound crab pots",Day=1000,Buy=Installation.Northbound},
            // Eight boxes of four scoops at $37.50. Fewer than herring, because each box is picked clean by hand. An estimate.
            new CatchPlan{Fish=MarketFish.Shrimp,Gear="Blue Heron shrimp net",Day=1200,Buy=Installation.Heron,Heron=true},
            // Four boxes of four tens at $37.50. The full six are left for a crew that works the lamps well. An estimate.
            new CatchPlan{Fish=MarketFish.Squid,Gear="Jig lines at night",Day=600},
            // One fish. The limit of three is left for a very good crew. An estimate.
            new CatchPlan{Fish=MarketFish.Tuna,Gear="Tuna rods and harpoon",Day=600},
            // The same as mackerel. An estimate, because a pollock takes longer to bring in.
            new CatchPlan{Fish=MarketFish.Pollock,Gear="Rods",Day=450},
            new CatchPlan{Fish=MarketFish.Pollock,Gear="Blue Heron net",Day=1200,Buy=Installation.Heron,Heron=true},
            // The same boxes as herring at the same price.
            new CatchPlan{Fish=MarketFish.Salmon,Gear="Net",Day=900,Buy=Installation.Net},
            new CatchPlan{Fish=MarketFish.Salmon,Gear="Blue Heron ring net",Day=1800,Buy=Installation.Heron,Heron=true},
            // The same baskets as king crab.
            new CatchPlan{Fish=MarketFish.JonahCrab,Gear="Northbound crab pots",Day=1000,Buy=Installation.Northbound},
            // Six boxes of four at $37.50. Two scripted players, one of them on the bait, bring 18 to 25 fish home from two schools. More poles fill the twelve boxes.
            new CatchPlan{Fish=MarketFish.Skipjack,Gear="Blue Heron poles",Day=900,Buy=Installation.Heron,Heron=true},
            // Eight boxes of four at $37.50. Fewer than herring, because every shell is opened by hand and the rock has to go back. An estimate.
            new CatchPlan{Fish=MarketFish.Scallop,Gear="Blue Heron dredge",Day=1200,Buy=Installation.Heron,Heron=true},
            // What a script brings of each fish on a middling day, see Docs/Gillnets.md. For pollock the rods help.
            new CatchPlan{Fish=MarketFish.Cod,Gear="Gillnet",Day=400,Buy=Installation.Gillnet},
            new CatchPlan{Fish=MarketFish.Pollock,Gear="Gillnet",Day=450,Buy=Installation.Gillnet},
        }; // Add new ones at the end. The shuffle of the offers goes by their place here.
    }

    // Writes the offers on the buyer's desk. The same inputs always give the same offers, on every computer.
    public static class Contracts
    {
        public const int Offered=3;              // Offers on the desk.
        public const int Shortest=2,Longest=4;   // Days in a generated contract.
        static readonly int[] quota={1200,1600,2300,3200,4400}; // The design's quotas for four crew and three days.

        // Quota for four crew and three days. After contract five it rises 10% each time, rounded to $10.
        public static int Quota(int period)
        {
            if(period<1)throw new ArgumentOutOfRangeException(nameof(period));
            if(period<=quota.Length)return quota[period-1];
            int q=quota[quota.Length-1];
            for(int i=quota.Length;i<period && q<1000000;i++)q=(q*11+50)/100*10;
            return q;
        }
        // The most a contract may ask: seven eighths of what good days bring there, the largest share contract one asks of any crew.
        public static int Most(Region place,CatchPlan plan,int days)=>plan.Day*place.Share/100*days*7/8;
        static int Target(int period,int seats,int days,int most)=>Math.Min(Quota(period)*(70+15*(seats-2))/100*days/3,most)/10*10;

        // company: the company's own id, saved with it. period: number of the contract to be signed, 2 or more.
        // seats: crew size, 2 to 6. cash and owns: money and gear when the last contract was cleared, so shopping does not reshuffle the desk.
        // The first offer can always be fished with gear already aboard. The others may need one purchase the company can pay for.
        // seen: offers of this contract that the captain paid to replace, or null. Jobs shown least often come first, so paying brings other jobs while there are any.
        public static Contract[] Offers(Guid company,int period,int seats,int cash,Func<Installation,bool> owns,IReadOnlyCollection<Contract> seen=null)
        {
            if(period<2 || seats<2 || seats>6)throw new ArgumentOutOfRangeException();
            uint seed=2166136261;
            foreach(byte b in company.ToByteArray())seed=unchecked((seed^b)*16777619);
            int past=seen?.Count??0;                    // Offers replaced so far. 0 leaves the desk as it always was.
            int Shown(Region place,MarketFish fish)=>past==0?0:seen.Count(s=>s.Region==place.Id && s.Fish==fish); // How many of them were this job.
            uint Roll(int a,int b,int c)
            {
                uint n=unchecked(seed+(c==2?0:(uint)past*374761393u)+(uint)period*2654435761u+(uint)a*2246822519u+(uint)b*3266489917u+(uint)c*668265263u);
                n^=n>>16;n=unchecked(n*0x7feb352du);n^=n>>15;n=unchecked(n*0x846ca68bu);return n^(n>>16);
            }
            var able=new List<(Region place,CatchPlan plan,bool ready,int shown,uint order)>();
            foreach(var place in Region.All)
            {
                if(!place.Open || place.From>period)continue;
                for(int k=0;k<CatchPlan.All.Length;k++)
                {
                    var plan=CatchPlan.All[k];
                    if(Array.IndexOf(place.Fish,plan.Fish)<0)continue;
                    bool ready=plan.Ready(owns);
                    if(!ready && !InReach(plan,period,cash,owns))continue;
                    able.Add((place,plan,ready,Shown(place,plan.Fish),Roll((int)place.Id,k,1)));
                }
            }
            if(!able.Any(x=>x.ready))throw new InvalidOperationException("No contract fits this boat.");
            var offers=new List<Contract>();
            var used=new List<(Region place,CatchPlan plan)>(); // Pairs already on the desk.
            while(offers.Count<Offered)
            {
                // A pair that is not on the desk yet, then a new region, then a new fish, then the shuffle. The last offer may be in a
                // region already on the desk, or with three regions open every desk would hold one job from each.
                // On a desk that was paid for, a job the crew has seen least often goes before a new region.
                var next=able.Where(x=>offers.Count>0 || x.ready).OrderBy(x=>used.Count(u=>u.place==x.place && u.plan==x.plan))
                    .ThenBy(x=>past==0?0:x.shown+used.Count(u=>u.place==x.place && u.plan.Fish==x.plan.Fish))
                    .ThenBy(x=>offers.Count<Offered-1?used.Count(u=>u.place==x.place):0).ThenBy(x=>used.Count(u=>u.plan.Fish==x.plan.Fish)).ThenBy(x=>x.order).First();
                int again=next.shown+used.Count(u=>u.place==next.place && u.plan.Fish==next.plan.Fish); // The same fish there again gets a different length.
                int slot=offers.Count,days=Shortest+(int)((Roll((int)next.place.Id,(int)next.plan.Fish,2)%3+again)%3);
                // Threats this job can meet.
                var threats=next.place.Threats.Where(t=>t.Ready && t.Fish==next.plan.Fish && Meets(next.plan,t.Kind)).ToArray();
                uint threat=Roll(slot,0,3)%(uint)(threats.Length+1); // Zero is a quiet contract.
                offers.Add(new Contract(next.place.Id,next.plan.Fish,days,Target(period,seats,days,Most(next.place,next.plan,days)),
                    next.place.Weather[Roll(slot,0,4)%(uint)next.place.Weather.Length],threat==0?ThreatKind.None:threats[threat-1].Kind));
                used.Add((next.place,next.plan));
            }
            return offers.ToArray();
        }

        // What the crew sees: the offers from when the last contract was cleared, less any that gear or money spent since has put out of reach.
        // Those give way to offers made for the company as it is now. Buying the gear an offer asks for never removes that offer.
        // cash and owns: as in Offers. bought: purchases since then, oldest first. They are replayed one at a time, so an offer that
        // came onto the desk after one purchase also stays as it was after the next. Paying for new offers is one of them, and replaces all three.
        public static Contract[] Desk(Guid company,int period,int seats,int cash,Func<Installation,bool> owns,IEnumerable<Purchase> bought)
        {
            var desk=Offers(company,period,seats,cash,owns);
            var added=new List<Installation>(); // Gear bought so far.
            var seen=new List<Contract>();      // Offers the captain paid to replace.
            foreach(var p in bought)
            {
                cash-=p.Price;
                bool Now(Installation x)=>owns(x) || added.Contains(x); // Gear the company has by then.
                if(p.Reroll){seen.AddRange(desk);desk=Offers(company,period,seats,cash,Now,seen);continue;}
                added.Add(p.Item);
                Restock(desk,company,period,seats,cash,Now,seen);
            }
            return desk;
        }
        // Replaces the offers on desk that a company with this money and gear can no longer fish. seen: as in Offers.
        static void Restock(Contract[] desk,Guid company,int period,int seats,int cashNow,Func<Installation,bool> ownsNow,List<Contract> seen)
        {
            var now=Offers(company,period,seats,cashNow,ownsNow,seen);
            bool Can(Contract c,bool bought)=>PlanFor(c,period,cashNow,ownsNow) is CatchPlan p && (bought || p.Ready(ownsNow));
            bool Same(Contract a,Contract b)=>a.Region==b.Region && a.Fish==b.Fish && a.Days==b.Days;
            for(int i=0;i<desk.Length;i++)
            {
                if(Can(desk[i],i>0))continue;
                // The first job never needs a purchase. When every new offer is taken, the company's own gear for another number of
                // days always works: there are three lengths, and the other two jobs can only take two of them.
                var own=PlanFor(now[0],period,cashNow,ownsNow);
                var more=Enumerable.Range(Shortest,Longest-Shortest+1).Select(days=>
                    new Contract(now[0].Region,now[0].Fish,days,Target(period,seats,days,Most(Region.Of(now[0].Region),own,days)),now[0].Weather,now[0].Threat));
                desk[i]=now.Concat(more).First(n=>Can(n,i>0) && !desk.Where((d,k)=>k!=i).Any(d=>Same(d,n)));
            }
        }
        // Whether this way of fishing can meet a threat. Sharks follow Tin Minnow's net and her squid lamps, so a job that names them needs one of the two.
        static bool Meets(CatchPlan plan,ThreatKind threat)=>threat!=ThreatKind.Sharks || plan.Buy==Installation.Net || plan.Fish==MarketFish.Squid;
        // How this company would fish an offer: with gear it owns if that can reach the quota, or else one purchase away. Null when neither works.
        // period, cash and owns: as in Offers, but as they are now.
        public static CatchPlan PlanFor(Contract c,int period,int cash,Func<Installation,bool> owns)=>CatchPlan.All
            .Where(p=>p.Fish==c.Fish && Meets(p,c.Threat) && c.Target<=Most(Region.Of(c.Region),p,c.Days) && (p.Ready(owns) || InReach(p,period,cash,owns)))
            .OrderBy(p=>p.Ready(owns)?0:1).FirstOrDefault();
        /// <summary>Which of the two big boats goes out for a signed contract while the captain has not picked one. True: the Blue Heron, which catches its fish. False: the Northbound, also where her crab counts as well because every sale does.</summary>
        public static bool ForHeron(Contract c)=>CatchPlan.All.Any(p=>p.Heron && p.Fish==c.Fish) && (c.Strict || !Region.Of(c.Region).Fish.Any(CommercialHold.Live));
        /// <summary>The one of the two big boats whose catch counts toward a contract, or null where either may: every sale counts, or neither boat catches its fish.</summary>
        public static Boat? OnlyBoat(Contract c)
        {
            bool heron=CatchPlan.All.Any(p=>p.Heron && p.Fish==c.Fish),north=CatchPlan.All.Any(p=>p.Buy==Installation.Northbound && p.Fish==c.Fish); // Which of them catches the fish it asks for.
            return !c.Strict || heron==north?(Boat?)null:heron?Boat.BlueHeron:Boat.Northbound;
        }
        /// <summary>Whether the Blue Heron goes out and not the Northbound. pick: what the captain of both chose, Drum for the Blue Heron, or null. It only counts where either boat may go.</summary>
        public static bool ForHeron(Contract c,RailKit? pick)=>OnlyBoat(c) is Boat only?only==Boat.BlueHeron:pick is RailKit kit?kit==RailKit.Drum:ForHeron(c);
        // One purchase away: the shop would sell it, the company can pay, and the plan then works.
        static bool InReach(CatchPlan plan,int period,int cash,Func<Installation,bool> owns)=>
            plan.Buy is Installation item && Commercial.Allowed(item,period-1,owns) && Commercial.Cost(item)<=cash && plan.Ready(x=>x==item || owns(x));

        // Seed for one day at sea. raw: the seed the day would have had. Moves on to the next seed whose squall suits the weather.
        public static int DaySeed(int raw,TripWeather weather)
        {
            for(;;raw=unchecked(raw+1))
            {
                float power=new StormFront(raw,0).Power; // 0 without a squall, otherwise 0.85 to 1.
                if(weather==TripWeather.Fair?power==0:weather!=TripWeather.Rough || power>=.95f)return raw;
            }
        }
    }
}
