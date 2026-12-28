using System.Linq;
using Minnow.Longline;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Starts a tutorial from the practice menu, runs it on the host and draws its card and marker. What each one teaches is in
    // Core/Tutorial.cs, Longline/Core/LineTutorial.cs and Core/IceStrait/IceTutorial.cs. Guide: Docs/Tutorials.md.
    public sealed partial class SeaTrial
    {
        const string TutorialPref="minnow.tutorials"; // Where the finished ones are kept on this computer, one bit for each TutorialKind.
        const float TutorialCard=36,TutorialFact=32;  // Heights of the step and of the line under it, readout units.
        TutorialKind? asked;                          // The tutorial the menu is starting now. Null for plain practice.
        Tutorial tutorial;                            // The one under way or just finished, on the host only. Null in plain practice.
        float tutorialEnd;                            // When the last card goes away, seconds as in Time.unscaledTime.
        bool Teaching=>tutorial!=null && !tutorial.Finished; // Tips show even when they are off or already known.
        bool TutorialShown=>Teaching || tutorial!=null && Time.unscaledTime<tutorialEnd;
        string TutorialNote=>tutorial.Finished?tutorial.End:sim.Blocked?"Stopped. Steer clear, then leave the wheel":tutorial.Now.Fact; // The line under the step. Null or empty for none.
        bool TipHidden=>Teaching && tutorial.Now.Fact!=null; // The step says enough, so the gear's own tip would say it twice. Trouble still shows.
        // Room the card takes at the top of the right column, readout units.
        float TutorialRoom=>!TutorialShown?0:TutorialCard+5+(string.IsNullOrEmpty(TutorialNote)?0:TutorialFact+5);
        static bool Learned(TutorialKind kind)=>(PlayerPrefs.GetInt(TutorialPref,0)>>(int)kind&1)!=0;

        // Always the same day, so every tutorial starts beside the fish it was tried with. Alone and without a join code.
        void HostTutorial(TutorialKind kind)
        {
            string seed=testSeed;                     // What the player typed for practice.
            testSeed="83";asked=kind;
            try
            {
                switch(kind)
                {
                    case TutorialKind.Rods:case TutorialKind.Repairs:HostTrial();break;
                    case TutorialKind.Net:HostNetFishing();break;
                    case TutorialKind.Line:HostLineTrial();break;
                    case TutorialKind.Squid:HostSquidTrial();break;
                    case TutorialKind.Tuna:HostTunaTrial();break;
                    case TutorialKind.Crab:HostNorthboundTrial();break;
                    case TutorialKind.Ice:HostIceTrial(Boat.TinMinnow);break;
                    default:HostHeronTrial();break;
                }
            }
            finally{testSeed=seed;asked=null;}
        }
        // Host. Puts the boat where a practice starts, with fish round her. kind: the tutorial to begin, or null for none.
        void StartPractice(TutorialKind? kind)
        {
            if(dynamicPractice){Moor(true);sim.EnableGrounds(practiceSeed);}
            else {vessel.ResetAtSea(true);previous=vessel.Pose;}
            tutorial=kind switch
            {
                null=>null,
                TutorialKind.Rods=>Tutorial.Rods(sim),
                TutorialKind.Repairs=>Tutorial.Repairs(sim),
                TutorialKind.Net=>Tutorial.Net(sim,()=>haul),
                TutorialKind.Line=>LineTutorial.Make(sim,()=>kit),
                TutorialKind.Squid=>Tutorial.Jig(sim,()=>squid),
                TutorialKind.Tuna=>Tutorial.Tuna(sim,()=>tuna),
                TutorialKind.Ring=>Tutorial.Ring(sim),
                TutorialKind.Crab=>Tutorial.Pots(sim),
                TutorialKind.Poles=>Tutorial.Poles(sim),
                TutorialKind.Ice=>Icing.IceTutorial.Make(sim),
                _=>Tutorial.Tow(sim,kind==TutorialKind.Shrimp)
            };
            if(tutorial?.Start!=null)PutBoat(tutorial.Start.Value,tutorial.Heading);
            else if(gillPractice)              // A little before a cod ground, so that a net set straight ahead crosses it.
                PutBoat(BottomGround.All.First(g=>g.Species==StockKind.Cod).Point-Soundings.Unit(vessel.Pose.Heading)*(GillRig.Length/2),vessel.Pose.Heading);
            else if(tunaPractice)PutBoat(TunaGround.All[0].Point,vessel.Pose.Heading);
            else if(squidPractice)PutBoat(SquidGround.All[0].Point,vessel.Pose.Heading); // On a ground, so the lesson is the lamps and lines and not the way there.
            StandPlayer();
        }
        // Host. Puts the player where the tutorial wants them, facing its first marker. Does nothing before they have joined.
        void StandPlayer()
        {
            int me=sim.Find(Me);                      // Their crew slot, or -1.
            if(me<0 || tutorial?.Stand==null || !(tutorial.Now?.Pin?.Invoke() is V pin))return; // pin: the first marker.
            V feet=tutorial.Stand.Value;              // Deck metres, as is pin.
            sim.Crew[me].Board(feet);
            sim.Crew[me].Yaw=yaw=Soundings.Bearing(pin-feet);
            pitch=5;wasLocal=true;                    // Slightly down. The way they look now counts from the bow, not from north.
        }
        // at: world metres. heading: degrees.
        void PutBoat(V at,float heading)
        {
            vessel.body.linearVelocity=vessel.body.angularVelocity=Vector3.zero;
            vessel.body.position=at.U()+Vector3.up*vessel.FloatHeight;
            vessel.body.rotation=Quaternion.Euler(0,heading,0);
            sim.Throttle=sim.Rudder=0;
            Physics.SyncTransforms();previous=vessel.Pose;
        }
        // Host, once a tick, after the gear. pose: the hull.
        void StepTutorial(Frame pose)
        {
            if(!Teaching)return;
            int at=tutorial.At;                       // The step before this tick.
            tutorial.Step(pose);
            if(tutorial.At>at)Chime();
            if(!tutorial.Finished)return;
            tutorialEnd=Time.unscaledTime+30;
            PlayerPrefs.SetInt(TutorialPref,PlayerPrefs.GetInt(TutorialPref,0)|1<<(int)tutorial.Kind);PlayerPrefs.Save();
        }
        // The step at the top right, with a marker where to do it. w: screen width in readout units.
        void TutorialHud(float w)
        {
            if(!TutorialShown)return;
            float x=w-ShipWidth-18,y=ColumnTop-TutorialRoom; // Top left of the card.
            Tile(x,y,ShipWidth,TutorialCard,tutorial.Finished?"Tutorial done":$"{tutorial.At+1}/{tutorial.Steps.Length}   {tutorial.Now.Goal}",honey,
                tutorial.Finished?DeckIcon.Check:DeckIcon.None,18);
            if(!string.IsNullOrEmpty(TutorialNote))Tile(x,y+TutorialCard+5,ShipWidth,TutorialFact,TutorialNote,paper,DeckIcon.None,15);
            if(!tutorial.Finished && tutorial.Now.Pin?.Invoke() is V pin)PinWorld(display.Hull.World(pin).U(),"Here",honey);
        }
        // The menu's board for one tutorial.
        void LessonBoard(string text,TutorialKind kind)
        {
            if(Press(Learned(kind)?text+"  ·  done":text,MenuLook.Orange))Begin(()=>HostTutorial(kind));
        }
    }
}
