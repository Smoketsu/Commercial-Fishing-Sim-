using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Minnow.Heron;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2;
using Chore=Minnow.Heron.Job;

namespace Minnow
{
    // Scallop dredging aboard the Blue Heron: the beds, the dredge on the bottom, boulders, the pile on deck, the shucking bench and what the buyer pays.
    public static partial class Scenarios
    {
        static int FirstScallop(HeronTrip t)=>Array.FindIndex(t.W.Grounds.Groups,g=>g.Species==ScallopGround.Kind);
        // Runs a test in one region aboard the Blue Heron, and puts the game back.
        static void OnBed(RegionId place,Action test)
        {
            try{Region.Use(place);OnHeron(test);}finally{Region.Use(RegionId.GullInlet);}
        }
        // Every bed lies where the boat can tow over it: 14 to 34 m deep, and deep water before and behind it.
        static void ScallopBeds()
        {
            foreach(var place in new[]{RegionId.BellBank,RegionId.GullInlet})OnBed(place,()=>
            {
                foreach(var bed in ScallopGround.All)
                {
                    float least=99,most=0,lane=99; // Depth on the bed, and along a tow north across it, metres.
                    for(int k=-16;k<=16;k+=4)for(int n=-16;n<=16;n+=4){float d=Soundings.Depth(bed.Point+new V(k,0,n));least=Math.Min(least,d);most=Math.Max(most,d);}
                    for(int n=-90;n<=70;n+=5)lane=Math.Min(lane,Soundings.Depth(bed.Point+V.UnitZ*n));
                    float far=Inlet.Range(bed.Point,Harbor.Berth);
                    Console.WriteLine($"      {bed.Name}: {least:F0} to {most:F0} m deep, lane {lane:F0} m, {far:F0} m from the quay");
                    Check(least>=14 && most<=34,bed.Name+" is not at a depth the dredge reaches");
                    Check(lane>=9 && far>100 && far<1100,bed.Name+" is hard to tow on");
                    Check(ScallopGround.All.All(b=>b.Name==bed.Name || Inlet.Range(b.Point,bed.Point)>60),bed.Name+" lies on another bed");
                    if(place==RegionId.GullInlet)Check(ShrimpGround.All.All(g=>Inlet.Range(g.Point,bed.Point)>60),bed.Name+" lies on the shrimp mud");
                }
            });
            foreach(var place in Region.All)Check(ScallopGround.In(place.Id).Length>0==place.Fish.Contains(MarketFish.Scallop),"beds and jobs of "+place.Name);
        }
        static HeronTrip Dredging(int seed=83) // Dredge fitted and in the water, nothing caught yet.
        {
            var t=new HeronTrip(2,seed);t.Stand(1,.3f,1.45f);
            for(int n=0;n<3 && !t.Ship.Trawl.Dredging;n++)t.Must(1,t.Ship.Trawl.Next,true);
            Check(t.Ship.Trawl.Dredging && t.Ship.Trawl.On && !t.Ship.Trawl.Shrimping,"the dredge is on the winch");
            t.Must(1,Chore.Net);t.Run(420);
            return t;
        }
        // One tow north across a bed. bed: index in ScallopGround.All. side: metres east of its middle. speed: metres a second. from, far: where the boat starts and stops, metres north of that middle. The dredge is 39 m behind her.
        // When the dredge comes fast, this skipper stops the engine until it is free. Returns how often that was.
        static int TowBed(HeronTrip t,int bed,float side,float speed,float far=55,float from=10)
        {
            var middle=ScallopGround.All[bed].Point;var at=middle+new V(side,0,from);int stops=0;var trawl=t.Ship.Trawl;
            trawl.Shoot(Hull(at-V.UnitZ*HeronTrawl.Warp));
            t.W.Throttle=.4f;
            for(int n=0;at.Z<middle.Z+far;n++)
            {
                Check(n<60000,"the tow never ends");
                if(trawl.Fast){if(t.W.Throttle>0)stops++;t.W.Throttle=0;t.Hull=Hull(at);t.Run(1);continue;}
                t.W.Throttle=.4f;at.Z+=speed*Motor.Dt;t.Hull=Hull(at,speed);t.Run(1);
            }
            t.W.Throttle=0;return stops;
        }
        static void ScallopTow()
        {
            foreach(var place in new[]{RegionId.BellBank,RegionId.GullInlet})OnBed(place,()=>
            {
                for(int bed=0;bed<ScallopGround.All.Length;bed++)
                {
                    var t=Dredging();var trawl=t.Ship.Trawl;int first=FirstScallop(t),stops=TowBed(t,bed,0,1.2f);
                    Console.WriteLine($"      {ScallopGround.All[bed].Name}: {trawl.Keep} scallops and {trawl.Bag-trawl.Keep} rocks in one slow tow, {stops} boulders");
                    Check(trawl.Keep>=18 && trawl.Keep<=32,"scallops in one tow, "+trawl.Keep);
                    Check(trawl.Bag-trawl.Keep>=4 && trawl.Bag-trawl.Keep<=Rubble.Most,"rubble in one tow, "+(trawl.Bag-trawl.Keep));
                    Check(trawl.BoxCount()==(trawl.Keep+3)/4 && t.Ship.InRing==trawl.Keep,"rocks fill no boxes and are not counted as catch");
                    Check(t.Ship.SchoolRange>0,"the sounder shows the beds");
                    var seen=Seen(t).Plant.Trawl;
                    Check(seen.Dredging && seen.Keep==trawl.Keep && seen.Bag==trawl.Bag && !seen.Broke && seen.Above<=.6f==trawl.Above<=.5f,"every screen knows the dredge");
                    // Too fast lifts it off the bottom, so nothing goes in, not even a rock.
                    t=Dredging();trawl=t.Ship.Trawl;TowBed(t,bed,0,3.4f);
                    Check(trawl.Bag==0 && trawl.Above>2 && ShipGuide.Net(Seen(t)).Contains("off the bottom   Slow down"),$"a fast tow brings up {trawl.Bag}, {trawl.Above:F1} m off the bottom");
                }
            });
            // Straight along the row of beds on one ground, one pull brings about twenty boxes.
            foreach(var (place,bed) in new[]{(RegionId.BellBank,1),(RegionId.GullInlet,1)})OnBed(place,()=>
            {
                var t=Dredging();var trawl=t.Ship.Trawl;TowBed(t,bed,0,1.2f,145);
                Console.WriteLine($"      along {ScallopGround.All[bed].Name}: {trawl.Keep} scallops and {trawl.Bag-trawl.Keep} rocks in one pull, {trawl.BoxCount()} boxes");
                Check(trawl.Keep>=60 && trawl.BoxCount()>=15 && trawl.Bag<=HeronTrawl.Heap,"one pull along the row, "+trawl.Keep);
            });
            // A bed that is fished out loses its flags on every screen, and the sounder points to another.
            OnBed(RegionId.GullInlet,()=>
            {
                var t=Dredging();int all=(1<<ScallopGround.All.Length)-1;t.Hull=Hull(ScallopGround.All[0].Point);t.Run(10);
                Check(t.Ship.Trawl.Beds==all && Seen(t).Plant.Trawl.Beds==all && t.Ship.SchoolRange<15,$"every bed is marked in the morning, {t.Ship.Trawl.Beds:X}, {t.Ship.SchoolRange} m");
                TowBed(t,0,0,1.2f);t.Hull=Hull(ScallopGround.All[0].Point);t.Run(10);
                Check(t.W.Grounds.Groups[FirstScallop(t)].Available is >0 and <ScallopGround.Thin,"a few are left");
                Check(Seen(t).Plant.Trawl.Beds==(all&~1) && t.Ship.SchoolRange>25,$"the fished bed is marked no more, {t.Ship.Trawl.Beds:X}, {t.Ship.SchoolRange} m");
            });
            // The gear goes round on R, and only where there are beds. The other nets take no scallops, and the dredge nothing else.
            OnBed(RegionId.GullInlet,()=>
            {
                var t=new HeronTrip(1);var trawl=t.Ship.Trawl;t.Stand(1,.3f,1.45f);
                foreach(var job in new[]{Chore.FitTrawl,Chore.FitShrimp,Chore.FitDredge,Chore.FitRing})
                {
                    t.Must(1,job,true);
                    Check(trawl.Takes(ScallopGround.Kind)==(job==Chore.FitDredge) && trawl.Takes(StockKind.Herring)==(job is Chore.FitTrawl or Chore.FitRing),"what it catches after "+job);
                }
                Check(!trawl.On && !trawl.Dredging,"round again");
                // What a tow lifts lies on the bed no more, and scallops never move.
                int first=FirstScallop(t);var school=t.W.Grounds.Groups[first];var was=school.Sample(3,0).Point;t.Run(3000);
                Check(school.Sample(3,t.W.Grounds.Tick).Point==was && school.Center==ScallopGround.All[0].Point,"scallops stay where they lie");
            });
            OnBed(RegionId.WhiteShelf,()=>
            {
                var t=new HeronTrip(1);t.Stand(1,.3f,1.45f);t.Must(1,Chore.FitTrawl,true);
                Check(t.Ship.Trawl.Next==Chore.FitRing && FirstScallop(t)<0,"no dredge without beds");
            });
        }
        // A boulder stops the dredge and the boat with it. The forces are those of Vessel.Drive on a straight line.
        static void ScallopBoulder()=>OnBed(RegionId.BellBank,()=>
        {
            const int bed=1;
            // Starts south of a boulder with some scallops in the dredge. throttle: engine all the way through. slack: the skipper stops the engine when it holds.
            (float most,float least,int ticks) Ram(HeronTrip t,float throttle,bool slack)
            {
                var trawl=t.Ship.Trawl;var rock=ScallopGround.All[bed].Boulder(1);var at=rock-V.UnitZ*25;float v=1.5f; // v: metres a second.
                trawl.Shoot(Hull(at-V.UnitZ*HeronTrawl.Warp));
                float most=0,least=9;int ticks=0; // Furthest the wire was stretched, slowest she was, and ticks held.
                for(int n=0;n<6000;n++)
                {
                    float push=slack && trawl.Fast?0:throttle;t.W.Throttle=push;
                    v+=(HeronHull.Thrust*push/HeronHull.DryKg+Hydro.Drag(v)*HeronHull.DragScale-v*MathF.Abs(v)*HeronHull.NetDrag+trawl.Hold.Z/HeronHull.DryKg)*Motor.Dt;
                    at.Z+=v*Motor.Dt;t.Hull=Hull(at,v);t.Run(1);
                    if(trawl.Fast)
                    {
                        if(ticks++==0)Check(trawl.Keep>0 && ShipGuide.Net(Seen(t)).StartsWith("Fast on a boulder"),"the screen says what holds her");
                        most=Math.Max(most,(trawl.Mouth-Fishery.Flat(t.Hull.World(HeronTrawl.Stern))).Length()-HeronTrawl.Warp);least=Math.Min(least,v);
                    }
                    else if(ticks>0)return (most,least,ticks);
                }
                throw new Exception($"never let go, fast {trawl.Fast}, {ticks} ticks");
            }
            var t=Dredging();var trawl=t.Ship.Trawl;int first=FirstScallop(t);
            var (stretch,slow,held)=Ram(t,.45f,true);
            Console.WriteLine($"      engine stopped: free after {held*Motor.Dt:F1} s, wire stretched {stretch:F1} m, slowest {slow:F1} m/s");
            Check(!trawl.Fast && !trawl.Broke && trawl.Keep>0 && held<100,"slacking off frees it and keeps the catch");
            // The same boulder is behind it now.
            var from=t.Hull.Origin;for(int n=0;n<500;n++){t.W.Throttle=.4f;t.Hull=Hull(from+V.UnitZ*(n*.02f),1);t.Run(1);Check(!trawl.Fast,"it holds twice");}
            // Past the next one and back to the first: that one has had its turn on this tow.
            var others=ScallopGround.All[bed];
            void Over(V to,bool holds) // Turns round the dredge, tows it straight over that place, and slacks off for whatever holds it.
            {
                var way=Fishery.Flat(to)-trawl.Mouth;bool fast=false;V at=trawl.Mouth+V.Normalize(way)*HeronTrawl.Warp;at.Y=t.Hull.Origin.Y;
                for(float gone=0;gone<way.Length()+8;)
                {
                    fast|=trawl.Fast;t.W.Throttle=trawl.Fast?0:.4f;
                    if(!trawl.Fast){at+=V.Normalize(way)*.024f;gone+=.024f;}
                    t.Hull=Hull(at,trawl.Fast?0:1.2f);t.Run(1);
                }
                Check(fast==holds,$"held {fast}, expected {holds}");
            }
            Over(others.Boulder(2),true);Over(others.Boulder(1),false);
            V[] Lie(HeronTrip x)=>x.W.Grounds.Groups.Where(g=>g!=null && g.Species==ScallopGround.Kind).SelectMany(g=>Enumerable.Range(0,g.Capacity).Select(i=>g.Sample(i,x.W.Grounds.Tick).Point)).ToArray(); // Where every scallop lies.
            t=Dredging();trawl=t.Ship.Trawl;var lay=Lie(t);int free=t.W.Grounds.Groups.Sum(g=>g==null?0:Count32(g.Free));
            (stretch,slow,held)=Ram(t,.45f,false);
            Console.WriteLine($"      pulled on: broke after {held*Motor.Dt:F1} s, wire stretched {stretch:F1} m, slowest {slow:F1} m/s");
            Check(slow<.4f && stretch<5,$"the boat is stopped, {slow:F1} m/s and {stretch:F1} m");
            Check(trawl.Broke && trawl.Bag==0 && held>=200 && held<500,"the weak link parts");
            Check(t.W.Grounds.Groups.Sum(g=>g==null?0:Count32(g.Free))==free,"the scallops lie on the bed again");
            Check(lay.SequenceEqual(Lie(t)),"each where it lay before");
            Check(ShipGuide.Net(Seen(t)).StartsWith("Weak link broke"),"the screen says so");
            t.Hull=Hull(t.Hull.Origin);t.W.Throttle=0;t.Must(1,Chore.Net);t.Run(720);
            Check(t.Ship.Plant.NetPhase==0 && !trawl.Landed && !trawl.Broke,"hauled empty and mended");
            t.Must(1,Chore.Net);t.Run(420);TowBed(t,bed,0,1.2f);Check(trawl.Keep>0,"and it fishes again");
            // The winch lifts it off a boulder too.
            t=Dredging();trawl=t.Ship.Trawl;var rock=ScallopGround.All[bed].Boulder(1);var spot=rock-V.UnitZ*25;trawl.Shoot(Hull(spot-V.UnitZ*HeronTrawl.Warp));
            for(int n=0;n<6000 && !trawl.Fast;n++){spot.Z+=1.2f*Motor.Dt;t.W.Throttle=.4f;t.Hull=Hull(spot,1.2f);t.Run(1);}
            Check(trawl.Fast,"fast again");t.Hull=Hull(spot);t.Must(1,Chore.Net);t.Run(2);Check(!trawl.Fast && trawl.Hold==V.Zero,"the winch lifts it off");
        });
        static int Count32(uint bits){int n=0;for(;bits!=0;bits&=bits-1)n++;return n;} // Bits that are set. Unity has no BitOperations.

        // The dredge swings in a swell, and the pile is sorted by hand and with a pusher.
        static void ScallopDeck()=>OnBed(RegionId.BellBank,()=>
        {
            // Hauls a dredge with something in it. roll: degrees each way in 5.5 seconds. Returns the furthest it swung.
            float Haul(HeronTrip t,float roll,Action each=null)
            {
                float most=0;var at=t.Hull.Origin;t.Stand(1,.3f,1.45f);t.Hull=Hull(at);t.Must(1,Chore.Net);
                for(int n=0;n<720;n++)
                {
                    t.Hull=Hull(at,0,roll*MathF.Sin(n*Motor.Dt*2*MathF.PI/5.5f));t.Run(1);each?.Invoke();
                    most=Math.Max(most,MathF.Abs(t.Ship.Trawl.Sway));
                }
                t.Hull=Hull(at);return most;
            }
            var t=Dredging();TowBed(t,0,0,1.2f);var trawl=t.Ship.Trawl;t.Stand(2,2.6f,5);
            Check(Haul(t,.5f)<.2f && trawl.Landed,"it comes in quietly on a calm day");
            // One line says whether there are scallops in it: on the way down not yet, then through the tow, the haul and on deck, and only rock as only rock.
            {
                string Line(HeronTrip x,int gained=0)=>ShipGuide.Catch(Seen(x),gained); // As a guest reads it.
                var one=Dredging();var full=one.Ship.Trawl;
                Check(Line(one)=="Nothing in the dredge yet",Line(one));
                TowBed(one,0,28,1.2f);Check(full.Keep==0 && full.Bag>0 && Line(one)=="Only rock in the dredge",$"{full.Keep}: {Line(one)}");
                TowBed(one,0,0,1.2f);string words="Scallops in the dredge   "+Prices.Count(MarketFish.Scallop,full.Keep);
                Check(full.Keep>0 && Line(one)==words && Line(one,2)==words+"   +80",Line(one,2));
                one.Stand(2,2.6f,5);int told=0;Haul(one,0,()=>told+=Line(one)==words?1:0);
                Check(told==720 && full.Landed,"the line stays while it is hauled and on deck, "+told);
                one.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);one.Must(1,Chore.Untie);one.Run(300);Check(Line(one)==null,"and goes with the catch");
            }
            // In a swell it knocks over whoever stands beside its path. Clear of it, nobody falls.
            foreach(bool close in new[]{false,true})
            {
                t=Dredging();trawl=t.Ship.Trawl;TowBed(t,0,0,1.2f);t.Stand(2,close?1.9f:2.6f,close?1.2f:3.2f);bool fell=false;float far=0;
                float swung=Haul(t,9,()=>{fell|=t.W.Crew[1].Mode!=Mode.Deck;far=Math.Max(far,MathF.Abs(Seen(t).Plant.Trawl.Sway-trawl.Sway));});
                Console.WriteLine($"      9 degrees of roll: it swings {swung:F1} m, the mate {(fell?"falls":"stands")}");
                Check(swung>.4f && far<.006f && fell==close && trawl.Landed==!close,$"swung {swung}, close {close}, fell {fell}, seen {far} off");
            }

            // The pile. Everything that came up lies on deck, and the packet shows each piece as the host knows it.
            t=Dredging();trawl=t.Ship.Trawl;for(int s=0;s<3;s++)TowBed(t,0,s*8-8,1.2f);
            int keep=trawl.Keep,all=trawl.Bag;t.Stand(2,2.6f,5);Haul(t,0);t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);t.Run(1);
            Check(ShipGuide.Hint(Seen(t),0).StartsWith($"E  Dump the dredge   /   {Prices.Count(MarketFish.Scallop,keep)} scallops"),ShipGuide.Hint(Seen(t),0));
            t.Must(1,Chore.Untie);t.Run(300);
            Check(!trawl.Landed && trawl.Loose.Count(f=>f.Kind==Rubble.Kind)==all-keep,"every rock lies on deck");
            var there=Seen(t).Plant.Trawl.Loose;
            Check(there.Select(f=>(f.Slot,f.Kind,f.Mark)).SequenceEqual(trawl.Loose.Select(f=>(f.Slot,f.Kind,f.Mark))),"and on every screen");
            // A pusher sweeps the pile to starboard: scallops drop through the bars of the hatch on the way, and the rocks go out of the port.
            int rocks=trawl.Loose.Count(f=>f.Kind==Rubble.Kind),before=t.Ship.Aboard,seq=0;
            t.Stand(1,2.75f,7);t.Must(1,Chore.TakePusher);
            for(int lane=0;lane<5;lane++)
            {
                t.Stand(1,-.45f,2.7f+.5f*lane);
                for(int n=0;n<160;n++){t.Inputs[0]=new Command{Seq=++seq,Yaw=90,Z=n>30?1:0,Keys=n>30?Buttons.Reel:0};t.Run(1);}
            }
            t.Inputs[0]=default;int left=trawl.Loose.Count(f=>f.Kind==Rubble.Kind);
            Console.WriteLine($"      five sweeps to starboard push {rocks-left} of {rocks} rocks out of the port");
            Check(left<rocks/2 && t.Ship.Aboard==before,"rocks go over the side and scallops do not");
            // Rolling moves rocks across the hatch and past the port, but none leaves by itself.
            var still=t.Hull.Origin;for(int n=0;n<3000;n++){t.Hull=Hull(still,0,10*MathF.Sin(n*.02f));t.Run(1);}
            t.Hull=Hull(still);Check(trawl.Loose.Count(f=>f.Kind==Rubble.Kind)==left,"rocks lost by themselves");
            // By hand: a rock goes over the side, a scallop into the hatch.
            t.Ship.Drop(0);t.W.Crew[0].Hands=HandPose.Idle;
            foreach(var kind in new[]{Rubble.Kind,ScallopGround.Kind})
            {
                bool Reach(DeckFish f) // Stands beside this one, where R takes it and no other.
                {
                    for(int k=0;k<16;k++)
                    {
                        var p=new V(f.At.X+(k<8?.3f:.55f)*MathF.Cos(k*.785f),0,f.At.Y+(k<8?.3f:.55f)*MathF.Sin(k*.785f)-HeronHull.Mid);
                        if(!Deck.Supported(p) || Deck.Blocked(p,1.78f,0) || trawl.Nearest(p+V.UnitZ*HeronHull.Mid)!=f.Slot)continue;
                        t.W.Crew[0].Board(p);t.Run(1);return trawl.Nearest(p+V.UnitZ*HeronHull.Mid)==f.Slot;
                    }
                    return false;
                }
                var mine=trawl.Loose.Where(f=>f.Kind==kind).ToArray();Check(mine.Length>0,"none left of "+kind);
                Check(mine.Any(Reach),"nobody can reach a "+kind);int lying=trawl.Loose.Count(f=>f.Kind==kind);
                Check(ShipGuide.Hint(Seen(t),0).Contains(kind==Rubble.Kind?" over the side":"R  Throw scallop in the hatch"),ShipGuide.Hint(Seen(t),0));
                t.Must(1,Chore.Toss,true);t.Run(80);
                Check(trawl.Loose.Count(f=>f.Kind==kind)==lying-1 && t.Ship.Aboard==before,"one thrown, and no box gained or lost");
            }
            Check(t.Ship.Plant.Raw<=before,"rocks fill no boxes");
            // Dirty hauls on top of each other stay within what the deck and the packet can hold.
            t=Dredging();trawl=t.Ship.Trawl;t.Stand(2,2.6f,5);int most=0,hauls=0;
            for(int haul=0;haul<4 && !trawl.Stuffed;haul++,hauls++)
            {
                if(haul>0){t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);t.Run(420);}
                for(int s=0;s<4;s++)TowBed(t,haul%4,s*7-10,1.2f);
                Haul(t,0);if(trawl.Landed){t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);t.Must(1,Chore.Untie);}
                for(int n=0;n<300;n++){t.Run(1);most=Math.Max(most,ShipPacket.Write(t.Ship,1).Length);}
                t.Stand(2,2.6f,5);
            }
            Check(hauls>1 && trawl.Loose.Count>=50 && trawl.Loose.Count<=HeronTrawl.Heap && most<2048,$"{trawl.Loose.Count} pieces on deck, packet of {most} bytes");
            Check(trawl.Loose.Any(f=>f.Kind==Rubble.Kind && Rubble.Look(f.Mark)>=RubbleLook.Boot) || Enumerable.Range(0,600).Any(n=>Rubble.Look(Rubble.Piece(n))>=RubbleLook.Boot),"now and then something that nobody ordered");
            Console.WriteLine($"      {hauls} hauls and nobody clears up: {trawl.Loose.Count} pieces on deck, packet up to {most} bytes");
        });

        // Rock that nobody cleared away takes the room of what the next net brings, whichever net that is.
        static void ScallopLeftRock()=>OnBed(RegionId.GullInlet,()=>
        {
            foreach(var (shrimp,dredges) in new[]{(false,8),(true,8),(false,1)}) // shrimp: that net comes next, not the trawl. dredges: hauls of rock before it.
            {
                var t=Dredging();var trawl=t.Ship.Trawl;int most=0; // most: size of the largest packet, bytes.
                void Aboard() // Hauls, empties the net on deck and waits until everything lies still.
                {
                    var at=t.Hull.Origin;t.Hull=Hull(at);t.Stand(2,2.6f,5);t.Stand(1,.3f,1.45f);t.Run(1);t.Must(1,Chore.Net);t.Run(720);
                    if(trawl.Landed){t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);t.Must(1,Chore.Untie);}
                    for(int n=0;n<300;n++)
                    {
                        t.Run(1);var packet=ShipPacket.Write(t.Ship,1);most=Math.Max(most,packet.Length);
                        Check(new ShipPacket().Read(packet),$"guests lose the deck, packet of {packet.Length} bytes");
                    }
                    t.Stand(1,.3f,1.45f);
                }
                void Tow(){if(shrimp)TowMud(t,FirstShrimp(t),null);else for(int s=1;s<9;s++)TowPast(t,s,1.5f);}
                // Puts the next gear on the winch. R throws a rock at the feet first, so player 1 stands at the winch where none lies, or else throws away those in reach.
                void Fit()
                {
                    for(float x=-1.4f;x<.6f;x+=.1f)
                    {
                        var p=new V(x,0,1.45f-HeronHull.Mid);p.Y=Deck.Floor(p);if(Deck.Blocked(p,1.78f,0))continue;
                        t.Stand(1,x,1.45f);t.Run(1);if(t.Ship.Plant.Context(t.W.Find(1),true)==trawl.Next)break;
                    }
                    for(int n=0;n<HeronTrawl.Heap && t.Ship.Plant.Context(t.W.Find(1),true)==Chore.Toss;n++){t.Must(1,Chore.Toss,true);t.Run(80);}
                    t.Must(1,trawl.Next,true);t.Stand(1,.3f,1.45f);
                }
                // Dredges from beside the beds, where there is only rock.
                for(int haul=0;haul<dredges;haul++)
                {
                    if(haul>0){t.Must(1,Chore.Net);t.Run(420);}
                    for(int s=0;s<2;s++)TowBed(t,haul,25+s*8,1.2f);
                    Aboard();
                }
                int rocks=trawl.Loose.Count(f=>f.Kind==Rubble.Kind);
                Check(rocks>=10*dredges && trawl.Loose.Count<=HeronTrawl.Heap,$"{rocks} rocks of {trawl.Loose.Count} pieces");
                while(shrimp?!trawl.Shrimping:!trawl.On || trawl.Dredging)Fit();
                t.Must(1,Chore.Net);t.Run(420);Tow();int first=trawl.Bag;
                Check(first+trawl.Loose.Count<=HeronTrawl.Heap && first>0==trawl.Loose.Count<HeronTrawl.Heap,$"{first} more on top of {trawl.Loose.Count}");
                if(trawl.Stuffed)Check(ShipGuide.Net(Seen(t)).EndsWith("Clear the deck first"),"the screen says why nothing more comes in: "+ShipGuide.Net(Seen(t)));
                Aboard();
                Check(!trawl.Landed && trawl.Loose.Count<=HeronTrawl.Heap && most<2048,$"{trawl.Loose.Count} pieces on deck, packet of {most} bytes");
                int kept=trawl.Loose.Count(f=>f.Kind==ScallopGround.Kind),rest=trawl.Loose.Count(f=>f.Kind==Rubble.Kind);string pile=ShipGuide.Pile(trawl); // Scallops and rocks there now, and what the screen says.
                Check(pile.EndsWith(rest+" rocks on deck") && pile.Contains(" scallops")==kept>0 && pile.Contains(shrimp?" shrimp":" fish")==trawl.Loose.Count>kept+rest,"each kind by its own name: "+pile);
                if(trawl.Loose.Count==HeronTrawl.Heap && !shrimp) // The ring net drops its fish on deck too, so it brings no more than there are free places.
                {
                    while(trawl.On)Fit();
                    int herring=Array.FindIndex(t.W.Grounds.Groups,g=>g.Species==StockKind.Herring),free=HeronTrawl.Heap-trawl.Loose.Count; // free: places that Fit made.
                    t.Park(herring);t.Must(1,Chore.Net);t.Run(210);t.Park(herring);t.Must(1,Chore.Net);t.Run(520);
                    int came=trawl.Loose.Count(f=>f.Kind==StockKind.Herring);Check(free<16 && came==free,$"{came} herring for {free} free places");
                }
                Console.WriteLine($"      {pile}. {rocks} rocks left on deck, then the {(shrimp?"shrimp net":"trawl")} takes {first}: {trawl.Loose.Count} pieces, packet up to {most} bytes");
            }
        });

        // Shucks everything in boxes with mouse and button alone, as a careful player does. who: seat. Returns seconds.
        static float Shuck(HeronTrip t,int who=0)
        {
            t.Stand((ulong)who+1,-1.4f,5.17f);var table=t.Ship.Trawl.Shuck;var feet=t.W.Crew[who].Pos+V.UnitZ*HeronHull.Mid;
            int ticks=0,beat=0,was=-2;
            for(;t.Ship.Plant.Raw>0;ticks++)
            {
                Check(ticks<60000,"the shells are never done");
                int k=table.Held(who),now=k<0?-1:table.Shells[k].Stage;
                if(now!=was){was=now;beat=0;}
                beat++;
                if(k<0)k=Array.FindIndex(table.Shells,s=>s.On && s.Seat<0);
                // Reach for it for 20 ticks. Then to and fro at .6 metres a second, or a flick at 2.
                float along=now<0?0:now==Shell.Slit?beat*.04f:.12f*MathF.Sin(beat*.1f);
                t.Inputs[who]=LookAt(feet,(k<0?new F(-2.35f,5):table.Shells[k].At)+new F(0,along),ticks+1,now>=0 || beat%40>=20);
                t.Run(1);
            }
            t.Inputs[who]=default;return ticks*Motor.Dt;
        }
        static void ScallopShucking()=>OnBed(RegionId.BellBank,()=>
        {
            var t=new HeronTrip(3);var table=t.Ship.Trawl.Shuck;t.Stand(1,-1.4f,5.17f);t.Stand(2,-1.4f,4.6f);
            var feet=t.W.Crew[0].Pos+V.UnitZ*HeronHull.Mid;int seq=0;
            void Look(F at,bool down,int ticks=1){for(;ticks>0;ticks--){t.Inputs[0]=LookAt(feet,at,++seq,down);t.Run(1);}}
            // Slides the hand by from to to in steps of pace metres a second, with the button down.
            void Slide(F from,F to,float pace){int n=(int)MathF.Ceiling((to-from).Length()/(pace*Motor.Dt));for(int i=1;i<=n;i++)Look(F.Lerp(from,to,(float)i/n),true);}
            void Take(int k){Look(table.Shells[k].At,false,10);Look(table.Shells[k].At,true,2);}
            table.Load(4);var mid=table.Shells[0].At;var side=new F(0,.3f);
            Take(0);Check(table.Held(0)==0 && Seen(t).Plant.Trawl.Shuck.Held(0)==0,"the knife is in, on every screen");
            // Too fast while it is shut: into the glove, and the shell stays shut.
            Slide(mid,mid+side,2.5f);Check(table.Hurt(0) && table.Shells[0].Stage==Shell.Shut && table.Held(0)<0,"a cut glove");
            Check(ShipGuide.Hint(Seen(t),0).StartsWith("Cut your glove"),ShipGuide.Hint(Seen(t),0));Look(mid,false,80);
            Take(0);Slide(mid,mid+side,.6f);Check(table.Shells[0].Stage==Shell.Slit && !table.Hurt(0),"a slow slide cuts it");
            Look(mid+side,true,60);Check(table.Shells[0].Stage==Shell.Slit,"it opens only with a flick");
            // A slow screen sends a whole turn at once. drawn: milliseconds its frames took so far.
            ushort drawn=0;void Jump(F at,int frame){var cmd=LookAt(feet,at,++seq,true);cmd.Drawn=drawn+=(ushort)frame;t.Inputs[0]=cmd;t.Run(1);for(int n=0;n<15;n++){cmd.Seq=++seq;cmd.Drawn=drawn;t.Inputs[0]=cmd;t.Run(1);}}
            Jump(mid+side*3,20);Check(table.Shells[0].Stage==Shell.Slit && table.Held(0)<0,"too wide a flick opens nothing");
            Take(0);Slide(mid,mid+side,2.5f);Check(table.Shells[0].Stage==Shell.Open,"flicked open");
            // Too fast under the meat tears it. The second time it is gone.
            Take(0);Check(table.Held(0)==0,"the knife under the meat");Slide(mid,mid+side,2.5f);Check(table.Shells[0].On && table.Shells[0].Torn && !table.Hurt(0),"torn");
            Take(0);Check(ShipGuide.Hint(Seen(t),0).StartsWith("Meat is torn"),ShipGuide.Hint(Seen(t),0));
            Slide(mid,mid+side,.6f);Check(!table.Shells[0].On && table.Lost==0,"scooped out in one piece after all");
            mid=table.Shells[1].At;Take(1);Jump(mid+new F(0,.24f),300);Check(table.Shells[1].Stage==Shell.Slit,"24 cm in one frame of .3 s cut it, though "+table.Shells[1].Cut);
            Slide(mid+new F(0,.24f),mid+side,.6f);Slide(mid+side,mid+side*2,2.5f);
            for(int n=0;n<2;n++){Take(1);Slide(mid,mid+side,2.5f);Look(mid,false,20);}
            Check(!table.Shells[1].On && table.Lost==2,"cut to pieces");
            // Sweeping across with the button down takes nothing, and nobody can take the shell another person has.
            Look(table.Shells[2].At+new F(-.4f,0),false,10);Look(table.Shells[2].At+new F(-.4f,0),true);Slide(table.Shells[2].At+new F(-.4f,0),table.Shells[2].At,.6f);
            Check(table.Held(0)<0,"each shell is a new press");
            var mate=t.W.Crew[1].Pos+V.UnitZ*HeronHull.Mid;Take(2);
            for(int n=0;n<20;n++){t.Inputs[1]=LookAt(mate,table.Shells[2].At,n+1,n>10);Look(table.Shells[2].At,true);}
            Check(table.Held(0)==2 && table.Held(1)<0,"one knife in each shell");
            for(int n=0;n<20;n++){t.Inputs[1]=LookAt(mate,table.Shells[3].At,n+30,n>10);Look(table.Shells[2].At,true);}
            Check(table.Held(0)==2 && table.Held(1)==3 && Seen(t).Plant.Trawl.Shuck.Held(1)==3,"two people, two shells");
            // Whoever walks away or leaves lets go.
            t.W.Leave(2);t.Run(1);Check(table.Held(1)<0,"the mate has left");t.Stand(1,2.6f,5);t.Run(1);Check(table.Held(0)<0,"away from the table");
        });

        // A whole trip for two: tows, dumped, sorted by hand, shucked, iced and stowed. commit: puts each box in a company's books. Returns the scallops sold.
        static int LandScallops(HeronTrip t,int beds,Func<CargoItem[],bool> commit)
        {
            var trawl=t.Ship.Trawl;var plant=t.Ship.Plant;
            for(int bed=0;bed<beds && !t.Ship.Full;bed++)for(int s=0;s<3 && !trawl.Stuffed;s++)TowBed(t,bed,s*8-8,1.2f);
            int keep=trawl.Keep,before=t.W.Grounds.Captured;
            t.Hull=Hull(t.Hull.Origin);t.Stand(1,.3f,1.45f);t.Stand(2,2.6f,5);t.Run(1);t.Must(1,Chore.Net);t.Run(720);
            Check(trawl.Landed && t.W.Grounds.Captured==before+keep,"dredge on deck");
            float clear=ClearDeck(t,2,false,out int most);int boxes=plant.Raw;
            Check(Raw(t.Ship)==keep && !t.Do(1,Chore.Sort) && plant.Sorted==0,"all in boxes, and a key press shucks none of them");
            float[] meat=null;t.Each=()=>{if(meat==null && plant.Sorted==1 && plant.Raw>0)meat=trawl.Benches[1].Fish.Select(m=>m.Scale).ToArray();}; // The sizes on the bench when the first box is done and the second lies on the table.
            float seconds=Shuck(t);t.Each=null;
            Console.WriteLine($"      {keep} scallops in {boxes} boxes, pile cleared by hand in {clear:F0} s, shucked in {seconds:F0} s, packet up to {most} bytes");
            Check(plant.Sorted==boxes,"every box is shucked");
            Check(meat!=null && meat.SequenceEqual(trawl.Benches[1].Fish.Select(m=>m.Scale)),"its meat lies on the bench while the next box is shucked, and stays the same");
            t.Stand(1,-1.3f,6.67f);t.Run(1);Check(ShipGuide.Hint(Seen(t),0).StartsWith("E  Bag the meat"),"bagged at the next bench: "+ShipGuide.Hint(Seen(t),0));
            for(int n=0;n<boxes;n++)
            {
                t.Stand(1,-1.3f,6.67f);t.Must(1,Chore.Cut);t.Bench(1,2);t.Must(1,Chore.Pack);
                t.Lower(1);t.Shelve(2,1+n/8*2);
            }
            t.Latch(2);
            t.Run(60);Check(t.Ship.Stow(commit) && t.Ship.Booked==boxes,"every box is booked");
            Console.WriteLine($"      all stowed after {t.W.Fishing.Hold.Clock/3000f:F1} min");
            return keep;
        }
        static void ScallopTrip()
        {
            foreach(var place in new[]{RegionId.BellBank,RegionId.GullInlet})OnBed(place,()=>
            {
                var t=Dredging();var hold=new CommercialHold(1,CommercialHold.Racks); // The company's own strict hold.
                int sold=LandScallops(t,2,box=>hold.Transfer(1,hold.Revision,t.W.Fishing.Hold.Clock,0,box));
                Check(hold.Aboard==sold && hold.Items.All(p=>p.Kind==MarketFish.Scallop && p.Fresh(Prices.Now)==FishMark.Worth(4800,p.Size,3)),"all of it is sold as scallops, "+hold.Aboard);
                // A box from which two were cut to pieces goes on with the other two, and an empty one does not go on at all.
                foreach(int lost in new[]{2,4})
                {
                    t=Dredging();TowBed(t,0,0,1.2f);var trawl=t.Ship.Trawl;t.Hull=Hull(t.Hull.Origin);t.Stand(1,.3f,1.45f);t.Stand(2,2.6f,5);t.Must(1,Chore.Net);t.Run(720);
                    ClearDeck(t,2,false,out _);int raw=t.Ship.Plant.Raw,aboard=Raw(t.Ship);t.Stand(1,2.6f,5);t.Run(1);
                    var shells=trawl.Shuck.Shells;for(int k=0;k<4;k++){shells[k].On=k<lost;shells[k].Stage=Shell.Open;shells[k].Torn=true;}
                    t.Stand(1,-1.4f,5.17f);var feet=t.W.Crew[0].Pos+V.UnitZ*HeronHull.Mid;int seq=0;
                    for(int n=0;n<4000 && trawl.Shuck.Left>0;n++)
                    {
                        int k=trawl.Shuck.Held(0)>=0?trawl.Shuck.Held(0):Array.FindIndex(shells,s=>s.On);
                        t.Inputs[0]=LookAt(feet,shells[k].At+new F(0,trawl.Shuck.Held(0)>=0?n%8*.05f:0),++seq,trawl.Shuck.Held(0)>=0 || n%40>20);t.Run(1);
                    }
                    t.Inputs[0]=default;t.Run(40);
                    Check(t.Ship.Plant.Raw==raw-1 && t.Ship.Plant.Sorted==(lost<4?1:0) && Raw(t.Ship)==aboard-4,$"{lost} lost: {t.Ship.Plant.Raw} raw, {t.Ship.Plant.Sorted} sorted");
                }
                // Only a company with the Blue Heron is asked for them, and only where the beds are.
                var offers=Enumerable.Range(0,300).SelectMany(n=>Contracts.Offers(new Guid(n,1,2,new byte[8]),4,4,600,x=>x==Installation.Heron)).ToArray();
                Check(offers.Any(o=>o.Fish==MarketFish.Scallop) && offers.All(o=>o.Fish!=MarketFish.Scallop || ScallopGround.In(o.Region).Length>0),"offered where the beds are");
                Check(!Enumerable.Range(0,300).SelectMany(n=>Contracts.Offers(new Guid(n,1,2,new byte[8]),2,4,0,x=>x==Installation.Net)).Any(o=>o.Fish==MarketFish.Scallop),"not to Tin Minnow");
                // Damaged packets with shells on the table are refused or read, and never throw.
                t.Ship.Trawl.Shuck.Load(4);byte[] data=ShipPacket.Write(t.Ship,2);
                for(int n=0;n<data.Length;n++)Check(!new ShipPacket().Read(data.Take(n).ToArray()),"cut at "+n);
                for(int n=15;n<120 && n<data.Length;n++)foreach(byte wrong in new byte[]{255,127,7}){var bad=(byte[])data.Clone();bad[n]=wrong;new ShipPacket().Read(bad);}
            });
        }
    }
}
