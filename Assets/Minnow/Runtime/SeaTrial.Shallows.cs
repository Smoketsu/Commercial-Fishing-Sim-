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

        int keelTick=-1,keelEpoch; // Snapshot that keel was worked out for.
        (float Under,float Ahead,bool Touch,float End) keel;

        // What lies under the boat in a snapshot. Looked up once for each one, however often it is asked for.
        // Under: metres below the keel. Ahead: the least on this course. Touch: on the bottom. End: negative when the stern touches.
        (float Under,float Ahead,bool Touch,float End) Keel(Snapshot n)
        {
            if(n.Tick==keelTick && n.Epoch==keelEpoch)return keel;
            keelTick=n.Tick;keelEpoch=n.Epoch;
            float under=Shoals.Under(n.Hull,Soundings.Depth,out float ahead);
            bool touch=Shoals.Touches(n.Hull,Soundings.Depth,out V where);
            return keel=(under,ahead,touch,where.Z);
        }
        // notice: draws one line of the warning strip from text, color and a bar from 0 to 1, or -1 for no bar.
        void DepthNotice(Action<string,Color,float> notice)
        {
            if(TowNotice(out string tow)){notice(tow,honey,-1);return;}
            var (under,ahead,touch,end)=Keel(latest);
            string advice=Shoals.Advice(HardAground,touch,end,CanCallTow(latest.Get(Me)),Tow.Stage==TowStage.Leaving);
            if(advice!=null){notice(advice,signalRed,-1);return;}
            if(ahead>=Shoals.Shallow)return;
            bool red=ahead<Shoals.Shoaling;
            string course=ahead<under-.5f?red?" · Shore ahead, turn or stop":" · Shoaling ahead":"";
            notice($"Depth · {under:F1} m under keel{course}",red?signalRed:honey,Mathf.Clamp01(under/Shoals.Shallow));
        }
        // Once for every new snapshot at sea.
        void DepthSounds(Snapshot next)
        {
            var (_,ahead,down,_)=Keel(next);
            if(down && !onBottom && Time.unscaledTime>=bottomQuiet)
            {
                PrepareDangerAudio();
                warning.PlayOneShot(library["Scrape"],.8f);Caption("Keel strikes bottom",2);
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

        // Practice and test companies only, like Drill. Carries the boat forward to the first natural shore ahead and digs her bow in, as a hard strike does.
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
                if(water>Shoals.Beached)continue;
                vessel.body.linearVelocity=vessel.body.angularVelocity=Vector3.zero;
                vessel.body.position=at.U()+Vector3.up*vessel.FloatHeight;
                vessel.body.rotation=Quaternion.Euler(0,f.Heading,0);
                sim.Throttle=sim.Rudder=0;sim.DigIn(at); // Without this the slope pushes her off again.
                Physics.SyncTransforms();previous=vessel.Pose;
                return true;
            }
            return false;
        }
    }
}
