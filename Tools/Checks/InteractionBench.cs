using System;
using System.Collections.Generic;
using Minnow;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

sealed partial class InteractionBench : ISea
{
    public float Height(V p)=>.07f*MathF.Sin(p.X+p.Z*.4f);
    readonly Watch w=new Watch();
    readonly Command[] keys=new Command[6];
    Frame hull;
    int tick;
    static Frame Pose(bool underway)
    {
        var origin=new V(12,.86f,-22);
        return new Frame(origin,underway ? Q.CreateFromYawPitchRoll(.7f,.018f,-.028f):Q.Identity,
            underway ? new V(2,0,3):V.Zero,underway ? new V(.012f,.045f,.02f):V.Zero,origin-V.UnitY*.35f);
    }
    InteractionBench(int count,bool moving=true,int rail=0)
    {
        hull=Pose(moving);
        w.Reset();w.SetPranks(false);
        for(int i=0;i<count;i++) w.Join((ulong)i+1);
        w.IceOpen=true;w.Fishing.Lid=IceAccess.Travel;
        var r=new Rod{Fish=310,Revision=7,Phase=RodPhase.Held,Owner=1};
        ref var f=ref w.Fishing;
        switch(rail){case 0:f.A=r;break;case 1:f.B=r;break;case 2:f.C=r;break;case 3:f.D=r;break;case 4:f.E=r;break;case 5:f.F=r;break;}
        Place(0,new V(-1.45f,0,-3.5f),90);
        Place(1,new V(1.45f,0,-3.5f),-90);
    }
    void Place(int i,V pos,float yaw,float pitch=0)
    {
        ref Sailor s=ref w.Crew[i];s.Board(pos);
        s.Yaw=keys[i].Yaw=yaw;s.Pitch=keys[i].Pitch=pitch;
    }
    void Step()
    {
        Frame next=hull.Advance(Motor.Dt);
        w.Tick(keys,hull,next,this);hull=next;tick++;
        Require(w.Fishing.Pending+w.Fishing.Hold.Count<=4,"Reservation overflow");
    }
    bool Hand(int i,HandAction a,int seq,int rail=0)
    {
        Rod r=w.Fishing.At(rail);
        return w.HandRequest((ulong)i+1,a,seq,w.Crew[i].Revision,rail,r.Revision,r.Fish,hull);
    }
    static void Require(bool value,string message){if(!value) throw new Exception(message);}

    // 10 ms scheduler, 50 ms each direction. One reliable FIFO per sender,
    // retransmit on the next RTT. World observations are independently lossy.
    struct Replica
    {
        public int Tick;
        public Fishery State;
        public void Apply(int tick,Fishery f){if(tick>Tick){Tick=tick;State=f;}}
    }
    static void Relays(int count)
    {
        int drops=0,sent=0,caught=0;
        var rng=new Random(960+count);
        for(int run=0;run<20;run++)
        {
            var b=new InteractionBench(count);
            var w=b.w;
            w.Cargo=run%3-1;
            var view=new Replica[count];
            var fifo=new int[count];
            var queue=new List<(int when,Action apply)>();
            int now=0;
            bool Loss(){sent++;if(rng.NextDouble()>=.02)return false;drops++;return true;}
            void Send(int i,HandAction action,int seq)
            {
                int actor=w.Crew[i].Revision;
                var seen=i==0 ? w.Fishing.A:view[i].State.A;
                int due=now+50;
                while(Loss())due+=100;
                fifo[i]=due=Math.Max(due,fifo[i]);
                bool Apply()=>w.HandRequest((ulong)i+1,action,seq,actor,0,seen.Revision,seen.Fish,b.hull);
                queue.Add((due,()=>Require(Apply(),"Rejected "+action)));
                queue.Add((due+150,()=>Require(!Apply(),"Replayed intent")));
            }
            bool pivot=false;
            for(;now<=3400;now+=10)
            {
                if(now==0) Send(1,HandAction.Raise,1);
                if(now==150) Send(0,HandAction.Wind,1);
                if(now==190) Send(0,HandAction.Release,2);
                if(!pivot && view[1].State.A.Owner==2)
                {
                    pivot=true;caught++;
                    V d=IceStation.Tray-w.Crew[1].Pos;
                    b.keys[1].Yaw=MathF.Atan2(d.X,d.Z)*180/MathF.PI;
                    b.keys[1].Pitch=6.8f;
                    Send(1,HandAction.Wind,2);
                    // Hold to the cap. Network retries cannot increase launch speed.
                }
                if(now==1700 && pivot) Send(1,HandAction.Release,3);
                for(int j=0;j<queue.Count;)
                {
                    if(queue[j].when>now){j++;continue;}
                    queue[j].apply();queue.RemoveAt(j);
                }
                if(now%20!=0) continue;
                b.Step();
                Fishery copy=w.Fishing;
                int stamp=b.tick;
                Require(copy.Pending+copy.Hold.Total==1 && (copy.Pending==0 || copy.A.Fish==310),"Identity");
                view[0].Apply(stamp,copy);
                if(now%40!=0)continue;
                for(int j=1;j<count;j++)
                {
                    int peer=j;
                    if(!Loss()) queue.Add((now+50,()=>view[peer].Apply(stamp,copy)));
                    if(stamp%17==0)queue.Add((now+160,()=>view[peer].Apply(stamp,copy)));
                }
            }
            foreach(var v in view)
                Require(v.State.Hold.Count==1 && v.State.Hold.CurrentCents==2500 && v.State.Pending==0 &&
                    v.State.Hold.FirstLanding==w.Fishing.Hold.FirstLanding && v.State.A.Owner==0 &&
                    v.State.A.Revision==w.Fishing.A.Revision && v.State.Hold.Revision==w.Fishing.Hold.Revision,
                    $"Relay {count}/{run} catch={pivot} final={w.Fishing.A.Phase} pos={w.Fishing.A.Point}");
        }
        Console.WriteLine($"PASS  {count} crew, {caught}/20 catches and deposits, all replicas converged, {drops}/{sent} drops");
    }
    static void Sweep()
    {
        int sea=0,deck=0,ice=0;
        for(int rail=0;rail<6;rail++)
        for(int cargo=-1;cargo<=1;cargo++)
        foreach(bool open in new[]{true,false})
        foreach(int charge in new[]{0,35})
        foreach(float pitch in new[]{-28f,0,23f,55f})
        for(int dir=0;dir<12;dir++)
        {
            var b=new InteractionBench(2,true,rail);var w=b.w;
            w.Cargo=cargo;w.IceOpen=open;w.Fishing.Lid=(byte)(open ? 23:0);
            b.Place(0,Deck.Casting(rail),dir*30,pitch);
            Require(b.Hand(0,HandAction.Wind,1,rail),"Wind");
            for(int j=0;j<charge;j++)b.Step();
            Require(b.Hand(0,HandAction.Release,2,rail),"Launch");
            int t=0;
            while(w.Fishing.At(rail).Phase==RodPhase.Thrown && t++<250)b.Step();
            var r=w.Fishing.At(rail);
            if(w.Fishing.Hold.Count==1 && open && w.Fishing.Pending==0)ice++;
            else if(r.Phase==RodPhase.Escaped && w.Fishing.Hold.Escaped==1 && w.Fishing.Pending==0)sea++;
            else if(r.Phase==RodPhase.Loose && w.Fishing.Pending==1 && r.Fish==310 &&
                !Deck.Blocked(Fishery.Flat(r.Point),.11f,cargo,.144f))deck++;
            else throw new Exception($"Unresolved {rail} {cargo} {open} {charge} {pitch} {dir} {r.Phase} {b.hull.Local(r.Point)}");
        }
        Console.WriteLine($"PASS  moving throws {deck} deck, {sea} sea, {ice} tray");
    }

    static void MovingRelease()
    {
        var b=new InteractionBench(2);
        var host=b.w;
        b.keys[0].Z=1;
        Require(b.Hand(0,HandAction.Wind,1),"Moving wind");
        V before=host.Crew[0].Pos;
        b.Step();
        V stride=(host.Crew[0].Pos-before)/Motor.Dt;
        Frame frame=b.hull;
        V origin=frame.World(Watch.HandsAt(host.Crew[0]));
        float speed=4.25f+5.5f/Watch.ChargeTicks;
        V launch=frame.At(origin)+frame.Direction(stride+new V(speed,1.85f,0));
        Require(b.Hand(0,HandAction.Release,2) && V.Distance(origin,host.Fishing.A.Point)<.0001f,"Release point");
        b.Step();
        V expected=origin+(launch-V.UnitY*9.81f*Motor.Dt)*Motor.Dt;
        Require(V.Distance(host.Fishing.A.Point,expected)<.0001f,"Lost or doubled point velocity");
        Console.WriteLine("PASS  translating and rotating release with deck-relative stride");
    }

    public static void Run()
    {
        MovingRelease();
        foreach(int n in new[]{2,4,6})Relays(n);
        Sweep();
    }
}
