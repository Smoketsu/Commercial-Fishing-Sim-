using System;
using System.Linq;
using Minnow;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

// Runs the scripted players from TestCrew.cs against the real crew and fishing rules, without Unity or a
// network. It proves the scripts can do their jobs. Tools/CrewTrial/pair.py tests the actual game.
sealed class CrewTrial : ISea
{
    public float Height(V p)=>0;
    static void Need(bool ok,string what){if(!ok)throw new Exception(what);}

    readonly Watch w=new Watch();                                       // The host's rules.
    readonly TestCrew[] bots={new TestCrew(),new TestCrew()};           // Seat 0 is the host, seat 1 the guest.
    readonly Command[] keys=new Command[6];                             // Input for each seat.
    readonly (Sailor[] crew,Fishery fish,bool ice)[] seen;              // Past states, so players can see late.
    readonly int lag;                                                   // How many ticks late they see the game.
    Frame hull=At(Harbor.Berth);                                        // The boat, always level and still.
    int tick;

    static Frame At(V p)=>new Frame(p+V.UnitY*.8f,Q.Identity,V.Zero,V.Zero,p);
    CrewTrial(int seed,int lag)
    {
        this.lag=lag;seen=new (Sailor[],Fishery,bool)[lag+1];
        w.Join(1);w.Join(2);w.StartTrip(seed);w.EnableGrounds(seed);
        w.BuyerQuay=true;
        for(int i=0;i<=lag;i++)seen[i]=(w.Crew.ToArray(),w.Fishing,w.IceOpen);
    }
    void Step()
    {
        var old=seen[tick%(lag+1)];
        for(int i=0;i<2;i++)
        {
            ulong id=(ulong)i+1;
            if(w.Find(id)<0)continue;
            var bot=bots[i];
            keys[i]=bot.Step(tick+1,old.crew[i],old.fish,hull,0,old.ice);
            if(bot.OpenIce)w.Act(i,ActionKey.OpenIce,hull);
            if(bot.Act is FishAction act)w.FishRequest(id,act,bot.ActRail,bot.ActRevision,hull);
        }
        w.Tick(keys,hull,hull,this);
        seen[tick++%(lag+1)]=(w.Crew.ToArray(),w.Fishing,w.IceOpen);
    }
    // Runs until something happens and returns how many ticks it took.
    int Until(Func<bool> done,int limit,string what)
    {
        int from=tick;
        while(!done()){Need(tick-from<limit,$"{what}, lag {lag}, host {w.Crew[0].Mode} {w.Crew[0].Pos}, guest {w.Crew[1].Mode} {w.Crew[1].Pos}, rod {w.Fishing.D.Phase}");Step();}
        return tick-from;
    }

    // The guest walks off the stern, floats, and is put back on deck by the game.
    static void Overboard(int lag)
    {
        var t=new CrewTrial(1,lag);
        t.bots[1].Job=TestJob.Swim;
        t.Until(()=>t.w.Crew[1].Mode==Mode.Swim,500,"guest never fell in");
        t.bots[1].Job=TestJob.Wait;
        int swam=t.Until(()=>t.w.Crew[1].Mode==Mode.Deck,Danger.Exposure,"guest never got back"); // Ticks in the water.
        Need(t.w.Risk.End==Loss.None && t.w.Living==2,"the trip should go on");
        Console.WriteLine($"PASS  lag {lag}: guest back on deck after {swam*Motor.Dt:F1} s in the water");
    }
    // The guest catches a fish. Either the guest ices it, or drops out holding it and the host ices it.
    static int Fish(int seed,int lag,bool leave)
    {
        var t=new CrewTrial(seed,lag);var w=t.w;
        t.bots[1].Job=TestJob.Catch;
        int ticks=t.Until(()=>{
            // As the game's host does: bring the boat to the school before each cast.
            var rod=w.Fishing.At(TestCrew.Rail);
            if(rod.Owner==2 && !rod.Fishing && !rod.Handling)t.hull=At(TestCrew.Beside(w.Grounds));
            return TestCrew.Holding(2,w.Fishing);
        },9000,"no fish, seed "+seed);
        for(int i=0;i<25;i++)t.Step();
        if(leave){w.ReleaseSeat(2);Need(w.Fishing.Pending==1 && w.Fishing.Owned(2)<0,"fish not left on deck");}
        t.bots[leave?0:1].Job=TestJob.Stow;
        t.Until(()=>w.Fishing.Hold.Total==1,1500,"fish not iced, seed "+seed);
        Need(w.Fishing.Pending==0 && w.Grounds.Captured==1 && w.Fishing.Hold.Escaped==0,"fish count");
        return ticks;
    }
    // Both catch until the first box is stowed. Then they stop, and both must end with free hands and nothing on deck, or the host cannot steer home.
    static void Stop(int seed,int lag)
    {
        var t=new CrewTrial(seed,lag);var w=t.w;
        w.Crew[0].Board(Deck.Spawn(0));
        for(int i=0;i<2;i++)t.bots[i]=new TestCrew(4-i){Job=TestJob.Work}; // As in the campaign case: the host has rod 4, the guest rod 3.
        t.Until(()=>{
            if(!w.Fishing.At(3).Fishing && !w.Fishing.At(4).Fishing && TestCrew.Beside(w.Grounds,StockKind.Mackerel) is V at && Inlet.Range(t.hull.Origin,at)>2)t.hull=At(at);
            return w.Fishing.Hold.Slots>0;
        },30000,"no box, seed "+seed);
        foreach(var bot in t.bots)bot.Job=TestJob.Stow;
        t.Until(()=>!w.Fishing.Busy(1) && !w.Fishing.Busy(2) && w.Fishing.Pending==0,3000,"hands not free, seed "+seed);
        w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,t.hull);
        Need(w.Pilot==1,"no wheel, seed "+seed);
        Need(w.TestFill(),"the hold cannot be filled, seed "+seed);
    }
    static void Main()
    {
        foreach(int lag in new[]{0,4,10})
        {
            Overboard(lag);
            for(int seed=1;seed<=60;seed++)Stop(seed*7919,lag);
            Console.WriteLine($"PASS  lag {lag}: 60 crews stop fishing with a box stowed, and the host takes the wheel");
            foreach(bool leave in new[]{false,true})
            {
                int worst=Enumerable.Range(1,60).Max(seed=>Fish(seed*7919,lag,leave));
                Console.WriteLine($"PASS  lag {lag}: 60 trips, fish {(leave?"rescued by the host":"iced by the guest")}, slowest catch {worst*Motor.Dt:F0} s");
            }
        }
    }
}
