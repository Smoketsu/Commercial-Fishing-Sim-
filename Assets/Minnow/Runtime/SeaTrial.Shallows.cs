using System;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The depth sounder that comes up near shore, its alarm, and the test tool that puts the boat aground.
    // Each player works this out from the boat's position, so it needs no network message. The rules are in Core/Shoals.cs.
    public sealed partial class SeaTrial
    {
        bool shoalWarned;      // The alarm has sounded for this shoal. Clears in deep water.
        bool onBottom;         // The boat was on the bottom when the last snapshot was checked.
        float bottomQuiet;     // Unscaled time before which another strike makes no sound.

        // notice: draws one line of the warning strip from text, color and a bar from 0 to 1, or -1 for no bar.
        void DepthNotice(Action<string,Color,float> notice)
        {
            if(TowNotice(out string tow)){notice(tow,honey,-1);return;}
            float under=Shoals.Under(latest.Hull,Soundings.Depth,out float ahead); // Metres under the keel now, and on this course.
            if(Shoals.Touches(latest.Hull,Soundings.Depth,out _))
            {
                bool call=CanCallTow(latest.Get(Me));                 // Would the O key bring the launch now?
                string hint=HardAground?call?" · O  Call a tow":Tow.Stage==TowStage.Leaving?" · Wait for the launch to clear":"":
                    call?" · Go astern, or O  Call a tow":" · Go astern"; // What the crew can do about it.
                notice((HardAground?"Hard aground":"Aground")+hint,signalRed,-1);
                return;
            }
            if(ahead>=Shoals.Shallow)return;
            bool red=ahead<Shoals.Shoaling;
            string course=ahead<under-.5f?red?" · Shore ahead, turn or stop":" · Shoaling ahead":"";
            notice($"Depth · {under:F1} m under keel{course}",red?signalRed:honey,Mathf.Clamp01(under/Shoals.Shallow));
        }
        // Once for every new snapshot at sea.
        void DepthSounds(Snapshot next)
        {
            bool down=Shoals.Touches(next.Hull,Soundings.Depth,out _);
            Shoals.Under(next.Hull,Soundings.Depth,out float ahead);
            if(down && !onBottom && Time.unscaledTime>=bottomQuiet)
            {
                PrepareDangerAudio();
                warning.PlayOneShot(crash,.8f);Caption("Keel strikes bottom",2);
                bottomQuiet=Time.unscaledTime+3;
            }
            else if(!down && ahead<Shoals.Shoaling && !shoalWarned)
            {
                PrepareDangerAudio();
                warning.PlayOneShot(horn,.4f);Caption("Depth alarm",2);
                shoalWarned=true;
            }
            if(ahead>=Shoals.Shallow)shoalWarned=false;
            onBottom=down;
        }

        // Practice and test companies only, like Drill. Carries the boat forward to the first natural shore ahead and beaches her bow.
        // False when no beach lies within 1500 m ahead, a quay does, or she is already waiting for a tow.
        public bool Strand()
        {
            if(returnClock.Active || !net.IsHost || !Sailing || sim.Held || sim.Tug.Stage!=TowStage.None || company!=null && !company.Book.Testing || local==null)return false;
            var f=vessel.Pose;
            V way=Soundings.Unit(f.Heading);                     // Level direction the bow points.
            V bow=way*Hydro.Sample(9).Z;                         // From the middle of the boat to her front buoyancy probes.
            for(float d=0;d<1500;d+=.25f)
            {
                V at=Fishery.Flat(f.Origin)+way*d;
                float water=sim.Bottom(at+bow);
                if(water<=0)return false;
                if(water>.3f)continue;
                vessel.body.linearVelocity=vessel.body.angularVelocity=Vector3.zero;
                vessel.body.position=at.U()+Vector3.up*vessel.FloatHeight;
                vessel.body.rotation=Quaternion.Euler(0,f.Heading,0);
                sim.Throttle=sim.Rudder=0;
                Physics.SyncTransforms();previous=vessel.Pose;
                return true;
            }
            return false;
        }
    }
}
