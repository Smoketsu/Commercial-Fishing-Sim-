using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The hard stop and the anchor, on the hull that ShoalScenarios moves like Vessel.Drive.
    public static partial class Scenarios
    {
        // One tick of the game's order: rules, then forces. keys: input by crew slot.
        static void Sail(Watch w,Keelboat h,Command[] keys)
        {
            w.Tick(keys,h.Pose,h.Pose,sea);
            h.Throttle=w.Throttle;h.Brake=w.HardStop;h.Anchor=w.Anchored==AnchorState.Holding?w.AnchorAt:(V?)null;
            h.Step();
        }
        static void HardStopAndAnchor()
        {
            try
            {
                foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
                {
                    Deck.Use(boat);
                    const float deep=58;                                  // Deepest water in Gull Inlet, metres.
                    var w=new Watch{Bed=p=>deep};var keys=new Command[6];
                    w.Join(1);int guest=w.Join(2);                        // The guest steers. Nothing here depends on being the host.
                    w.Crew[guest].Mode=Mode.Helm;w.Pilot=2;
                    var h=new Keelboat(V.Zero,0,0){Bottom=p=>deep,Wall=false};
                    float Speed()=>Fishery.Flat(h.Pose.Velocity).Length();
                    void Run(float seconds){for(int i=0;i<seconds/Motor.Dt;i++)Sail(w,h,keys);}

                    keys[guest].Z=1;Run(60);keys[guest].Z=0;
                    float full=Speed();V from=h.Pose.Origin;              // Full speed, and where the stop begins.
                    keys[guest].Keys=Buttons.Sprint;
                    float took=0;                                         // Seconds until she is below half a knot.
                    while(Speed()>.25f && took<20){Sail(w,h,keys);took+=Motor.Dt;}
                    float length=V.Distance(from,h.Pose.Origin);          // Metres she needed.
                    Console.WriteLine($"  {boat}: {full:F1} m/s stops in {took:F1} s and {length:F0} m");
                    Check(full>4 && took<8 && length<25,boat+" takes too long to stop");
                    Run(3);Check(Speed()<.1f && w.Throttle==0,boat+" creeps under the hard stop");
                    keys[guest].Keys=0;

                    // The anchor stops her from full speed too, bites once it is down, and holds against a steady push.
                    keys[guest].Z=1;Run(60);keys[guest].Z=0;
                    w.Act(guest,ActionKey.DropAnchor,h.Pose);
                    Run(1);Check(w.Anchored==AnchorState.Dropping,"it takes time to sink");
                    Run(12);Check(w.Anchored==AnchorState.Holding,boat+" never held");
                    V at=w.AnchorAt;keys[guest].Z=1;                      // Full ahead does nothing now.
                    h.Tow=V.UnitX*.5f;h.TowAt=V.Zero;                     // Push from the side, m/s2: 3 m/s of drift without an anchor.
                    float worst=0;                                        // Farthest she strayed, metres.
                    for(int i=0;i<3000;i++){Sail(w,h,keys);worst=MathF.Max(worst,V.Distance(at,Fishery.Flat(h.Pose.Origin)));}
                    Check(worst<1 && w.Throttle==0,boat+$" strayed {worst:F1} m at anchor");
                    h.Tow=V.Zero;
                    w.Act(guest,ActionKey.RaiseAnchor,h.Pose);Run(10);
                    Check(w.Anchored==AnchorState.Up && Speed()>1,boat+" cannot leave");
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
        }
        static void AnchorRules()
        {
            var w=new Watch{Bed=p=>24};var keys=new Command[6];
            var h=new Keelboat(V.Zero,0,0){Bottom=p=>24,Wall=false};
            w.Join(1);w.Join(2);
            w.Act(0,ActionKey.DropAnchor,h.Pose);Check(w.Anchored==AnchorState.Up,"only from the wheel");
            w.Crew[0].Mode=Mode.Helm;w.Pilot=1;
            w.Act(1,ActionKey.DropAnchor,h.Pose);Check(w.Anchored==AnchorState.Up,"only the captain");
            keys[1].Keys=Buttons.Sprint;Sail(w,h,keys);Check(!w.HardStop,"a run on deck is no hard stop");keys[1]=default;
            w.Act(0,ActionKey.DropAnchor,h.Pose);w.Act(0,ActionKey.DropAnchor,h.Pose);
            for(int i=0;i<150;i++)Sail(w,h,keys);
            Check(w.Anchored==AnchorState.Holding,"a repeated order changes nothing");
            w.Act(0,ActionKey.Use,h.Pose);Sail(w,h,keys);
            Check(w.Pilot==0 && w.Anchored==AnchorState.Holding,"it holds with nobody at the wheel");
            w.DigIn(V.Zero);Sail(w,h,keys);Check(w.Anchored==AnchorState.Up,"dug in, the launch must be able to pull her");
            w.Crew[0].Mode=Mode.Helm;w.Pilot=1;
            w.Act(0,ActionKey.DropAnchor,h.Pose);Check(w.Anchored==AnchorState.Up,"not while dug in");
            w.Reset();w.Crew[0].Mode=Mode.Helm;w.Pilot=1;w.Act(0,ActionKey.DropAnchor,h.Pose);
            Check(w.Anchored==AnchorState.Dropping,"works again after a reset");
            keys[0].Keys=Buttons.Sprint;Sail(w,h,keys);w.Tug.Stage=TowStage.Towing;Check(!w.HardStop,"no braking against the launch");keys[0]=default;
            w.Reset();Check(w.Anchored==AnchorState.Up,"a new trip starts with it aboard");
            Check(Watch.HelmPrompt(AnchorState.Up,1,5)=="" && Watch.HelmPrompt(AnchorState.Up,0,5).Contains("Hard stop") &&
                !Watch.HelmPrompt(AnchorState.Up,0,.2f).Contains("Hard stop") && Watch.HelmPrompt(AnchorState.Holding,0,0).Contains("Raise"),"prompts");
        }
    }
}
