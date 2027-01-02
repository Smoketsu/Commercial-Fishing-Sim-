using System;
using System.Linq;
using Minnow.Heron;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2;
using Chore=Minnow.Heron.Job;

namespace Minnow
{
    // Mending the Blue Heron's nets: lacing the tears, what a mended net catches, and going over the side with it.
    public static partial class Scenarios
    {
        // Input of a sailor that looks at a place on the net over the tub. at: model metres. hold: LMB is down.
        static Command AtNet(Sailor s,F at,bool hold)
        {
            var to=at-new F(s.Pos.X,s.Pos.Z+HeronHull.Mid);
            return new Command{Yaw=MathF.Atan2(to.X,to.Y)*57.29578f,Pitch=MathF.Atan2(SortTable.Eye-NetBench.Top,to.Length())*57.29578f,Keys=hold?Buttons.Reel:0};
        }
        // Moves the hand of crew slot i over the net in a straight line, 1 m a second, and runs the boat meanwhile.
        static void Draw(HeronTrip t,int i,F from,F to,bool hold)
        {
            int ticks=Math.Max(1,(int)((to-from).Length()/.02f));
            for(int n=1;n<=ticks;n++){t.Inputs[i]=AtNet(t.W.Crew[i],F.Lerp(from,to,n/(float)ticks),hold);t.Run(1);}
        }
        // Crew slot i laces a tear up to a knot without one mistake, and lets go.
        static void Lace(HeronTrip t,int i,int tear,int knots=NetBench.Knots)
        {
            var net=t.Ship.Trawl.Mend;var at=net.Rest(tear);
            Draw(t,i,at,at,false);Draw(t,i,at,at,true);
            while(net.Laced(tear)<knots){var next=net.Knot(tear,net.Laced(tear));Draw(t,i,at,next,true);at=next;}
            t.Inputs[i]=default;t.Run(1);
        }
        static void MendTears()=>OnHeron(()=>
        {
            var t=new HeronTrip(3);var ship=t.Ship;var net=ship.Trawl.Mend;
            var deck=Walk(Deck.Landing,false).Keys.Select(c=>new V(c.x*cell,0,c.z*cell)+V.UnitZ*HeronHull.Mid).Where(NetBench.Beside).ToArray();
            Check(deck.Any(p=>V.Distance(p,new V(-.65f,0,3.55f))<.1f) && deck.Any(p=>V.Distance(p,new V(-1.45f,0,2.75f))<.1f),"room on two sides of the tub");
            for(int a=0;a<NetBench.Tears;a++)for(int k=0;k<NetBench.Knots;k++)
            {
                var at=net.Knot(a,k);
                Check(at.X>NetBench.Port+.06f && at.X<NetBench.Starboard-.06f && at.Y>NetBench.Aft+.06f && at.Y<NetBench.Fore-.06f,"a knot beside the tub "+at);
            }
            t.Stand(1,2.5f,6);t.Stand(2,-.65f,3.55f);t.Stand(3,-1.45f,2.75f);t.Run(2);
            Check(net.Busy && net.Closed==0 && ShipGuide.Hint(Seen(t),1)=="Hold LMB on a needle  Mend the net   /   3 torn","torn when she sails: "+ShipGuide.Hint(Seen(t),1));
            Lace(t,1,0,4);Check(net.Laced(0)==4 && net.Holder(0)==-1,"three stitches, and letting go keeps them, "+net.Laced(0));
            // The needle has to come along: a click on the next knot does nothing.
            var far=net.Knot(0,5);Draw(t,1,far,far,false);Draw(t,1,far,far,true);Check(net.Laced(0)==4,"clicks its way along");t.Inputs[1]=default;t.Run(1);
            // Straight on to the knot after the next: the twine tangles and two stitches are gone.
            var at4=net.Rest(0);Draw(t,1,at4,at4,false);Draw(t,1,at4,at4,true);
            Check(net.Holder(0)==1 && Seen(t).Plant.Trawl.Mend.Holder(0)==1 && ShipGuide.Hint(Seen(t),1)=="Draw it to the next knot   Skip none","the needle is in hand");
            // Nobody takes it out of that hand.
            Draw(t,2,at4,at4,false);Draw(t,2,at4,at4,true);Check(net.Holder(0)==1,"takes a needle that is in use");t.Inputs[2]=default;
            Draw(t,1,at4,net.Knot(0,5),true);
            Check(net.Laced(0)==2 && net.Hurt(1) && net.Holder(0)==-1 && ShipGuide.Hint(Seen(t),1).StartsWith("You skipped a knot"),"a skipped knot pulls out two, left "+net.Laced(0));
            t.Inputs[1]=default;t.Run(40);Check(!net.Hurt(1),"tangled for good");
            Lace(t,1,0);Lace(t,2,1);Check(net.Closed==2,"two tears closed from two sides, "+net.Closed);
            var copy=Seen(t).Plant.Trawl.Mend;
            Check(copy.Closed==2 && copy.Busy && copy.Laced(2)==0 && ShipGuide.Net(Seen(t))=="On the drum   2 of 3 mended","guest sees "+ShipGuide.Net(Seen(t)));
            // Each net keeps its own tears, and the dredge has none.
            t.Stand(1,.3f,1.45f);t.Must(1,Chore.FitTrawl,true);t.Run(1);Check(net.Closed==0 && net.Busy,"the trawl has its own tears");
            Lace(t,1,2);t.Must(1,Chore.FitShrimp,true);t.Run(1);Check(net.Closed==0,"so has the shrimp net");
            t.Must(1,Chore.FitDredge,true);t.Run(1);Check(!net.Spread && !net.Busy && ShipGuide.Hint(Seen(t),1)==null,"nothing to mend on a dredge");
            t.Must(1,Chore.FitRing,true);t.Run(1);Check(net.Closed==2,"the ring net is as it was");
            // No mending with a crate in both arms, or while the net is out.
            t.W.Crew[1].Hands=HandPose.Idle;Lace(t,1,2);Check(net.Closed==3 && net.Spread && !net.Busy && ShipGuide.Hint(Seen(t),1)==null,"whole");
            t.Must(1,Chore.Net);t.Run(1);Check(!net.Spread && net.Closed==3,"out with it");
        });
        // A haul of the ring net round a school that keeps still. tears: how many are closed first. Returns the fish in it.
        static int Ring(HeronTrip t,int tears,int school=1)
        {
            t.Stand(2,-.65f,3.55f);t.Run(2);
            for(int n=0;n<tears;n++)Lace(t,1,n);
            t.Stand(2,2.5f,6);t.Run(60);
            int had=t.W.Grounds.Captured;t.Haul(school);return t.W.Grounds.Captured-had;
        }
        static void MendHaul()=>OnHeron(()=>
        {
            // A school that feeds near the top comes up whole with any net. Noise drives it down, and one that doesn't feed keeps still deeper.
            // group: the school. least: tears that must be closed to reach it.
            foreach(var (group,scared,least) in new[]{(1,false,0),(1,true,1),(4,false,3)})
                for(int tears=0;tears<=3;tears++)
                {
                    var t=new HeronTrip(2);var school=t.W.Grounds.Groups[group];int stock=school.Stock;
                    if(scared)t.Each=()=>school.Alarm=.9f;
                    int fish=Ring(t,tears,group);
                    Check(fish==(tears<least?0:stock) && t.Ship.Plant.Raw==(fish+3)/4,$"{tears} tears closed, school {group} scared {scared}, {fish} of {stock} fish in {t.Ship.Plant.Raw} boxes");
                    Check(t.Ship.Trawl.Mend.Closed==0 && t.Ship.Trawl.Mend.Worn==1,"that haul tore it again");
                }
            // The screen says why the ring stays empty over a deep one.
            var deep=new HeronTrip(1);deep.Stand(1,.3f,1.45f);deep.Park(4);deep.Must(1,Chore.Net);deep.Run(210);deep.Park(4);deep.Run(20);
            Check(ShipGuide.Net(Seen(deep))=="Set   School too deep   Mend the net",ShipGuide.Net(Seen(deep)));
            // Too fast, and all claims on the fish are given back.
            var quick=new HeronTrip(2);quick.Stand(2,-.65f,3.55f);quick.Run(2);for(int n=0;n<3;n++)Lace(quick,1,n);
            int free=quick.W.Grounds.Groups[1].Available;quick.Stand(1,.3f,1.45f);quick.Stand(2,2.5f,6);quick.Run(60);quick.Park(1);
            quick.Must(1,Chore.Net);quick.Run(210);quick.Park(1);quick.Must(1,Chore.Net);quick.Run(1);
            Check(quick.Ship.InRing>12 || quick.W.Grounds.Groups[1].Available<free-12,"more than one claim on them");
            quick.Park(1,2.6f);quick.Run(2);Check(quick.W.Grounds.Groups[1].Available==free && quick.Ship.Escaped,"fish that got away are free again");
            // The trawl fishes a wider strip: one tow over each of four schools, with the engine running.
            int Tow(int tears)
            {
                int bag=0;
                for(int s=1;s<=4;s++)
                {
                    var t=new HeronTrip(2);t.Stand(1,.3f,1.45f);t.Must(1,Chore.FitTrawl,true);t.Stand(2,-.65f,3.55f);t.Run(2);
                    for(int n=0;n<tears;n++)Lace(t,1,n);
                    t.Stand(2,2.5f,6);t.Run(60);t.Must(1,Chore.Net);t.Run(420);
                    Check(MathF.Abs(t.Ship.Trawl.Half-HeronTrawl.HalfMouth-1.2f*tears)<1e-3f,"mouth "+t.Ship.Trawl.Half);
                    TowPast(t,s,2,side:0,each:()=>t.W.Throttle=.6f);bag+=t.Ship.Trawl.Bag;
                }
                return bag;
            }
            int torn=Tow(0),whole=Tow(3);
            Console.WriteLine($"      four tows: torn {torn}, mended {whole} fish");
            Check(whole>torn*1.2f,$"a mended trawl catches more, {torn} and {whole}");
            // The kraken takes the net in the water, and the new one is torn too. A net on the drum keeps its stitches.
            var k=new HeronTrip(2);k.Stand(2,-.65f,3.55f);k.Run(2);Lace(k,1,0);k.Ship.Shaken(k.W.Grounds);Check(k.Ship.Trawl.Mend.Closed==1,"on the drum");
            k.Stand(1,.3f,1.45f);k.Stand(2,2.5f,6);k.Run(60);k.Must(1,Chore.Net);k.Run(210);k.Ship.Shaken(k.W.Grounds);k.Run(1);
            Check(k.Ship.Trawl.Mend.Closed==0 && k.Ship.Trawl.Mend.Spread,"gone with the kraken");
        });
        static void MendOverboard()=>OnHeron(()=>
        {
            // From every place where they can mend, lying still, under way and rolling.
            var plant=new HeronWatch{Fitted=true,Trawl=new HeronTrawl()};plant.Crew[1].Active=true;
            var places=Walk(Deck.Landing,false).Keys.Where(c=>c.x%4==0 && c.z%4==0).Select(c=>(x:c.x*cell,z:c.z*cell+HeronHull.Mid))
                .Where(c=>{plant.Crew[1].Pos=new V(c.x,0,c.z);return NetBench.At(plant,1);}).ToArray();
            Check(places.Length>=12,"places to mend "+places.Length);
            foreach(var (x,z) in places)
                foreach(var (speed,roll) in new[]{(0f,0f),(1.5f,0f),(0f,9f),(1.5f,-9f)})
                {
                    var t=new HeronTrip(3);t.Park(1,speed,roll);t.Stand(1,.3f,1.45f);t.Stand(2,x,z);t.Stand(3,2.55f,6.1f);t.Run(2);
                    var net=t.Ship.Trawl.Mend;var at=net.Rest(1);
                    Draw(t,1,at,at,false);Draw(t,1,at,at,true);Check(net.Holder(1)==1,$"cannot reach the needle from {x} {z}");
                    Check(ShipGuide.Hint(Seen(t),0).StartsWith("Somebody is mending the net!"),"a warning at the winch: "+ShipGuide.Hint(Seen(t),0));
                    t.Must(1,Chore.Net);
                    ref var s=ref t.W.Crew[1];
                    Check(s.Mode==Mode.Air && net.Drags==1 && net.Taken==2,"the net takes them along");
                    t.Inputs[1]=default;
                    for(int n=0;n<150 && s.Mode==Mode.Air;n++)t.Run(1);
                    var end=t.Hull.Local(s.Pos);
                    Check(s.Mode==Mode.Swim && end.X<-HeronHull.Width/2,$"from {x} {z} at {speed} m/s, roll {roll}: {s.Mode} at {end}");
                    Check(t.W.Crew[0].Mode==Mode.Deck && t.W.Crew[2].Mode==Mode.Deck,"nobody else goes");
                    var seen=Seen(t).Plant.Trawl.Mend;Check(seen.Drags==1 && seen.Taken==2 && !seen.Spread,"every screen knows who it was");
                }
            // Whoever let go more than a second ago, or has walked away, stays aboard. So does the mender who lets it out.
            foreach(int way in new[]{0,1,2})
            {
                var t=new HeronTrip(2);t.Stand(1,2.5f,6);t.Stand(2,-.65f,3.55f);t.Run(2);Lace(t,1,0,3);
                if(way==0){t.Run(60);Check(t.Ship.Trawl.Mend.Wanted,"the winch still warns");t.Run(200);Check(!t.Ship.Trawl.Mend.Wanted,"and then no longer");}
                else t.Stand(2,way==1?2.55f:.3f,way==1?6.1f:1.45f);
                if(way<2)t.Stand(1,.3f,1.45f);
                t.Must(way<2?1ul:2,Chore.Net);t.Run(5);
                Check(t.W.Crew[1].Mode==Mode.Deck && t.Ship.Trawl.Mend.Drags==0,"stays aboard, way "+way);
            }
            // The stitch that closes the last tear is no safer than the others, and the winch still warns.
            {
                var t=new HeronTrip(2);t.Stand(1,2.5f,6);t.Stand(2,-.65f,3.55f);t.Run(2);for(int n=0;n<3;n++)Lace(t,1,n);
                t.Stand(1,.3f,1.45f);t.Run(1);var net=t.Ship.Trawl.Mend;
                Check(net.Closed==3 && net.Wanted && ShipGuide.Hint(Seen(t),0).StartsWith("Somebody is mending the net!"),"a warning after the last stitch: "+ShipGuide.Hint(Seen(t),0));
                t.Must(1,Chore.Net);Check(t.W.Crew[1].Mode==Mode.Air && net.Taken==2,"and it takes them along");
            }
            // Another net or the dredge never takes along whoever mended the one before, also when it is shot in the very tick it is fitted.
            foreach(var fit in new[]{new[]{Chore.FitTrawl},new[]{Chore.FitTrawl,Chore.FitShrimp,Chore.FitDredge}})
                foreach(int ticks in new[]{0,1})
                {
                    var t=new HeronTrip(2);t.Stand(1,.3f,1.45f);t.Stand(2,-.65f,3.55f);t.Run(2);
                    var net=t.Ship.Trawl.Mend;var at=net.Rest(1);Draw(t,1,at,at,false);Draw(t,1,at,at,true);Check(net.Holder(1)==1,"mends the ring net");
                    foreach(var job in fit)t.Must(1,job,true);
                    if(ticks>0){t.Run(ticks);Check(!net.Wanted,"nobody mends this one");}
                    t.Must(1,Chore.Net);t.Run(5);
                    Check(t.Ship.Plant.NetPhase==1 && t.W.Crew[1].Mode==Mode.Deck && net.Drags==0,$"stays aboard with {fit.Last()} after {ticks} ticks");
                }
        });
        // The hired deckhand leaves the net on the drum while somebody mends it, and shoots it soon after they stop.
        static void MendWaits()=>OnHeron(()=>
        {
            var b=new HandBoat();b.Hand.Target=MarketFish.Mackerel;var ship=b.W.Ship;var net=ship.Trawl.Mend;
            void Still(){var school=b.W.Grounds.Groups.Where(g=>g.Species==StockKind.Mackerel).OrderByDescending(g=>g.Feeding).First();b.Hull=HandBoat.Still(school.Center-Fishery.Flat(HeronShip.RingCentre));}
            b.W.Crew[0].Board(new V(-.65f,0,3.55f-HeronHull.Mid));
            for(int n=0;n<2000;n++)
            {
                if(n%50==0)Still();
                b.Keys[0]=AtNet(b.W.Crew[0],net.Rest(0),n%100<50);b.Run();
            }
            Check(ship.Plant.NetPhase==0 && b.W.Crew[0].Mode==Mode.Deck && b.Hand.Doing=="Waiting for the net to be mended","waits for the mender: "+b.Hand.Doing);
            b.Keys[0]=default;
            for(int n=0;n<1500 && ship.Plant.NetPhase==0;n++){if(n%50==0)Still();b.Run();}
            Check(ship.Plant.NetPhase==1 && b.W.Crew[0].Mode==Mode.Deck,"then shoots it: "+b.Hand.Doing);
            // Somebody who closes all three tears is as safe from it: it waits just as long after the last stitch.
            b=new HandBoat();b.Hand.Target=MarketFish.Mackerel;ship=b.W.Ship;net=ship.Trawl.Mend;
            b.W.Crew[0].Board(new V(-.65f,0,3.55f-HeronHull.Mid));
            int ran=0,since=0; // Ticks so far, and ticks between the last stitch and the net going out.
            void Go(F at,bool hold){if(ran++%50==0)Still();b.Keys[0]=AtNet(b.W.Crew[0],at,hold);b.Run();}
            for(int tear=0;tear<NetBench.Tears;tear++)
            {
                var at=net.Rest(tear);Go(at,false);Go(at,true);
                for(int n=0;n<400 && net.Laced(tear)<NetBench.Knots;n++){var way=net.Knot(tear,net.Laced(tear))-at;at+=way*Math.Min(1,.02f/way.Length());Go(at,true);}
            }
            Check(net.Closed==3 && ship.Plant.NetPhase==0,"closed all three, "+net.Closed);
            for(;since<1500 && ship.Plant.NetPhase==0;since++)Go(net.Rest(0),false);
            Check(since>=240 && ship.Plant.NetPhase==1 && b.W.Crew[0].Mode==Mode.Deck && net.Drags==0,$"shoots the whole net {since} ticks after the last stitch, {b.W.Crew[0].Mode}");
        });
    }
}
