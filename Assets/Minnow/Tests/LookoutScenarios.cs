using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The bird lookout: up the ladder, a flock on the chart, and down again.
    public static partial class Scenarios
    {
        static void LookoutRoof()=>OnBoats(()=>
        {
            var w=new Watch();for(ulong id=1;id<4;id++)w.Join(id);
            var f=OpenSea;
            void Climb(int i)
            {
                w.Crew[i].Board(Lookout.Foot);
                Check(!Deck.Blocked(Lookout.Foot,1.78f,0) && Deck.Supported(Lookout.Foot) && Deck.Nearby(Lookout.Foot,Mode.Deck,0)==Fixture.Roof,"ladder "+Deck.Boat);
                w.Act(i,ActionKey.Use,f);
            }
            void Wait(){for(int t=0;t<90;t++)for(int i=0;i<3;i++)Motor.Step(ref w.Crew[i],default,f,f,sea,0);}
            Climb(0);Check(w.Crew[0].Mode==Mode.Lookout,"up");
            w.Act(0,ActionKey.Use,f);Check(w.Crew[0].Mode==Mode.Lookout,"a double press does not send them down");
            Climb(1);Climb(2);
            Check(w.Crew[1].Mode==Mode.Lookout && w.Crew[2].Mode==Mode.Deck,"two seats");
            Wait();
            Check(Lookout.Up(w.Crew[0]) && Lookout.Up(w.Crew[1]) && V.Distance(w.Crew[0].Pos,w.Crew[1].Pos)>1.5f && w.Crew[0].Pos.Y==Lookout.Top,"seats "+Deck.Boat);
            w.Act(0,ActionKey.Use,f);
            Check(w.Crew[0].Mode==Mode.Deck && w.Crew[0].Pos==Lookout.Foot,"down");
            w.Act(0,ActionKey.Use,f);Check(w.Crew[0].Mode==Mode.Deck,"a double press does not send them up again");
            w.Fishing.Hold.Clock+=Lookout.Rest;w.Act(0,ActionKey.Use,f);Wait();Check(Lookout.Up(w.Crew[0]) && !Danger.InCabin(w.Crew[0].Pos),"up again, out in the weather");
            w.Act(0,ActionKey.Use,f);
            w.Act(1,ActionKey.Use,f);
            Check(w.Crew[1].Rescue==0,"the seat is not kept");
            Climb(2);Wait();Check(w.Crew[2].Rescue==0 && w.ReleaseSeat(3).Mode==Mode.Deck,"left");
            for(int seat=0;seat<2;seat++)              // Nobody walks through the finds from the sea.
            {
                var s=new Sailor();Lookout.Start(ref s,seat);
                while(!Lookout.Up(s))
                {
                    var was=s.Pos;bool walk=s.Progress>Lookout.Ladder; // Where they were, and past the ladder.
                    Lookout.Step(ref s);
                    Check(walk || Deck.Boat!=Boat.Northbound || s.Pos.Y>Lookout.Top-.01f || MathF.Abs(s.Pos.Z-Lookout.Foot.Z)<.001f,"straight up, clear of the edge of her roof");
                    Check(!walk || V.Distance(was,s.Pos)<.6f,$"no jump on the roof, {Deck.Boat} seat {seat}");
                    for(int k=0;k<SeaJunk.Keepers;k++)Check(V.Distance(s.Pos,SeaJunk.Shelf(k))>.42f,$"find {k} in the way, {Deck.Boat} seat {seat}");
                }
            }
        });
        static void LookoutBirds()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.EnableGrounds(83);
            var f=NavHull(new V(300,0,263)); // Open water of Gull Inlet.
            w.Grounds.Project(ref w.Fishing,f.Origin);
            Check(w.Fishing.SchoolCount>1,"birds about");
            for(int i=0;i<2;i++){Lookout.Start(ref w.Crew[i],i);while(!Lookout.Up(w.Crew[i]))Lookout.Step(ref w.Crew[i]);}
            void Face(int i,V at)=>w.Crew[i].Yaw=Danger.Delta(Soundings.Bearing(Fishery.Flat(at-f.World(w.Crew[i].Pos))),f.Heading);
            var first=w.Fishing.Centre(0);var second=w.Fishing.Centre(1);
            Face(0,first);
            Check(Lookout.Off(w.Crew[0],f,first)<.01f && w.SpotBirds(1,0,f,100),"seen");
            Check(w.Birds.A.Crew==1 && w.Birds.A.Found==1 && Inlet.Range(w.Birds.A.Point,first)<1,"on the chart where it is");
            Face(1,first);
            Check(w.SpotBirds(2,0,f,400) && w.Birds.A.Crew==1 && w.Birds.A.Tick==400 && w.Birds.B.Tick==0,"the same flock is not news");
            Face(1,second);
            Check(w.SpotBirds(2,1,f,500) && w.Birds.B.Crew==2 && w.Birds.B.Found==1,"another flock");
            // Nothing there: between flocks, on the way up, or on deck.
            var s=w.Crew[0];
            for(s.Yaw=0;s.Yaw<360 && Nearest(s)<20;)s.Yaw++;
            float Nearest(Sailor x){float n=999;for(int k=0;k<w.Fishing.SchoolCount;k++)n=MathF.Min(n,Lookout.Off(x,f,w.Fishing.Centre(k)));return n;}
            w.Crew[0]=s;Check(!w.SpotBirds(1,0,f,600),"empty sky");
            Face(0,first);w.Crew[0].Progress=.9f;Check(!w.SpotBirds(1,0,f,600),"on the way up");
            w.Crew[0].Board(Lookout.Foot);Check(!w.SpotBirds(1,0,f,600) && !w.SpotBirds(9,0,f,600),"on deck, or a stranger");
            Face(1,first);w.FitSquid(true);Check(!w.SpotBirds(2,0,f,600),"no gulls by night");w.FitSquid(false);
            Check(!w.SpotBirds(2,3,f,600) && !w.SpotBirds(2,1,f,600),"a flock that is not there, or elsewhere");
            Check(!w.Birds.A.Fresh(400+Lookout.Life) && w.Birds.A.Fresh(399+Lookout.Life),"fades");
            // Long after, the same flock counts again.
            Face(1,first);Check(w.SpotBirds(2,0,f,400+Lookout.Life) && w.Birds.C.Crew+w.Birds.A.Crew==w.Birds.A.Crew+2 && w.Birds.C.Found==2,"again later");
            w.Leave(2);w.Join(3);Lookout.Start(ref w.Crew[1],1);while(!Lookout.Up(w.Crew[1]))Lookout.Step(ref w.Crew[1]);
            Face(1,second);Check(w.SpotBirds(3,1,f,9000) && w.Birds.A.Tick==9000 && w.Birds.A.Found==1,"whoever takes their place counts from one");
            w.Reset();Check(w.Birds.B.Tick==0,"a new day starts empty");
        }
    }
}
