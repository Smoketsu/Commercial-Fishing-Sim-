using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Measures the campaign without Unity. No argument: every boat sails to every ground and home, and only trips with trouble are printed.
    // "day": the table of what two scripted players earn in each job's day. "day 6": the same with four more people standing on the deck of the rods, ring net and pots. "GullInlet/TinMinnow/Pollock": prints one trip as it is sailed.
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
        public static void CampaignTrialMain(string[] args)
        {
            if(args.Length>0 && args[0]=="day"){if(args.Length>1)hands=int.Parse(args[1]);DayMain();return;}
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
