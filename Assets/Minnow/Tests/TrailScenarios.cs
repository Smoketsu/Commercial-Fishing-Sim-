using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        // Trails for some seconds and returns the crew member. follow: they keep the lure in front of the fish. react: ticks they need to yank.
        // haul: called when something comes in.
        static Sailor Troll(ref Sailor s,Frame f,float seconds,bool follow,int react,Action<Haul> haul=null)
        {
            var c=new Command{Yaw=180,Pitch=10};
            byte was=s.MissingGrip;
            for(int t=0;t<seconds*50;t++)
            {
                if(follow)
                {
                    var fish=Trail.Fish(s)-s.Pos;
                    c.Yaw=(float)(Math.Atan2(fish.X,Deck.Ladder.Z-Trail.Far-s.Pos.Z)*180/Math.PI); // At the lure's place, 15 m behind the ladder.
                }
                bool pull=s.MissingGrip==Trail.Ready && s.SignalTicks>20 || s.MissingGrip==Trail.Dip && s.SignalTicks>=react;
                c.Pitch=pull?c.Pitch-4:Math.Min(10,c.Pitch+1);
                Motor.Step(ref s,c,f,f,sea,0);
                if(s.MissingGrip==Trail.Home && was!=Trail.Home)haul?.Invoke(Trail.Prize(s));
                was=s.MissingGrip;
            }
            return s;
        }
        static Frame Under(float speed){var f=OpenSea;return new Frame(f.Origin,f.Rotation,f.Direction(V.UnitZ)*speed,V.Zero,f.Origin);}
        static void TrailLure()=>OnBoats(()=>
        {
            var w=new Watch();for(ulong id=1;id<4;id++)w.Join(id);
            var f=Under(5);var post=Array.Find(Deck.Stations,x=>x.Kind==Fixture.Board).Point;
            for(int i=0;i<3;i++){w.Crew[i].Board(post);w.Act(i,ActionKey.Trail,f);}
            Check(w.Crew[0].Mode==Mode.Trail && w.Crew[1].Mode==Mode.Trail && w.Crew[1].Rescue==1 && w.Crew[2].Mode==Mode.Deck,"two lanes "+Deck.Boat);
            Check(Math.Abs(Trail.Lure(w.Crew[0]).X-Trail.Lure(w.Crew[1]).X)>4,"apart");
            // A good hand gets plenty, and a bit of everything. A sleepy one, or one that ignores the fish, gets next to nothing.
            int[] got=new int[4];int all=0;
            var s=Troll(ref w.Crew[0],f,600,true,15,h=>{got[(int)h]++;all++;});
            Check(all>=25 && all<=70,$"{all} catches in ten minutes on {Deck.Boat}");
            Check(got[0]>0 && got[1]>0 && got[2]>0 && s.Lift==got[0],$"mixed: {string.Join(",",got)}, {s.Lift}");
            all=0;Troll(ref w.Crew[1],f,120,true,Trail.Window+9,h=>all++);Check(all==0,"too slow a hand");
            Troll(ref w.Crew[1],f,300,false,15,h=>all++);Check(all<=4,$"{all} without leading the fish");
            // Gives the seat and the borrowed fields back.
            w.Act(0,ActionKey.Use,f);s=w.Crew[0];
            Check(s.Mode==Mode.Deck && s.Lift==0 && s.Progress==0 && s.MissingGrip==0 && s.Recovery==0 && s.Velocity==V.Zero,"back on deck");
            w.Crew[2].Board(post);w.Act(2,ActionKey.Trail,f);Check(w.Crew[2].Rescue==0 && w.Crew[2].Mode==Mode.Trail,"next one");
            Check(w.ReleaseSeat(3).Mode==Mode.Deck,"left");
        });
        static void TrailSlow()
        {
            var s=new Sailor{Id=1};s.Board(new V(-1.64f,0,-5.31f));Trail.Begin(ref s,0,Under(5));
            int n=0;Troll(ref s,Under(1),60,true,15,h=>n++);
            Check(n==0 && s.MissingGrip==Trail.Ready,"nothing behind a slow boat");
            // One flick casts, and does not count again as a yank. Looking round slowly never casts.
            var c=new Command{Yaw=180,Pitch=60};
            for(int t=0;t<100;t++){c.Pitch-=.6f;Motor.Step(ref s,c,Under(5),Under(5),sea,0);}
            Check(s.MissingGrip==Trail.Ready,"looking up is not a flick");
            for(int t=0;t<9;t++){c.Pitch-=3;Motor.Step(ref s,c,Under(5),Under(5),sea,0);}
            Check(s.MissingGrip==Trail.Out,"cast");
            for(int t=0;t<70;t++)Motor.Step(ref s,c,Under(5),Under(5),sea,0);
            Check(s.Progress==Trail.Far,"line out");
            // A yank with the fish close by scares it.
            s.Velocity.Z=2;for(int t=0;t<3;t++){c.Pitch-=3;Motor.Step(ref s,c,Under(5),Under(5),sea,0);}
            Check(s.Velocity.Z>5 && s.MissingGrip==Trail.Out,"frightened");
        }
    }
}
