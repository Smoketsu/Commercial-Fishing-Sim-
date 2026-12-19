using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void WalkingCredit()
        {
            var w=new Watch();
            w.Join(1);
            w.StartTrip(16);
            var input=new Command[6];
            var berth=new Frame(Harbor.Berth,Quaternion.Identity,V.Zero,V.Zero,Harbor.Berth);
            void Trial(string name,V start,int steps,Func<int,Command> command,int expected,
                bool moving=false,bool port=false)
            {
                w.Crew[0].Board(start);
                var duty=w.Duties[0]=new Duty(default);
                float distance=0;
                for(int i=0;i<steps;i++)
                {
                    var p=w.Crew[0].Pos;
                    input[0]=command(i);
                    w.Tick(input,moving ? Pose(i):Level,port ? berth:moving ? Pose(i+1):Level,sea);
                    Check(w.Crew[0].Mode==Mode.Deck,name+" left deck");
                    distance+=V.Distance(p,w.Crew[0].Pos);
                }
                Check(duty.Ticks==expected,$"{name} travelled {distance:F3} m, {duty.Ticks}/{steps} activity ticks, expected {expected}");
                if(expected==0 && !port) Check(distance==0,name+" drift");
            }
            var aft=new V(0,0,-2);
            Trial("Alternating",aft,1500,i=>new Command{X=i/10%2==0 ? 1:-1},1500);
            Trial("Straight",Deck.Landing,110,i=>new Command{Z=1},110,true);
            Trial("Idle",aft,1500,i=>default,0,true);
            Trial("Brace",aft,1500,i=>new Command{X=1,Keys=Buttons.Brace},0,true);
            var wall=new V(1.91f,0,-2);
            Trial("Blocked",wall,1500,i=>new Command{X=1},0,true);
            Trial("Along rail",wall,30,i=>new Command{X=1,Z=1},30,true);
            Check(w.Crew[0].Pos.X==wall.X && w.Crew[0].Velocity.X==0 && w.Crew[0].Velocity.Z>2,"Partial block");
            Trial("Grace",aft,250,i=>new Command{X=i==0 ? 1:0},150,true);
            Trial("Berth",aft,20,i=>new Command{X=1},0,false,true);

            var pair=Pair();
            Check(Do(pair,CrewAction.Grab),"Credit grip");
            pair.Duties[0]=new Duty(default);
            pair.Duties[1]=new Duty(default);
            input[0]=new Command{Z=1,Keys=Buttons.Grip};
            for(int i=0;i<80;i++) pair.Tick(input,Pose(i),Pose(i+1),sea);
            Check(pair.Duties[0].Ticks==80 && pair.Duties[1].Ticks==0,"Carrier only");
        }

        static void DeckContact()
        {
            var sailor=new Sailor{Id=1};
            sailor.Board(Deck.Landing);
            Presence gait=default;
            int steps=0;
            for(int tick=1;tick<=100;tick++)
            {
                Motor.Step(ref sailor,new Command{Z=1},Pose(tick-1),Pose(tick),sea,0);
                var cue=gait.Observe(tick,0,0,sailor,Pose(tick));
                if((cue&Contact.Step)!=0) steps++;
                Check(gait.Observe(tick,0,0,sailor,Pose(tick))==0,"Replayed step");
            }
            Check(steps==6 && sailor.Pos.Z>1.9f,"Stride through wheelhouse");
            Check(Presence.Surface(sailor.Pos)==Sole.Cabin && Presence.Surface(Deck.Hatch)==Sole.Grate &&
                Presence.Surface(Deck.Landing)==Sole.Plate,"Deck surfaces");
            for(int i=101;i<200;i++)
            {
                Motor.Step(ref sailor,new Command{X=1,Keys=Buttons.Brace},Pose(i-1),Pose(i),sea,0);
                Check(gait.Observe(i,0,0,sailor,Pose(i))==0 && gait.Pace==0,"Braced contact");
            }
            sailor.Board(new V(.9f,0,-2.5f));
            Motor.Step(ref sailor,new Command{X=1},Level,Level,sea,1);
            Check(sailor.Velocity==V.Zero && gait.Observe(200,0,0,sailor,Level)==0,"Blocked by load");
            // Roof underside is 2.4 m. A raised crouched test pose must stay short until clear.
            sailor.Board(new V(0,.75f,2));
            Motor.Step(ref sailor,default,Level,Level,sea,0);
            Check(sailor.Duck==1 && !Deck.Blocked(sailor.Pos,sailor.Height,0),"Roof clearance");
            var w=new Watch();w.Join(1);
            w.Crew[0].Board(Deck.Pilot);
            w.Act(0,ActionKey.Use,Level);
            Check(w.Pilot==1 && w.Crew[0].Mode==Mode.Helm,"Helm");
            w.Act(0,ActionKey.Use,Level);
            Check(w.Pilot==0 && w.Crew[0].Mode==Mode.Deck && w.Crew[0].Velocity==V.Zero,"Helm exit");
        }

        static void TurningLaunch()
        {
            var p=new V(2,.8f,-1);
            var start=new Frame(p,Quaternion.CreateFromYawPitchRoll(.45f,.05f,.08f),
                new V(.6f,.12f,1.8f),new V(.02f,.13f,.01f),p-V.UnitY);
            var s=new Sailor{Id=1};
            s.Board(new V(.4f,0,-2));
            Motor.Step(ref s,new Command{X=-1},start,start,sea,0);
            var next=start.Advance(.02f);
            Motor.Step(ref s,new Command{X=-.2f,Keys=Buttons.Jump},start,next,sea,0);
            var launch=next.At(s.Pos)+next.Direction(new V(-.67f,5.15f,0));
            Check(s.Mode==Mode.Air && V.Distance(s.Velocity,launch)<.0001f,"Inherited point velocity twice");
            Presence track=default;
            int land=0;
            for(int i=1;i<=85;i++)
            {
                if((track.Observe(i,0,0,s,next)&Contact.Land)!=0) land++;
                var old=next;
                next=old.Advance(.02f);
                Motor.Step(ref s,default,old,next,sea,0);
            }
            Check(land==1 && s.Mode==Mode.Deck && track.Impact>.4f,"Turning hull landing");
        }

        static void WetContacts()
        {
            var w=new Watch();w.Join(1);
            var keys=new Command[6];
            Presence t=default;
            int tick=0,enters=0,boards=0,rungs=0,strokes=0;
            void Sample()
            {
                var s=w.Crew[0];
                var c=t.Observe(++tick,0,0,s,Level);
                if((c&Contact.Enter)!=0) enters++;
                if((c&Contact.Board)!=0) boards++;
                if((c&Contact.Rung)!=0) rungs++;
                if((c&Contact.Stroke)!=0) strokes++;
                Check(t.Observe(tick,0,0,s,Level)==0 && t.Observe(tick-1,0,0,s,Level)==0,"Duplicate observation");
            }
            Sample();
            w.Act(0,ActionKey.Overboard,Level);
            for(int i=0;i<70;i++){w.Tick(keys,Level,Level,sea);Sample();}
            Check(enters==1,"Expected one splash");
            w.Line=new Ring{User=1,State=RingMode.Attached};
            w.Crew[0].Mode=Mode.Towed;Sample();
            w.Act(0,ActionKey.Drop,Level);Sample();
            Check(w.Crew[0].Mode==Mode.Swim && enters==1,"Tow release replayed splash");
            keys[0].Z=1;
            for(int i=0;i<39;i++) {w.Tick(keys,Level,Level,sea);Sample();}
            w.Act(0,ActionKey.Use,Level);Sample();
            keys[0]=default;
            for(int i=0;i<Motor.ClimbTicks+4;i++) {w.Tick(keys,Level,Level,sea);Sample();}
            Check(strokes>0 && rungs==4 && boards==1 && enters==1,$"Swim strokes {strokes}, rungs {rungs}, returns {boards}, entries {enters}");
            w.Act(0,ActionKey.Respawn,Level);
            Check(t.Observe(++tick,0,0,w.Crew[0],Level)==Contact.Reset,"Respawn");
            var a=w.Crew[0];a.Mode=Mode.Swim;
            Check(t.Observe(++tick,0,0,a,Level)==Contact.Enter,"Missed Air");
            a.Board(Deck.Landing);
            Check(t.Observe(++tick,0,0,a,Level)==Contact.Board,"Missed climb");
            a.Mode=Mode.Air;a.Thrown=1;
            t.Observe(++tick,0,0,a,Level);
            a.Mode=Mode.Towed;
            Check(t.Observe(++tick,0,0,a,Level)==Contact.Enter && t.Impact>=.88f,"Thrown entry");
            a.Mode=Mode.Ghost;
            Check(t.Observe(++tick,0,0,a,Level)==Contact.Reset,"Ghost cleanup");
            a.Mode=Mode.Swim;
            Check(t.Observe(++tick,1,0,a,Level)==Contact.Reset,"Epoch");
            Check(t.Observe(++tick,1,0,default,Level)==Contact.Reset,"Disconnect");
            a.Id=22;
            Check(t.Observe(++tick,1,0,a,Level)==Contact.Reset,"Wet reconnect");
            t=default;
            Check(t.Observe(1,0,0,a,Level)==Contact.Reset,"Late join");
        }

        static void CameraComfort()
        {
            Check(Presence.Comfort(0,true,false)==0 && Presence.Comfort(.12f,false,true)==.12f &&
                Presence.Comfort(1,true,true)<.25f,"Independent comfort");
            for(int j=0;j<200;j++)
            {
                var offset=Presence.Offset(j*.01f,1,0,0,0);
                Check(offset.Length()<.022f && offset.Z==0 && offset*Presence.Comfort(0,false,false)==V.Zero,"Gait bounds");
            }
            foreach(FootCue cue in Enum.GetValues(typeof(FootCue)))
            {
                double sum=0;
                foreach(float x in ContactAudio.Bake(cue))
                {
                    Check(MathF.Abs(x)<1,"Audio limit");
                    sum+=x*x;
                }
                Check(sum>1,"Silent cue");
            }
        }
    }
}
