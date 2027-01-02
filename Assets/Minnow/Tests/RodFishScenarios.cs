using System;
using System.IO;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The kinds beside mackerel and pollock on the rods, see RodFish.
    public static partial class Scenarios
    {
        static void RodFishTable()
        {
            bool Lives(RegionId place,MarketFish kind)=>RodFish.In(place).Any(k=>k.Kind==kind);
            var before=Region.Now.Id;                   // Put back at the end.
            try
            {
                foreach(var place in Region.All.Where(r=>r.Open))
                {
                    var kinds=RodFish.In(place.Id);
                    Region.Use(place.Id);
                    if(Banks.All.Length==0){Check(kinds.Length==0,"no water for rods, but fish for them in "+place.Name);continue;} // Noio Bay, which is fished with poles.
                    int all=kinds.Sum(k=>k.Share),idle=kinds.Where(k=>!RodFish.Sells(k.Kind)).Sum(k=>k.Share); // Of 100 fish: other kinds, and those nobody buys.
                    Check(kinds.Length is >=3 and <=6 && all is >20 and <40 && idle is >0 and <=12,$"{place.Name}: {kinds.Length} kinds, {all}% of the fish, {idle}% unsold");
                    var water=Banks.All.SelectMany(k=>Enumerable.Range(0,200).Select(i=>k.Point+Soundings.Unit(i*137.5f)*(k.Width*MathF.Sqrt(i/200f)))).Where(p=>Soundings.Suitable(p)).Select(Soundings.Depth).ToArray(); // Depths a rod can fish there, metres.
                    foreach(var k in kinds)
                        Check(water.Count(d=>d>=k.Least && d<=k.Most)>water.Length/20,$"no water deep or shallow enough for {k.Kind} in {place.Name}");
                    foreach(bool pollock in new[]{false,true})
                    foreach(float depth in new[]{12f,20f,28f,42f,50f})
                    {
                        var seen=new int[8];                // How many of each sort came up.
                        for(int fish=1;fish<=20000;fish++)seen[RodFish.Sort(place.Id,83,fish,pollock,depth)]++;
                        for(int i=0;i<kinds.Length;i++)
                        {
                            bool lives=depth>=kinds[i].Least && depth<=kinds[i].Most; // Whether it lives in water this deep.
                            Check(lives?MathF.Abs(seen[i+2]/200f-kinds[i].Share)<1:seen[i+2]==0,$"{seen[i+2]} of 20000 were {kinds[i].Kind} at {depth} m in {place.Name}");
                        }
                        Check(seen[pollock?0:1]==0 && seen.Skip(2+kinds.Length).Sum()==0,"a fish that is not of this water in "+place.Name);
                        for(int trip=0;trip<50;trip++)for(int fish=0;fish<=RodFish.Lesson;fish++)Check(RodFish.Sort(place.Id,trip,fish,pollock,depth)==(pollock?1:0),"a stranger among the first four");
                    }
                }
            }
            finally{Region.Use(before);}
            // Sources in Docs/More-Fish.md: none of these lives there.
            Check(!Lives(RegionId.GullInlet,MarketFish.Redfish) && !Lives(RegionId.NeedleSound,MarketFish.StripedBass) && !Lives(RegionId.BellBank,MarketFish.StripedBass) && !Lives(RegionId.BellBank,MarketFish.Sculpin) && !Lives(RegionId.WhiteShelf,MarketFish.Lingcod),"a fish far from home");
            var rod=new Rod{Size=62,Fish=0x1fffff,Sort=7};
            Check(rod.Size==62 && rod.Fish==0x1fffff && rod.Sort==7,"number, sort and size share one field");
            rod.Sort=2;rod.Fish=9;Check(rod.Size==62 && rod.Fish==9 && rod.Sort==2,"each can change alone");
            foreach(MarketFish kind in Enum.GetValues(typeof(MarketFish)))
                if(kind>MarketFish.Scallop)
                    Check(FishMark.Length(kind)>0 && (!RodFish.Sells(kind) || FishMark.Length(kind)<=48) && Region.All.Any(r=>r.Open && RodFish.In(r.Id).Any(k=>k.Kind==kind)) && !Region.Holds(kind),kind+" has a size, a place and no contract");
                else Check(RodFish.Sells(kind),kind+" is not sold");
            var mark=new FishMark(FishMark.Usual,100); // A fresh fish of the usual size.
            Check(mark.Label(MarketFish.Haddock)=="3 haddock · 48 cm · 100% · $16" && mark.Label(MarketFish.Sculpin)=="Sculpin · 28 cm · 100%","labels");
            Check(MenuWords.Fish(MarketFish.ArcticChar)=="Arctic char" && MenuWords.Fish(MarketFish.KingCrab)=="King crab" && MenuWords.Fish(MarketFish.Cod)=="Cod","names");
        }
        // Sort of Gull Inlet's first kind that sells, or that nobody buys.
        static int Stranger(bool sells)=>Array.FindIndex(RodFish.In(RegionId.GullInlet),k=>RodFish.Sells(k.Kind)==sells)+2;
        // A fish nobody buys takes no place from one that sells: not in the tub, not from the net's boxes and not on the pay sheet.
        static void RodFishReserves()
        {
            int unsold=Stranger(false),sold=Stranger(true); // Sorts of the two fish.
            Rod Held(int sort)=>new Rod{Phase=RodPhase.Held,Owner=1,Fish=9,Sort=sort,Revision=8};
            foreach(bool idle in new[]{true,false})             // idle: crewmate 1 holds the fish nobody buys, or else one that sells.
            {
                var t=ToIce();var w=t.w;w.Crew[0].Board(new V(0,0,-3));w.Fishing.A=default;
                SeedTray(t,3);w.Fishing.B=Held(idle?unsold:sold);
                w.Fishing.D=new Rod{Phase=RodPhase.Alongside,Fish=9,Sort=sold,Owner=3};t.Stand(2,3);
                Check(w.Fishing.CanLift==idle && w.Fishing.Pending==(idle?0:1),"a place in the tub, unsold "+idle);
                Check(t.Ask(2,FishAction.Lift,3)==idle,"a fourth fish comes aboard, unsold "+idle);
                w.Fishing.D=default;
                Check(t.Ask(1,FishAction.Ice,-1)==idle,"three fish are iced, unsold "+idle);
            }
            string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N")); // Throwaway save.
            void Tidy(){foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);}
            try
            {
                var p=Open(file);
                while(p.Book.Trade==null || !p.Book.Continue)Work(p);
                Check(p.Depart(1,p.Book.Revision),"sails "+p.Error);
                var f=new Fishery{A=Held(sold)};
                Check(!p.TransferCargo(p.Book.Generation,0,ref f,LoadBoxes(6,MarketFish.Squid)),"a good fish keeps a pad");
                f.A=Held(unsold);
                Check(p.TransferCargo(p.Book.Generation,0,ref f,LoadBoxes(6,MarketFish.Squid)),"six boxes of squid");
                Check(p.Tick(f,Loss.Flood) && p.Book.Last.Uncollected==0,"left on deck");
                // No save, copy or guest's report brings a job for a kind that only a rod takes.
                bool Reads(Action read){try{read();return true;}catch(InvalidDataException){return false;}}
                Tidy();p=Open(file);
                while(p.Book.Trade==null || !p.Book.Continue)Work(p);
                Check(p.Depart(1,p.Book.Revision),"sails again "+p.Error);
                foreach(MarketFish kind in Enum.GetValues(typeof(MarketFish)))
                {
                    var c=p.Book.Contract;bool fine=kind<=MarketFish.Scallop; // The job, and whether anybody may ask for this kind.
                    p.Book.signed=new Contract(c.Region,kind,c.Days,c.Target,c.Weather,c.Threat);
                    Check(Reads(()=>PortCodec.ReadReport(PortCodec.Report(p.Book)))==fine && Reads(()=>PortCodec.Copy(p.Book))==fine,"a job for "+kind);
                    Check(fine || !Commercial.Permits(kind,x=>true),"a hold takes "+kind);
                }
            }
            finally{Tidy();}
        }
        // The ice chest takes a haddock and keeps its kind. It refuses a striped bass, which goes over the side from anywhere on the open deck and is not counted as lost.
        static void RodFishThrownBack()
        {
            int unsold=Stranger(false),sold=Stranger(true),overboard=0,spots=0; // Sorts of the two fish, and how many throws reached the sea.
            foreach(float x in new[]{-1.2f,-.81f,-.6f,0,.6f,1.2f})
                foreach(float z in new[]{-4f,-3f,-2f,-.35f}) // Outside the wheelhouse, whose walls would keep it aboard.
                {
                    var at=new V(x,0,z);                 // Where the crewmate stands.
                    if(Deck.Blocked(at,.3f,0,.144f))continue;
                    spots++;
                    var t=new Trip(1);t.w.Fishing.A=new Rod{Phase=RodPhase.Held,Owner=1,Fish=9,Sort=unsold,Revision=8};
                    t.w.Crew[0].Board(at);t.w.IceOpen=true;t.w.Fishing.Lid=20;
                    Check(t.Ask(0,FishAction.Deposit) && t.w.Fishing.A.Owner==0 && t.w.Fishing.Hold.Count==0,$"let go at {at}");
                    t.Wait(150);
                    if(t.w.Fishing.A.Phase==RodPhase.Escaped)overboard++;
                    Check(t.w.Fishing.Hold.Escaped==0 && t.w.Fishing.Hold.Count==0,$"counted as lost or iced at {at}");
                }
            Check(spots>=8 && overboard==spots,$"{overboard} of {spots} went over the side");
            var ice=new Trip(1);ice.w.Fishing.A=new Rod{Phase=RodPhase.Held,Owner=1,Fish=9,Sort=sold,Revision=8};
            ice.w.Crew[0].Board(new V(-.81f,0,-.35f));ice.w.IceOpen=true;
            Check(ice.Ask(0,FishAction.Deposit) && ice.w.Fishing.Hold.Count==1 && RodFish.Sells(RodFish.Kind(RegionId.GullInlet,ice.w.Fishing.Hold.Sort(0))) && ice.w.Fishing.Hold.Sort(0)>1,"a haddock on ice");
            // The hired deckhand does the same.
            var b=new HandBoat(0);b.W.Fishing.A=new Rod{Phase=RodPhase.Held,Owner=Deckhand.Id,Fish=9,Sort=unsold,Revision=6};
            b.Until(()=>b.W.Fishing.A.Phase==RodPhase.Escaped,1500,"the deckhand throws it back");
            Check(b.W.Fishing.Hold.Count==0 && b.W.Fishing.Hold.Escaped==0 && b.Log.Tail.Contains("Throwing a fish back"),"the deckhand kept it: "+b.Log.Tail);
            // Inside the wheelhouse a wall would stop the fish, so it goes out on deck first.
            foreach(var at in new[]{new V(-.9f,0,3),new V(0,0,1.5f),new V(.6f,0,2.5f)})
            {
                b=new HandBoat(0);b.W.Crew[b.W.Find(Deckhand.Id)].Board(at);
                b.W.Fishing.A=new Rod{Phase=RodPhase.Loose,Fish=9,Sort=unsold,Revision=6,Point=at+V.UnitY*.05f};
                b.Until(()=>b.W.Fishing.A.Phase==RodPhase.Escaped,900,$"thrown back from {at}");
            }
        }
    }
}
