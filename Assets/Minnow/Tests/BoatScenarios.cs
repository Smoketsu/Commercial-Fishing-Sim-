using System;
using V=System.Numerics.Vector3;
namespace Minnow
{
    public static partial class Scenarios
    {
        static void SixRails()
        {
            for(int load=-1;load<=1;load++)
            {
                var w=new Watch{Cargo=load};
                for(int i=0;i<6;i++)
                {
                    V feet=Deck.Casting(i);
                    w.Join((ulong)(i+1));
                    w.Crew[i].Board(feet);
                    Check(!Deck.Blocked(feet,1.96f,load),"Blocked rail "+i);
                    Check(!Deck.Blocked(Deck.Pad(i),Tote.HalfHeight*2,load,Tote.Radius),"Blocked stow mark "+i);
                    for(int j=0;j<i;j++)
                        Check(V.Distance(feet,Deck.Casting(j))>.8f,"Crowded rails");
                    for(int preset=0;preset<3;preset++)
                    {
                        V eye=feet+V.UnitY*Deck.Eye(preset);
                        Check(V.Distance(eye,Deck.Socket(i))<1,"Socket out of reach");
                        for(int k=0;k<=10;k++)
                            Check(!Deck.Blocked(V.Lerp(eye,Deck.Socket(i),k*.1f),.01f,load,.01f),"Socket blocked");
                    }
                }
                var commands=new Command[6];
                for(int t=1;t<=500;t++) w.Tick(commands,Pose(t-1),Pose(t),sea);
                for(int i=0;i<6;i++) Check(w.Crew[i].Pos==Deck.Casting(i),"Crew drift");
            }
        }

        // Drive the real fixed-step motor between waypoints on a pitching deck.
        // Visit every rail and both sides of the console without teleporting or jumping.
        static void TwoCrewCircuit()
        {
            for(int load=-1;load<=1;load++)
            {
                var w=new Watch{Cargo=load};w.Join(1);w.Join(2);
                var keys=new Command[6];
                int t=0;
                void WalkTo(int i,V point)
                {
                    for(int k=0;k<180;k++)
                    {
                        V diff=point-w.Crew[i].Pos;
                        if(diff.Length()<.005f) return;
                        V move=diff/(3.35f*Motor.Dt);
                        if(move.LengthSquared()>1) move=V.Normalize(move);
                        keys[i]=new Command{X=move.X,Z=move.Z};
                        w.Tick(keys,Pose(t),Pose(t+1),sea);
                        keys[i]=default;
                        t++;
                        Check(w.Crew[i].Mode==Mode.Deck,"Lost footing");
                    }
                    throw new Exception($"Route blocked {w.Crew[i].Pos} -> {point} load {load}");
                }
                void Use(int i,Fixture kind)
                {
                    Check(Deck.Nearby(w.Crew[i].Pos,w.Crew[i].Mode,load)==kind,"Wrong station "+kind);
                    w.Act(i,Watch.UseKey(kind,w.HatchOpen,w.IceOpen),Pose(t));
                }
                WalkTo(0,V.Zero);
                WalkTo(0,Deck.Pilot);Use(0,Fixture.Helm);
                WalkTo(1,V.Zero);WalkTo(1,new V(0,0,1.55f));
                WalkTo(1,new V(-.81f,0,1.55f));Use(1,Fixture.Lamp);
                WalkTo(1,new V(-.81f,0,2.84f));Use(1,Fixture.Chart);
                Check(w.Pilot==1 && !w.Lamp,"Mate displaced pilot");
                WalkTo(1,new V(-.81f,0,1.55f));WalkTo(1,new V(0,0,1.55f));
                WalkTo(1,V.Zero);
                WalkTo(1,new V(-.81f,0,-.35f));Use(1,Fixture.Ice);
                for(int n=0;n<6;n++)
                {
                    V point=Deck.Casting(n);
                    WalkTo(1,new V(0,0,w.Crew[1].Pos.Z));
                    WalkTo(1,new V(0,0,point.Z));
                    WalkTo(1,point);
                }
                Use(1,Fixture.Ring);
                Check(w.Line.User==2,"Missing ring");
                w.Act(1,ActionKey.Drop,Pose(t));
                WalkTo(1,Deck.Landing);WalkTo(1,Deck.Hatch);Use(1,Fixture.Hatch);
                Check(w.HatchOpen && w.IceOpen,"Inspection covers");
                WalkTo(1,V.Zero);
                w.Act(0,ActionKey.Use,Pose(t));
                WalkTo(0,V.Zero);WalkTo(0,Deck.Landing);
                WalkTo(1,Deck.Pilot);Use(1,Fixture.Helm);
                Check(w.Pilot==2,"Helm swap");
            }
        }

        static void AccessRules()
        {
            var w=new Watch();w.Join(1);w.Join(2);
            w.Crew[0].Board(Deck.Hatch);
            w.Line=new Ring{State=RingMode.Held,User=1};
            w.Act(0,ActionKey.OpenHatch,Pose(0));
            Check(!w.HatchOpen,"Ring carrier opened hatch");
            w.Line=default;
            w.Act(0,ActionKey.OpenHatch,Pose(0));
            w.Crew[1].Board(Deck.Hatch);
            w.Act(1,ActionKey.OpenHatch,Pose(0));
            Check(w.HatchOpen,"Racing requests reversed open");
            w.Act(1,ActionKey.OpenIce,Pose(0));
            Check(!w.IceOpen && w.HatchOpen,"Wrong station applied");
            w.Leave(1);
            Check(w.HatchOpen,"Cover depends on departed player");
            w.Act(1,ActionKey.CloseHatch,Pose(0));
            Check(!w.HatchOpen,"Mate cannot close hatch");
            w.IceOpen=w.HatchOpen=true;
            w.Reset();
            Check(!w.IceOpen && !w.HatchOpen,"Covers survive reset");
            Check(Deck.Nearby(Deck.Hatch,Mode.Air,0)==Fixture.None,"Airborne station use");
        }

        static void ForepeakRecovery()
        {
            var f=Pose(0);
            foreach(float z in new[]{5.61f,6.34f,6.75f,7.17f})
            {
                Sailor s=new Sailor{Mode=Mode.Air,Pos=f.World(new V(0,2.7f,z))};
                for(int t=0;t<240 && s.Mode==Mode.Air;t++) Motor.Step(ref s,default,f,f,sea,0);
                Check(s.Mode==Mode.Swim || s.Mode==Mode.Deck || s.Mode==Mode.Down,"Trapped on stem");
                if(s.Local) Check(!Deck.Blocked(s.Pos,1.78f,0),"Unsafe landing");
            }
        }
    }
}
