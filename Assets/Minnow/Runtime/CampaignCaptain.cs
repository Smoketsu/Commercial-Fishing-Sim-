#if DEVELOPMENT_BUILD || UNITY_EDITOR || CREW_TEST
using System;
using System.Collections.Generic;
using System.Linq;

namespace Minnow
{
    // The decisions of the scripted captain in CampaignSmoke and in the two-window campaign: what to buy, what to sign, and what a good day's catch is. No Unity in here.
    public sealed class CampaignCaptain
    {
        public readonly HashSet<string> Gear=new HashSet<string>();         // Kinds of job done, by CatchPlan.Gear.
        public readonly HashSet<RegionId> Places=new HashSet<RegionId>();   // Regions with a cleared contract.
        public readonly HashSet<Boat> Boats=new HashSet<Boat>();            // Boats that have finished a job.
        // Every open region, every boat and every kind of job for a fish that an open region holds. The ring net and the trawl of the Blue Heron are different gear in CatchPlan.
        public bool Everything=>Places.Count==Region.All.Count(r=>r.Open) && Boats.Count==3 && Gear.Count==CatchPlan.All.Where(p=>Region.Holds(p.Fish)).Select(p=>p.Gear).Distinct().Count();

        // How the company fishes a contract with the gear it owns. Null when it has to buy something first.
        public static CatchPlan Plan(Company b,Contract c)
        {
            bool Owns(Installation item)=>b.Trade?.Owns(item)==true;   // An ordinary company has no shop until contract one is cleared.
            var plan=Contracts.PlanFor(c,b.Period,b.Cash,Owns);        // The best way, which may still need a purchase.
            if(plan==null || !plan.Ready(Owns))return null;
            // Tin Minnow sails with the kit that KitFor picks for the fish. Two kits catch cod, and pollock come to a rod too, so go by that kit.
            // Cod then goes to the kit that was bought last. The longline still gets its job from halibut.
            var kit=b.Trade?.KitFor(c.Fish,RailKit.None)??RailKit.None;
            return CatchPlan.All.FirstOrDefault(p=>p.Fish==c.Fish && kit!=RailKit.None && Commercial.KitOf(p.Buy)==kit && p.Ready(Owns) &&
                c.Target<=Contracts.Most(Region.Of(c.Region),p,c.Days))??plan;
        }
        public static Boat BoatOf(CatchPlan plan)=>plan.Heron?Boat.BlueHeron:plan.Buy==Installation.Northbound?Boat.Northbound:Boat.TinMinnow;
        public void Cleared(Contract c,CatchPlan plan){Gear.Add(plan.Gear);Places.Add(c.Region);Boats.Add(BoatOf(plan));}

        // The next thing to buy at the counter, or null. Tin Minnow's own gear stays ashore once a bigger boat is bought, so the captain
        // finishes every kind of job she can do first.
        public Installation? Buy(Company b)
        {
            if(b.Trade==null)return null;
            bool small=CatchPlan.All.Where(p=>BoatOf(p)==Boat.TinMinnow).All(p=>Gear.Contains(p.Gear)); // Nothing left to do in Tin Minnow.
            foreach(var item in new[]{Installation.Net,Installation.LineKit,Installation.Gillnet,Installation.Heron,Installation.Northbound})
                if(b.Trade.Offered(b,item) && b.Cash>=Commercial.Cost(item) &&
                    (small || item==Installation.Net || item is Installation.LineKit or Installation.Gillnet) && (item!=Installation.Northbound || b.Trade.Owns(Installation.Heron)))return item;
            return null;
        }
        // The offer to sign: new gear first, then a new region, then a new boat.
        public int Sign(Company b)
        {
            var desk=b.Offers();
            return Enumerable.Range(0,desk.Length).Where(i=>Plan(b,desk[i])!=null).OrderBy(i=>Gear.Contains(Plan(b,desk[i]).Gear))
                .ThenBy(i=>Places.Contains(desk[i].Region)).ThenBy(i=>Boats.Contains(BoatOf(Plan(b,desk[i])))).First();
        }
        // The size number of the rod fish that make a full chest of 24 worth a good day. Near the dock usual ones can't, so they are as large as those far out.
        // eighths: how much of a good day to bring, as in Catch.
        public static int RodSize(Contract c,CatchPlan plan,int eighths=7)
        {
            int goal=plan.Day*Region.Of(c.Region).Share/100*eighths/8*100+300,size=FishMark.Usual; // Cents. The $3 cover the rounding of six boxes to whole dollars.
            while(size<FishMark.Steps && FishMark.Worth(Prices.Rod(c.List),size,Prices.Power(c.Fish,c.List))*24<goal)size++;
            return size;
        }
        // One day's catch, iced and boxed, or alive in the wells: seven eighths of a good day, the most any contract asks for. One entry for each box or basket.
        // clock: trip tick now. room: box places aboard. aboard: what the crew has booked itself today, which counts. Null for nothing.
        // eighths: how much of a good day to bring, 8 for all of it.
        public static List<CargoItem[]> Catch(Contract c,CatchPlan plan,int clock,int room,CargoBatch[] aboard=null,int eighths=7)
        {
            aboard??=Array.Empty<CargoBatch>();
            int goal=plan.Day*Region.Of(c.Region).Share/100*eighths/8*100-aboard.Where(b=>!c.Strict || b.Kind==c.Fish).Sum(b=>b.Cents); // Cents still to bring home. Only what the contract counts.
            int price=Prices.Of(c.Fish,c.List),size=-1;                              // Cents for one piece, and its size number. -1 is the usual one.
            bool crab=CommercialHold.Live(c.Fish);
            int first=crab?CommercialHold.LiveSlot:0,most=crab?CommercialHold.LiveCount:4; // Number of the first place, and animals in each.
            if(crab)room=CommercialHold.LiveSlots;
            int taken=aboard.Count(b=>CommercialHold.Live(b.Kind)==crab);                 // Places that are full already. They fill from the first.
            first+=taken;room-=taken;
            var boxes=new List<CargoItem[]>();
            if(goal<=0)return boxes;
            goal+=50*room;                      // Each box is paid in whole dollars, which may cost up to 50 cents.
            // Where usual fish can't fill the boxes with enough, they are larger, as far out.
            for(int s=FishMark.Usual+1;s<FishMark.Trophy && CommercialHold.Sized(c.Fish) && price*room*most<goal;s++){size=s;price=FishMark.Worth(Prices.Of(c.Fish,c.List),s,Prices.Power(c.Fish,c.List));}
            for(int left=(goal+price-1)/price;left>0 && boxes.Count<room;left-=most) // left: pieces still to stow.
            {
                int slot=first+boxes.Count;
                boxes.Add(Enumerable.Range(0,Math.Min(most,left)).Select(n=>new CargoItem(1000+slot,n,1000+slot,n,c.Fish,clock,600,
                    crab?Custody.Well:Custody.Box,slot,crab?-1:clock,supported:c.Fish==MarketFish.Halibut,size:size)).ToArray()); // 600: grams each. Halibut are landed in the cradle.
            }
            return boxes;
        }
    }
}
#endif
