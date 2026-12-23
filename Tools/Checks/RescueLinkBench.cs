using System;
using System.Collections.Generic;
using System.Numerics;
using Minnow;
using V=System.Numerics.Vector3;

// Guest decisions use the last received snapshot. Two 50 ms legs. The host
// sets up the fall and handles the ring. Reliable guest actions retry on loss.
static class RescueLinkBench
{
    sealed class Sea : ISea {public float Height(V p)=>0;}
    static Frame Pose(int tick)
    {
        float t=tick*.02f;
        V p=new V(0,.8f+.22f*MathF.Sin(t),t*2);
        return new Frame(p,Quaternion.CreateFromYawPitchRoll(0,.07f*MathF.Sin(t),.12f*MathF.Sin(2*t)),
            new V(0,.22f*MathF.Cos(t),2),new V(.07f*MathF.Cos(t),0,.24f*MathF.Cos(2*t)),p);
    }
    public static void Run(int size,bool swell=false,bool engineering=false)
    {
        var rng=new Random(904+size);
        int now=0,lost=0,sent=0,worst=0;
        var w=new Watch();
        var waves=new OceanBench.Waves{Amplitude=.4f,Course=.43f};
        ISea sea=swell?waves:new Sea();
        var keys=new Command[6];
        var windows=new InputWindow[6];
        var pending=new PriorityQueue<Action,int>();
        var replicas=new (Sailor swimmer,Ring line,int revision)[6];
        for(int i=0;i<size;i++) {w.Join((ulong)i+1);windows[i]=new InputWindow();}
        bool Drop(){sent++;if(rng.NextDouble()>=.02)return false;lost++;return true;}
        void Reliable(Action action)
        {
            int arrival=now+50;
            while(Drop()) arrival+=100;
            pending.Enqueue(action,arrival);
        }
        for(int cycle=0;cycle<20;cycle++)
        {
            int start=now,slot=1+cycle%(size-1);
            ulong id=(ulong)slot+1;
            void Check(bool ok,string issue)
            {
                if(!ok) throw new Exception($"{size} crew cycle {cycle+1} at {now-start} ms: {issue}");
            }
            PowerTrial board=null;
            int repairer=-1;
            if(engineering)
            {
                board=new PowerTrial(cycle+1);
                w.Risk=new Danger{Enabled=1,Until=-5000,Water=new Bilge{Holes=3,Left=450,Right=450}};
                w.HatchOpen=true;w.Readings.PortPlate=w.Readings.StarPlate=0;
                int sequence=0;
                void Send(int i,int panel,Switch action)
                {
                    EngineeringBench.Stand(w,i,panel);
                    Check(board.Submit(w,w.Crew[i].Id,new SwitchRequest{Epoch=cycle+1,Station=panel,Key=action,
                        Actor=w.Crew[i].Revision,Sequence=++sequence,Lease=board.View.Lease(panel)}),"Panel "+action);
                }
                int driver=0;
                for(int i=1;i<size;i++)if(i!=slot){driver=i;break;}
                Send(driver,1,Switch.Haul);Send(slot,0,Switch.Priority);Send(slot,0,Switch.PumpOn);
                board.Step(w);
                Check(board.View.Power.Used==6 && board.View.Shed,"Initial conflict");
                Send(driver,1,Switch.Brake);
                if(size>2)
                {
                    for(int i=1;i<size;i++)if(i!=slot && i!=driver){repairer=i;break;}
                    w.Crew[repairer].Board(Deck.Hatch);
                    Check(w.Safety((ulong)repairer+1,SafetyAction.TakePatch,w.Crew[repairer].Revision,Pose(now/20)),"Patch access");
                    w.Crew[repairer].Pos=Danger.Seam(Bilge.Port);
                }
            }
            w.Crew[0].Board(new V(1.45f,0,-4.85f));
            keys[0]=new Command{Seq=1,Yaw=190,Pitch=12};
            w.Box.Restore();
            int setupRevision=w.Box.Revision;
            w.Crew[slot].Board(new V(Tote.Home.X,0,Tote.Home.Z+.9f));
            bool asked=false,attached=false,done=false;
            int fall=-1;
            var tracks=new Presence[size];
            var entries=new int[size];
            var boards=new int[size];
            void Observe(int peer,int time,Sailor sailor)
            {
                var c=tracks[peer].Observe(time/20+1,1,slot,sailor,Pose(time/20+1));
                if((c&Contact.Enter)!=0) entries[peer]++;
                if((c&Contact.Board)!=0) boards[peer]++;
                Check(tracks[peer].Observe(time/20+1,1,slot,sailor,Pose(time/20+1))==0,"Replayed observation");
            }
            var history=new Command[3];
            Array.Clear(replicas,0,6);
            for(;now-start<20000;now+=10)
            {
                while(pending.TryPeek(out _,out int when) && when<=now) pending.Dequeue()();
                if(now%20==0)
                {
                    if(now==start) w.Act(0,ActionKey.Use,Pose(now/20));
                    if(w.Box.Owner==id && fall<0)
                    {
                        w.Act(slot,ActionKey.Overboard,Pose(now/20));
                        Check(w.Box.Owner==0 && w.Box.Mode==ToteMode.Flight,"Drop");
                        fall=now;
                    }
                    if(fall>=0 && now==fall+800)
                    {
                        Check(w.Crew[slot].Mode==Mode.Swim,"Fall");
                        w.Act(0,ActionKey.Throw,Pose(now/20));
                    }
                    if(w.Crew[slot].Mode==Mode.Towed){attached=true;keys[0].Keys=Buttons.Reel;}
                    for(int i=1;i<size;i++) keys[i]=windows[i].Take();
                    if(engineering)
                    {
                        board.Step(w);
                        if(repairer>=0)RepairHand.Seal(ref keys[repairer],w,repairer);
                        Check(board.View.Brake && board.View.Hopper==8 && board.View.Cut==0 &&
                            board.View.Power.Units(Circuit.Pump)==2,"Parked full hopper");
                    }
                    waves.Time=now*.001f;
                    w.Tick(keys,Pose(now/20),Pose(now/20+1),sea);
                    Observe(0,now,w.Crew[slot]);
                    if(now%40==0)
                    {
                        for(int k=1;k<size;k++)
                        {
                            int recipient=k;
                            var frame=(w.Crew[slot],w.Line,w.Box.Revision);
                            int sampled=now;
                            if(!Drop()) pending.Enqueue(()=>
                            {
                                replicas[recipient]=frame;
                                Observe(recipient,sampled,frame.Item1);
                            },now+50);
                        }
                    }
                    if(attached && w.Crew[slot].Mode==Mode.Deck && w.Line.State==RingMode.Rack)
                    {
                        done=true;
                        for(int k=1;k<size;k++)
                        {
                            var r=replicas[k];
                            done &= r.swimmer.Id==id && r.swimmer.Mode==Mode.Deck &&
                                r.line.State==RingMode.Rack && r.revision==w.Box.Revision;
                        }
                        if(done) {now+=20;break;}
                    }
                }
                else
                {
                    var seen=replicas[slot];
                    var c=new Command{Seq=now/20+1,Yaw=180};
                    if(seen.swimmer.Id==id && seen.revision>=setupRevision && !asked)
                    {
                        asked=true;
                        Reliable(()=>Check(w.HandleTote(id,ToteAction.Take,seen.revision,Pose(now/20)),"Pickup"));
                    }
                    if(seen.swimmer.Mode==Mode.Swim && seen.line.State==RingMode.Floating)
                    {
                        var d=seen.line.Point-seen.swimmer.Pos;
                        if((d-V.UnitY*1.2f).Length()<1.9f)
                            Reliable(()=>{if(w.Crew[slot].Mode==Mode.Swim) w.Act(slot,ActionKey.Use,Pose(now/20));});
                        d.Y=0;
                        if(d.LengthSquared()>.01f) d=V.Normalize(d);
                        c.Yaw=0;c.X=d.X;c.Z=d.Z;c.Keys=Buttons.Sprint;
                    }
                    for(int k=1;k<size;k++)
                    {
                        int other=k;
                        var neutral=new Command{Seq=c.Seq,Yaw=180};
                        if(k!=slot && !Drop()) pending.Enqueue(()=>windows[other].Push(neutral),now+50);
                    }
                    history[c.Seq%3]=c;
                    if(!Drop())
                    {
                        var a=history[(c.Seq+1)%3];var b=history[(c.Seq+2)%3];
                        pending.Enqueue(()=>{windows[slot].Push(a);windows[slot].Push(b);windows[slot].Push(c);},now+50);
                    }
                }
            }
            if(engineering && size>2)Check(w.Risk.Water.Holes==2 || w.Readings.PortPlate>1,"Concurrent patch") /* Sealed, or some bolts turned. */;
            Check(done && w.Box.Owner==0,"Rescue did not converge");
            for(int i=0;i<size;i++)
                Check(entries[i]==1 && boards[i]==1,$"Observer {i} saw {entries[i]} entries, {boards[i]} returns");
            worst=Math.Max(worst,now-start);
        }
        if(engineering)Console.Write("ENGINEERING ");
        Console.WriteLine($"PASS  {size} crew, 20 linked moving rescues (swell={swell}), {lost}/{sent} losses, worst cycle {worst} ms, {size*20} unique entry/return pairs");
    }
}
