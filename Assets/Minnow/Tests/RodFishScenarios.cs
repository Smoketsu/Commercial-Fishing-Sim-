using System;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The kinds beside mackerel and pollock on the rods, see RodFish.
    public static partial class Scenarios
    {
        static void RodFishTable()
        {
            foreach(var place in Region.All.Where(r=>r.Open))
            {
                var kinds=RodFish.In(place.Id);
                int all=kinds.Sum(k=>k.Share),idle=kinds.Where(k=>!RodFish.Sells(k.Kind)).Sum(k=>k.Share); // Of 100 fish: other kinds, and those nobody buys.
                Check(kinds.Length is >=3 and <=6 && all is >20 and <40 && idle is >0 and <=12,$"{place.Name}: {kinds.Length} kinds, {all}% of the fish, {idle}% unsold");
                foreach(bool pollock in new[]{false,true})
                {
                    var seen=new int[8];                // How many of each sort came up.
                    for(int fish=1;fish<=20000;fish++)seen[RodFish.Sort(place.Id,83,fish,pollock)]++;
                    for(int i=0;i<kinds.Length;i++)Check(MathF.Abs(seen[i+2]/200f-kinds[i].Share)<1,$"{seen[i+2]} of 20000 were {kinds[i].Kind} in {place.Name}");
                    Check(seen[pollock?0:1]==0 && seen.Skip(2+kinds.Length).Sum()==0,"a fish that is not of this water in "+place.Name);
                    for(int trip=0;trip<50;trip++)for(int fish=0;fish<=RodFish.Lesson;fish++)Check(RodFish.Sort(place.Id,trip,fish,pollock)==(pollock?1:0),"a stranger among the first box");
                }
            }
            foreach(MarketFish kind in Enum.GetValues(typeof(MarketFish)))
                if(kind>MarketFish.Scallop)
                    Check(FishMark.Length(kind)>0 && (!RodFish.Sells(kind) || FishMark.Length(kind)<=48) && Region.All.Any(r=>r.Open && RodFish.In(r.Id).Any(k=>k.Kind==kind)) && !Region.Holds(kind),kind+" has a size, a place and no contract");
                else Check(RodFish.Sells(kind),kind+" is not sold");
            var mark=new FishMark(FishMark.Usual,100); // A fresh fish of the usual size.
            Check(mark.Label(MarketFish.Haddock)=="Haddock · 48 cm · 100% · $25" && mark.Label(MarketFish.Sculpin)=="Sculpin · 28 cm · 100%","labels");
            Check(MenuWords.Fish(MarketFish.BlackSeaBass)=="Black sea bass" && MenuWords.Fish(MarketFish.KingCrab)=="King crab" && MenuWords.Fish(MarketFish.Cod)=="Cod","names");
        }
        // Number of the first fish on trip 0 in Gull Inlet that sells, or that nobody buys.
        static int StrangerNumber(bool sells)=>Enumerable.Range(5,500).First(n=>RodFish.Sort(RegionId.GullInlet,0,n,false) is var s && s>1 && RodFish.Sells(RodFish.Kind(RegionId.GullInlet,s))==sells);
        // The ice chest takes a haddock and keeps its kind. It refuses a sculpin, which goes over the side from anywhere on the open deck and is not counted as lost.
        static void RodFishThrownBack()
        {
            int unsold=StrangerNumber(false),sold=StrangerNumber(true),overboard=0,spots=0; // Fish numbers, and how many throws reached the sea.
            foreach(float x in new[]{-1.2f,-.81f,-.6f,0,.6f,1.2f})
                foreach(float z in new[]{-4f,-3f,-2f,-.35f}) // Outside the wheelhouse, whose walls would keep it aboard.
                {
                    var at=new V(x,0,z);                 // Where the crewmate stands.
                    if(Deck.Blocked(at,.3f,0,.144f))continue;
                    spots++;
                    var t=new Trip(1);t.w.Fishing.A=new Rod{Phase=RodPhase.Held,Owner=1,Fish=unsold,Revision=8};
                    t.w.Crew[0].Board(at);t.w.IceOpen=true;t.w.Fishing.Lid=20;
                    Check(t.Ask(0,FishAction.Deposit) && t.w.Fishing.A.Owner==0 && t.w.Fishing.Hold.Count==0,$"let go at {at}");
                    t.Wait(150);
                    if(t.w.Fishing.A.Phase==RodPhase.Escaped)overboard++;
                    Check(t.w.Fishing.Hold.Escaped==0 && t.w.Fishing.Hold.Count==0,$"counted as lost or iced at {at}");
                }
            Check(spots>=8 && overboard==spots,$"{overboard} of {spots} went over the side");
            var ice=new Trip(1);ice.w.Fishing.A=new Rod{Phase=RodPhase.Held,Owner=1,Fish=sold,Revision=8};
            ice.w.Crew[0].Board(new V(-.81f,0,-.35f));ice.w.IceOpen=true;
            Check(ice.Ask(0,FishAction.Deposit) && ice.w.Fishing.Hold.Count==1 && RodFish.Sells(RodFish.Kind(RegionId.GullInlet,ice.w.Fishing.Hold.Sort(0))) && ice.w.Fishing.Hold.Sort(0)>1,"a haddock on ice");
            // The hired deckhand does the same.
            var b=new HandBoat(0);b.W.Fishing.A=new Rod{Phase=RodPhase.Held,Owner=Deckhand.Id,Fish=unsold,Revision=6};
            b.Until(()=>b.W.Fishing.A.Phase==RodPhase.Escaped,1500,"the deckhand throws it back");
            Check(b.W.Fishing.Hold.Count==0 && b.W.Fishing.Hold.Escaped==0 && b.Log.Tail.Contains("Throwing a fish back"),"the deckhand kept it: "+b.Log.Tail);
        }
    }
}
