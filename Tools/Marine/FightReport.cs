using System;
using System.Collections.Generic;
using System.Linq;
using Minnow;
using Minnow.Marine;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

// How much does each rod skill matter? Plays the same hooked fish with five scripted anglers.
// Nobody here reads the fish's future or its hidden tiredness, only what the screen shows.
static class FightReport
{
    // Buttons: the player from the Unity 1.8 report. Follows the prompts, never moves the mouse.
    // Aim: also turns towards the lit arrow. Pump: also raises and lowers the rod.
    // Both: does all three. Held: just holds the reel button down.
    public enum Angler { Held, Buttons, Aim, Pump, Both }

    public readonly struct Result
    {
        public readonly int Landed,Broken,Escaped,Unfinished; // Fights by outcome, out of Fights.
        public readonly double Median,Slowest,Peak;           // Seconds for landed fish, then median highest load (0 to 1).
        public int Fights=>Landed+Broken+Escaped+Unfinished;
        public Result(int landed,int broken,int escaped,int unfinished,List<double> seconds,List<double> peaks)
        {
            Landed=landed;Broken=broken;Escaped=escaped;Unfinished=unfinished;
            seconds.Sort();peaks.Sort();
            Median=seconds.Count==0?double.NaN:seconds[seconds.Count/2];
            Slowest=seconds.Count==0?double.NaN:seconds[^1];
            Peak=peaks[peaks.Count/2];
        }
    }

    const int Limit=3000; // Ticks before a fight counts as unfinished: 60 s at 50 ticks a second.

    // species 0 is the main game's call, which names no species.
    // demanding is the rule that makes pumping and aiming matter.
    public static Result Play(Angler angler,StockKind species,bool atlantic,bool demanding)
    {
        int landed=0,broken=0,escaped=0,unfinished=0;
        var seconds=new List<double>();var peaks=new List<double>();
        var sea=new Minnow.Marine.Hauler.SoundSea();
        var hull=new Frame(new V(0,.8f,0),Q.Identity,V.Zero,V.Zero,V.Zero);
        float size=species==0?1:Regional.Typical(species,atlantic)/(float)Specimen.Typical(species);
        foreach(int rail in new[]{0,3})                  // One rail on each side of the boat.
        foreach(float metres in new[]{5f,8f,11f,15f,19f}) // Distance to the fish when it is hooked.
        for(int id=1;id<=22;id++)                        // Fish number, which sets the pattern of its runs.
        {
            int sign=rail<3?-1:1;                        // Port is -1, starboard is +1.
            var socket=hull.World(Deck.Socket(rail));
            var rod=new Rod{Phase=RodPhase.Fighting,Owner=1,Fish=id,Tension=.26f,DepthMm=535,
                Point=Fishery.Flat(socket)+V.UnitX*(sign*metres)-V.UnitY*.535f};
            rod.Payout=V.Distance(socket,rod.Point);
            FightState state=default;var guide=new FightGuide();
            var cmd=new Command{Yaw=sign*90,Pitch=10};
            float peak=0;int tick=0;                     // Highest load seen, and ticks since the strike.
            for(;tick<Limit&&rod.Phase==RodPhase.Fighting;tick++)
            {
                if(tick%10==0)                           // Look at the screen five times a second.
                {
                    guide.Observe(rod,cmd.Pitch,rod.Tension);
                    bool ease=rod.Warning||rod.Slack<=.06f&&rod.Surge||rod.Tension>.72f;
                    cmd.Keys=angler!=Angler.Held&&ease?Buttons.Ease:Buttons.Reel;
                }
                if(angler==Angler.Aim||angler==Angler.Both)cmd.Yaw+=guide.Turn*.55f;
                if(angler==Angler.Pump||angler==Angler.Both)
                    cmd.Pitch=Math.Clamp(cmd.Pitch+(guide.Hint==RodHint.Raise?-.63f:.63f),0,16);
                sea.Time=tick*Motor.Dt;
                FishFight.Step(ref rod,ref state,rail,hull,cmd,sea,0,species,size,atlantic,demanding);
                peak=Math.Max(peak,rod.Tension);
            }
            peaks.Add(peak);
            if(rod.Phase==RodPhase.Alongside){landed++;seconds.Add(tick*Motor.Dt);}
            else if(rod.Phase==RodPhase.Broken)broken++;
            else if(rod.Phase==RodPhase.Escaped)escaped++;
            else unfinished++;
        }
        return new Result(landed,broken,escaped,unfinished,seconds,peaks);
    }

    // Repeats the Unity report's fight through the whole practice station: reel or ease by prompt,
    // mouse never moved. skilled also pumps and turns towards the arrow. Returns the seconds to the rail, or NaN if
    // it was not there within 60 s, the highest load seen, and the most prompt changes in any one second.
    public static (double Seconds,float Peak,int Flips) Station(Waters area,int seed,bool skilled)
    {
        var p=new Practice(1,5,seed,area:area,lineCamera:true);p.Join(1);
        float yaw=90,lift=10,peak=0;                     // Mouse position, then highest load.
        int strike=0;                                    // Tick when the fish was hooked.
        string shown="";int flips=0;                     // Prompt on the last tick, then most changes in one second.
        var changes=new Queue<int>();                    // Ticks of the prompt changes in the last second.
        for(int i=1;i<Limit+100;i++)
        {
            var phase=p.Rod.Rod.Phase;string prompt=p.View.Prompt;
            if(phase==RodPhase.Alongside)return ((p.Trip.Tick-strike)*Motor.Dt,peak,flips);
            if(phase==RodPhase.Dip)strike=p.Trip.Tick;
            if(phase==RodPhase.Fighting&&prompt!=shown)changes.Enqueue(i);
            shown=prompt;
            while(changes.Count>0&&changes.Peek()<=i-50)changes.Dequeue(); // 50 ticks is one second.
            flips=Math.Max(flips,changes.Count);
            bool ease=prompt=="Run"||prompt=="Ease off"||prompt.StartsWith("Brace")||p.View.Load>.85f;
            var keys=i==1?Keys.Use:phase==RodPhase.Dip?Keys.Click:phase!=RodPhase.Fighting?0:ease?Keys.Ease:Keys.Reel;
            if(skilled&&phase==RodPhase.Fighting)
            {
                if(MathF.Abs(p.View.Pull)>.15f)yaw=Math.Clamp(yaw+MathF.Sign(p.View.Pull)*.55f,25,155);
                lift=Math.Clamp(lift+(prompt=="Reel and lift"?-.63f:.63f),0,16);
            }
            if(!p.Input(1,1,i,keys,yaw,lift))throw new Exception("Practice refused the input");
            p.Step();peak=MathF.Max(peak,p.View.Load);
        }
        return (double.NaN,peak,flips);
    }

    // The two rod species on both coasts, then the main game's unnamed fish.
    static readonly (string Name,StockKind Kind,bool Atlantic)[] fish={
        ("Atlantic mackerel",StockKind.Mackerel,true),("Pacific mackerel",StockKind.Mackerel,false),
        ("Atlantic pollock",StockKind.Pollock,true),("Alaska pollock",StockKind.Pollock,false),
        ("Main game",0,false)};

    static readonly (Waters Area,int Seed,string Name)[] stations={ // Seed 0 asks for mackerel, 1 for pollock.
        (Waters.GullInlet,0,"Atlantic mackerel"),(Waters.PacificCoast,0,"Pacific mackerel"),
        (Waters.GullInlet,1,"Atlantic pollock"),(Waters.IceStrait,1,"Alaska pollock")};

    // Fails the Marine checks if mackerel stops being a beginner's fish, or pollock stops asking for skill.
    public static void Verify(Action<bool,string> check)
    {
        foreach(var f in fish)
        {
            if(f.Kind==0)continue;                       // The main game does not use the demanding rule.
            var before=Play(Angler.Buttons,f.Kind,f.Atlantic,false);
            var lazy=Play(Angler.Buttons,f.Kind,f.Atlantic,true);
            var skilled=Play(Angler.Both,f.Kind,f.Atlantic,true);
            if(f.Kind==StockKind.Mackerel)
            {
                check(before.Landed==before.Fights,f.Name+" is too hard for a beginner");
                check(Play(Angler.Both,f.Kind,f.Atlantic,false).Median<.8*before.Median,f.Name+" gives no reward for pumping and aiming");
                continue;
            }
            check(lazy.Landed<=before.Landed*.8f&&lazy.Median>=2*before.Median,f.Name+" lands too easily on buttons alone");
            check(skilled.Landed==skilled.Fights&&skilled.Slowest<30,f.Name+" is unfair to a player who pumps and aims");
        }
        foreach(var s in stations)
        {
            var skilled=Station(s.Area,s.Seed,true);var buttons=Station(s.Area,s.Seed,false);
            check(skilled.Seconds<30,s.Name+" station cannot be won by following its prompts");
            check(Math.Max(skilled.Flips,buttons.Flips)<=5,s.Name+" station prompt changes too fast to read");
            double lazy=buttons.Seconds;                      // NaN when not landed in 60 s.
            check(s.Seed==0?lazy<30:double.IsNaN(lazy),s.Name+" station has the wrong difficulty for buttons alone");
        }
    }

    public static void Run()
    {
        Console.WriteLine("Station,Player,SecondsToRail,PeakLoad,MostPromptChangesInOneSecond");
        foreach(var s in stations)foreach(bool skilled in new[]{false,true})
        {
            var (seconds,peak,flips)=Station(s.Area,s.Seed,skilled);
            Console.WriteLine(FormattableString.Invariant($"{s.Name},{(skilled?"Both":"Buttons")},{seconds:F1},{peak:P0},{flips}"));
        }
        Console.WriteLine("Demanding,Fish,Angler,Landed,Broken,Escaped,Unfinished,MedianSeconds,SlowestSeconds,MedianPeakLoad");
        foreach(bool demanding in new[]{false,true})
        foreach(var f in fish)
        foreach(Angler a in Enum.GetValues<Angler>())
        {
            var r=Play(a,f.Kind,f.Atlantic,demanding);
            Console.WriteLine(FormattableString.Invariant(
                $"{(demanding?"yes":"no")},{f.Name},{a},{r.Landed}/{r.Fights},{r.Broken},{r.Escaped},{r.Unfinished},{r.Median:F1},{r.Slowest:F1},{r.Peak:P0}"));
        }
    }
}
