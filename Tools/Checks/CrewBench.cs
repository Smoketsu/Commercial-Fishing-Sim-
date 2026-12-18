using System;
using System.Collections.Generic;
using System.Numerics;
using Minnow;

static class CrewBench
{
    sealed class Sea : ISea
    {
        public float T;
        public float Height(Vector3 p)=>.18f*MathF.Sin(T+.5f*p.X);
    }
    static readonly Frame Initial=new Frame(new Vector3(0,.8f,0),Quaternion.Identity,
        new Vector3(0,0,3),new Vector3(0,.11f,0),new Vector3(0,.8f,0));

    // One passenger and either one or five rescuers. The clocks are synthetic.
    // The host consumes reliable requests and sends lossy snapshots at 25 Hz.
    public static void Race(int size)
    {
        var w=new Watch();
        var sea=new Sea();
        var frame=Initial;
        var random=new Random(205+size);
        var queue=new PriorityQueue<Action,int>();
        var commands=new Command[6];
        var copies=new Sailor[size];
        int clock=0,sent=0,lost=0,success=0,broken=0,stale=0;
        for(int i=0;i<size;i++)
        {
            w.Join((ulong)i+1);
            commands[i].Keys=Buttons.Grip;
        }
        bool Drop(){sent++;if(random.NextDouble()>=.02)return false;lost++;return true;}
        void Reliable(Action op,int delay=50)
        {
            while(Drop()) delay+=100;
            queue.Enqueue(op,clock+delay);
        }
        void Advance(int ms)
        {
            int stop=clock+ms;
            for(;clock<stop;clock+=10)
            {
                while(queue.TryPeek(out _,out int time) && time<=clock) queue.Dequeue()();
                if(clock%20!=0) continue;
                var next=frame.Advance(Motor.Dt);
                sea.T=.001f*clock;
                w.Tick(commands,frame,next,sea);
                frame=next;
                for(int j=0;j<size;j++)
                {
                    var s=w.Crew[j];
                    if(s.Partner!=0)
                    {
                        int other=w.Find(s.Partner);
                        if(other<0 || w.Crew[other].Partner!=s.Id ||
                            w.Crew[other].Holding==s.Holding) throw new Exception("Broken pair");
                    }
                    if(clock%40!=0 || Drop()) continue;
                    int peer=j;var passenger=w.Crew[0];
                    queue.Enqueue(()=>copies[peer]=passenger,clock+50);
                }
            }
        }
        void Agree(Mode mode)
        {
            if(w.Crew[0].Mode!=mode) throw new Exception("Wrong host mode");
            foreach(var s in copies)
                if(s.Mode!=mode || s.Partner!=w.Crew[0].Partner || s.Revision!=w.Crew[0].Revision)
                    throw new Exception("Crew copies diverged");
        }
        for(int n=0;n<20;n++)
        {
            w.Reset();
            w.Crew[0].Board(new Vector3(0,0,-1.5f));
            for(int i=1;i<size;i++) w.Crew[i].Board(new Vector3((i-size*.5f)*.34f,0,-2.55f));
            Advance(220);
            for(int i=1;i<size;i++)
            {
                var a=w.Crew[i];var b=copies[i];int token=1+n*10+i;
                bool Grab()=>w.Interact(a.Id,CrewAction.Grab,b.Id,a.Revision,b.Revision,token,frame);
                Reliable(()=>{if(Grab()) success++;});
                Reliable(()=>{if(Grab()) stale++;},1240);
            }
            Advance(680);Agree(Mode.Held);
            var rider=copies[0];
            if(rider.Lift!=CrewRules.LiftTicks || success!=n+1) throw new Exception("Grip race");
            Reliable(()=>{if(w.Interact(1,CrewAction.BreakFree,rider.Partner,rider.Revision,0,0,frame)) broken++;});
            Advance(950);Agree(Mode.Deck);
            if(broken!=n+1 || stale!=0 || w.Crew[0].Protected==0) throw new Exception("Escape race");
        }
        Console.WriteLine($"PASS  {size} crew  {success} exclusive grips, {broken} escapes, {stale} stale accepts, {lost}/{sent} messages lost");
    }

    public static void Throws()
    {
        var sea=new Sea();
        var inputs=new Command[6];
        int deck=0,wet=0,stuck=0;
        foreach(var pos in new[]{new Vector3(0,0,-2.5f),new Vector3(0,0,-4.63f),
            new Vector3(1.6f,0,-1.75f),new Vector3(0,0,2.36f),new Vector3(-1.8f,0,-3.65f)})
        for(int yaw=0;yaw<360;yaw+=10)
        for(int pitch=-60;pitch<=60;pitch+=15)
        {
            var w=new Watch();w.Join(1);w.Join(2);
            w.Crew[0].Board(pos);
            w.Crew[1].Board(pos+Vector3.UnitZ*.55f);
            var f=Initial;
            if(!w.Interact(1,CrewAction.Grab,2,w.Crew[0].Revision,w.Crew[1].Revision,1,f))
                throw new Exception("Invalid setup");
            inputs[0]=new Command{Yaw=yaw,Pitch=pitch,Keys=Buttons.Grip};
            void Step()
            {
                var next=f.Advance(Motor.Dt);
                sea.T+=Motor.Dt;
                w.Tick(inputs,f,next,sea);
                f=next;
            }
            for(int j=0;j<20;j++) Step();
            if(!w.Interact(1,CrewAction.Throw,2,w.Crew[0].Revision,w.Crew[1].Revision,1,f))
                throw new Exception("Timed out before release");
            var expected=Motor.Wish(new Command{Yaw=yaw,Z=1});
            float angle=Math.Clamp(26-pitch,8,62)*MathF.PI/180;
            var launch=w.Crew[1];
            var velocity=f.At(launch.Pos)+f.Direction(expected*(5.8f*MathF.Cos(angle))+Vector3.UnitY*(1.5f+4.8f*MathF.Sin(angle)));
            if(Vector3.Distance(velocity,launch.Velocity)>.0001f) throw new Exception("Launch velocity");
            for(int j=0;j<320 && w.Crew[1].Mode!=Mode.Swim && w.Crew[1].Mode!=Mode.Deck;j++) Step();
            var b=w.Crew[1];
            if(b.Partner!=0 || w.Crew[0].Partner!=0 || !float.IsFinite(b.Pos.LengthSquared()))
                throw new Exception("Orphaned passenger");
            if(b.Mode==Mode.Swim) wet++;
            else if(b.Mode==Mode.Deck && Deck.Supported(b.Pos) && !Deck.Blocked(b.Pos,b.Height,0)) deck++;
            else if(++stuck<=5) Console.WriteLine($"Bad release {pos} {yaw} {pitch} {b.Mode} {f.Local(b.World(f))}");
        }
        Console.WriteLine($"Crew throws  {deck} deck recoveries, {wet} swimming, {stuck} invalid");
        if(stuck!=0 || deck==0 || wet==0) throw new Exception("Crew throw outcome");
    }
}
