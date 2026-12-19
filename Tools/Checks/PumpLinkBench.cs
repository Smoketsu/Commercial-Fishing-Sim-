using System;
using System.Collections.Generic;
using System.Numerics;
using Minnow;

// Complement AnglingBench's reliable transfer/reward races. Start simultaneous
// hooks, then transport the actual three-command stream and 25 Hz observations.
static class PumpLinkBench
{
    sealed class Flat : ISea { public float Height(Vector3 p)=>0; }
    public static void Run(int size)
    {
        var sea=new Flat();
        var hull=new Frame(Vector3.UnitY*.8f,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Vector3.Zero);
        var random=new Random(920+size);
        int sent=0,lost=0,slow=0;
        bool Drop()
        {
            sent++;
            if(random.NextDouble()>=.02) return false;
            lost++;return true;
        }
        for(int pass=0;pass<10;pass++)
        {
            var host=new Watch();
            host.Reset();
            var input=new Command[6];
            var client=new Command[6];
            var prev=new Command[6];
            var older=new Command[6];
            var receive=new InputWindow[6];
            var view=new Rod[6];
            var guide=new FightGuide[6];
            var queue=new PriorityQueue<Action,int>();
            for(int i=0;i<size;i++)
            {
                ulong who=(ulong)i+1;
                host.Join(who);
                host.Crew[i].Board(Deck.Casting(i));
                host.Crew[i].Yaw=input[i].Yaw=client[i].Yaw=i<3 ? -90:90;
                receive[i]=new InputWindow();
                void Send(FishAction action)
                {
                    if(!host.FishRequest(who,action,i,host.Fishing.At(i).Revision,hull))
                        throw new Exception("Pump setup "+action);
                }
                Send(FishAction.Take);
                if((pass+i)%2==1) Send(FishAction.Bait);
                Send(FishAction.Cast);
            }
            for(int i=0;i<175;i++) host.Tick(input,hull,hull,sea);
            for(int i=0;i<size;i++)
                if(!host.FishRequest((ulong)i+1,FishAction.Strike,i,host.Fishing.At(i).Revision,hull))
                    throw new Exception("Simultaneous strike");
            int ms=0;
            for(;ms<30000;ms+=10)
            {
                while(queue.TryPeek(out _,out int due) && due<=ms) queue.Dequeue()();
                if(ms%20!=0) continue;
                int done=0;
                for(int i=0;i<size;i++)
                {
                    int slot=i;
                    if(ms%40==0 && !Drop())
                    {
                        var snapshot=host.Fishing.At(i);
                        queue.Enqueue(()=>view[slot]=snapshot,ms+50);
                    }
                    if(view[i].Phase==RodPhase.Alongside) done++;
                    if(view[i].Phase==RodPhase.Fighting)
                    {
                        if(ms%200==0) guide[i].Observe(view[i],client[i].Pitch,view[i].Tension);
                        client[i].Keys=guide[i].Hint==RodHint.Ease ? Buttons.Ease:Buttons.Reel;
                        client[i].Yaw+=guide[i].Turn*.55f;
                        client[i].Pitch=Math.Clamp(client[i].Pitch+(guide[i].Hint==RodHint.Raise ? -.63f:.63f),0,16);
                    }
                    client[i].Seq++;
                    var a=older[i];var b=prev[i];var c=client[i];
                    if(!Drop()) queue.Enqueue(()=>
                    {
                        receive[slot].Push(a);receive[slot].Push(b);receive[slot].Push(c);
                    },ms+50);
                    older[i]=b;prev[i]=c;
                    input[i]=receive[i].Take();
                    var rod=host.Fishing.At(i);
                    if(rod.Fish!=i+1 || rod.Owner!=(ulong)i+1 || host.Fishing.Hold.Total!=0)
                        throw new Exception($"Lost hook {i} in pass {pass} at {ms}ms: {rod.Phase}");
                }
                if(done==size) break;
                host.Tick(input,hull,hull,sea);
            }
            if(ms>=30000) throw new Exception("Clients did not see all hooks alongside");
            slow=Math.Max(ms,slow);
        }
        Console.WriteLine($"PASS  {size} linked pumps x 10, {lost}/{sent} losses, latest observation {slow} ms");
    }
}
