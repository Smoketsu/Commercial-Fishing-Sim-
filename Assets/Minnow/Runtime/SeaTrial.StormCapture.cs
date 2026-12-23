#if UNITY_EDITOR
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Only available to the Editor practice host. Seed the start and then
    // let the regular input, host, presentation and physics clocks run.
    public sealed partial class SeaTrial
    {
        bool stormTake;
        public void StartStormTake(bool before,V origin,V heading)
        {
            if(!net.IsHost || !Sailing || company!=null || local==null || sim.Find(Me)<0)
                throw new System.InvalidOperationException("Wait for the practice host to board.");
            ResetTrial();
            SetOceanMode(0);
            stormTake=true;
            StopMic(); // It may already be open.
            menu=exterior=wheel=false;
            atHelm=wasLocal=true;
            yaw=0;pitch=5;fov=65;
            int slot=sim.Find(Me);
            sim.Crew[slot].Board(Deck.Pilot);
            sim.Crew[slot].Mode=Mode.Helm;
            sim.Pilot=Me;
            sim.Throttle=.52f;
            // Start inside the existing rough drill, past the scripted knock.
            sim.Risk.Practice(false);
            sim.Risk.Until=-300;
            ocean.CompareStormPresentation(before);
            ocean.Set(2,1,2);
            ocean.Front(1);
            vessel.body.rotation=Quaternion.LookRotation(heading.U());
            vessel.body.position=origin.U()+Vector3.up*(.8f+ocean.DisplayHeight(origin));
            vessel.body.linearVelocity=heading.U()*5.14f;
            previous=vessel.Pose;
        }

        int gearSlot=-1,gearSteps;
        public Watch StartGearTake(bool crewView=false)
        {
            StartStormTake(false,new V(260,0,190),V.UnitZ);
            gearSlot=sim.Join(PracticeId);
            if(gearSlot<0)throw new System.InvalidOperationException("No berth for winch operator");
            gearSteps=0;
            streams[gearSlot]=new InputWindow();
            ref var mate=ref sim.Crew[gearSlot];
            mate.Board(new V(-.78f,0,-4.12f));
            mate.Yaw=239;mate.Pitch=44;
            // Keep the normal first-person helm for the crew take.
            if(!crewView){exterior=true;yaw=23;orbitHeight=39;}
            return sim;
        }

        Command StormCommand(int seq)
        {
            if(gearSlot<0)return new Command{Seq=seq,Yaw=yaw,Pitch=pitch};
            if(sim.Crew[gearSlot].Id!=PracticeId)
                throw new System.InvalidOperationException("Practice mate left the trial");
            streams[gearSlot].Push(WakeCourse.Mate(gearSteps));
            return WakeCourse.Helm(gearSteps++,seq,yaw,pitch);
        }

        // Editor witness camera on the winch operator. Use the displayed
        // sailor and hull from the same snapshot as the captain's view.
        public void PlaceWinchCamera(Camera camera)
        {
            var mate=display.Get(PracticeId);
            if(mate.Id!=PracticeId)return; // Initial payout warm-up.
            var f=display.Hull;
            var rotation=f.Rotation.U();
            var eye=mate.World(f).U()+rotation*Vector3.up*Deck.Eye(view.heightTrial);
            camera.fieldOfView=72;
            camera.nearClipPlane=.35f; // Clear the operator's own head.
            camera.transform.SetPositionAndRotation(eye,rotation*Quaternion.Euler(29,216,0));
        }

        public void PlaceWakeCamera(Camera camera,bool detail)
        {
            var f=display.Hull;
            var horizon=Quaternion.Euler(0,f.Heading,0);
            // Follow the port corner through roll and pitch. Keep the horizon
            // level and the original wide lens for comparison with GearWake.
            Vector3 focus=detail ? f.World(new V(-1.1f,-.48f,-6.35f)).U()
                : f.Origin.U()+horizon*new Vector3(-1,0,-8);
            camera.fieldOfView=detail ? 49:61;
            var rotation=Quaternion.Euler(detail ? 36:39,f.Heading+(detail ? 34:23),0);
            camera.transform.SetPositionAndRotation(focus+rotation*Vector3.back*(detail ? 6.6f:26),rotation);
        }

        public void PlaceStormCamera(Camera other)
        {
            // Same frame as CameraPose. The second camera never drives the
            // vessel or steps the spray, audio, instruments or water clock.
            var f=display.Hull;
            var horizon=Quaternion.Euler(0,f.Heading,0);
            Vector3 focus=f.Origin.U()+Vector3.up*1.95f+horizon*Vector3.forward*.7f;
            const float lens=55;
            float distance=Mathf.Max(14.8f,8.5f/Mathf.Sin(Mathf.Deg2Rad*lens*.5f));
            other.fieldOfView=lens;
            other.transform.position=focus+Quaternion.Euler(21,f.Heading-47,0)*Vector3.back*distance;
            other.transform.LookAt(focus);
        }

        public void StopStormTake()
        {
            gearSlot=-1;
            stormTake=false;
            ocean.CompareStormPresentation(false);
        }
    }
}
#endif
