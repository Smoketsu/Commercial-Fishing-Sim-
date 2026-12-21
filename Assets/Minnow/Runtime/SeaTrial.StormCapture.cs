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
            stormTake=false;
            ocean.CompareStormPresentation(false);
        }
    }
}
#endif
