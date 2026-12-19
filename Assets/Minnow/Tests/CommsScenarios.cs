using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void VoiceRoutes()
        {
            var a=new Sailor{Id=1,Mode=Mode.Deck};
            var b=new Sailor{Id=2,Mode=Mode.Swim,Pos=Harbor.Berth+V.UnitX*17};
            Check(!Speech.CanHear(a,a,Dock(),true) && Speech.CanHear(a,b,Dock(),false),"Echo or deck frame");
            b.Pos+=V.UnitX*3;
            Check(!Speech.CanHear(a,b,Dock(),false) && Speech.CanHear(a,b,Dock(),true),"Radio range");
            a.Mode=Mode.Ghost;b.Pos=Harbor.Berth;
            Check(!Speech.CanHear(a,b,Dock(),false) && Speech.CanHear(a,b,Dock(),true),"Ghost voice");
            var frame=new byte[Speech.Samples];
            for(int i=0;i<frame.Length;i++)
            {
                float value=MathF.Sin(i*.2f);
                frame[i]=Speech.Encode(value);
                Check(MathF.Abs(Speech.Decode(frame[i])-value)<.024f,"Voice error");
            }
            var q=new SpeechQueue();
            Check(q.Push(1,frame) && !q.Push(1,frame) && !q.Push(2,new byte[3]),"Voice replay");
            Check(q.Push(3,frame) && !q.Push(2,frame),"Reorder");
            float[] sound=new float[Speech.Samples*3];
            q.Read(sound);
            for(int i=0;i<Speech.Samples;i++)
                Check(sound[i]==Speech.Decode(frame[i]) && sound[i+Speech.Samples]==0 &&
                    sound[i+2*Speech.Samples]==sound[i],"Concealment");
            q.Read(sound);Check(Array.TrueForAll(sound,x=>x==0),"Underflow");
            Check(q.Push(4,frame) && q.Push(6,frame,true) && q.Push(7,frame) && q.Push(8,frame),"Radio start");
            Check(!q.Push(5,frame,true),"Delayed proximity packet accepted");
            q.Read(sound);
            Check(sound[1]!=0 && sound[Speech.Samples*2+1]!=0,"Stale route flushed radio");
        }

        static void OperatorBonuses()
        {
            var t=new Trip();
            var skills=new Training();
            skills.Pick[3]=1;skills.Rank[3]=2;
            t.w.Duties[0]=new Duty(skills);
            Check(t.Ask(0,FishAction.Take) && t.Ask(0,FishAction.Cast),"Cast");
            t.Wait(t.w.Fishing.A.Timer);
            var bite=t.w.Fishing.A;
            Check(bite.Phase==RodPhase.Dip && bite.Timer==bite.BiteTicks+20,"Strike bonus");
            Check(t.Ask(1,FishAction.Take) && t.Ask(0,FishAction.Accept),"Hand off");
            Check(t.w.Fishing.A.Timer==bite.Timer && t.Ask(1,FishAction.Strike),"Restarted bite");
            FightState normalState=default;
            var normal=t.w.Fishing.A;
            normal.Tension=1.06f;
            FightState trainedState=default;
            var trained=normal;
            FishFight.Step(ref normal,ref normalState,0,t.hull,default,sea);
            FishFight.Step(ref trained,ref trainedState,0,t.hull,default,sea,2);
            Check(normal.Phase==RodPhase.Broken && trained.Phase==RodPhase.Fighting,"Stress band");
            var w=t.w;
            w.Reset();w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,t.hull);
            skills.Pick[0]=2;skills.Rank[0]=4;w.Duties[0]=new Duty(skills);
            w.Throttle=.54f;t.keys[0].Z=-1;t.Wait(34);
            Check(w.Throttle<.001f,"Reverse delay");
            var full=Tote.Initial;
            full.Velocity=V.UnitZ;
            var controlled=full;
            full.Step(t.hull,t.hull,sea,0);
            controlled.Step(t.hull,t.hull,sea,0,4);
            Check(controlled.Point.Z<full.Point.Z,"Slow-turn cargo");
        }

        static void ChartOrders()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.StartTrip(16);
            var t=new Training();t.Rank[1]=4;
            w.Duties[0]=new Duty(t);
            var input=new Command[6];
            input[0].Panel=1;
            var pos=w.Fishing.Centre(0)-V.UnitZ*15+V.UnitY;
            var f=new Frame(pos,Quaternion.Identity,V.Zero,V.Zero,pos);
            w.Crew[0].Board(new V(-.79f,0,2.8f));
            Check(!w.Call(1,Anchor.School1,Order.Look),"Blind sonar ping");
            for(int i=0;i<90;i++) w.Tick(input,f,f,sea);
            Check(w.Readings.Confidence==100 && w.Readings.Contact==1,"Accelerated sonar");
            Check(w.Call(1,Anchor.School1,Order.Look) && !w.Call(2,Anchor.School1,Order.Look),"Operator mark");
            Check(!w.Call(1,(Anchor)255,Order.Look) && !w.Call(1,Anchor.Ice,(Order)255),"Invalid order");
            w.Crew[1].Mode=Mode.Ghost;
            Check(!w.Call(2,Anchor.Helm,Order.Help),"Ghost station ping");
            V p=Callouts.Point(Anchor.Pump,f,w.Fishing);
            Check(V.Distance(p,f.World(Deck.Hatch))<.001f,"Deck marker");
            w.Crew[0].Board(Deck.Casting(4));input[0].Panel=2;
            var centre=Instruments.FloatPoint-V.UnitX*5+V.UnitY+V.UnitZ*3.43f;
            f=new Frame(centre,Quaternion.Identity,V.Zero,V.Zero,centre);
            w.Tick(input,f,f,sea);Check(w.Readings.Buoy==0,"Short hook");
            t.Rank[3]=2;t.Pick[3]=2;
            w.Tick(input,f,f,sea);
            Check(w.Readings.Buoy==1 && !w.Call(1,Anchor.Buoy,Order.Look),"Hook reach or stale ping");
        }
    }
}
