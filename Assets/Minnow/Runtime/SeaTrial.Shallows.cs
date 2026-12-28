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
        bool bottomKnown;      // onBottom is from this trip, this boat and the right waters. Until then nothing is news.
        float bottomQuiet;     // Unscaled time before which another dent in the hull makes no sound.
        float scrapeQuiet;     // Unscaled time in seconds before which the keel does not scrape again. A dent sounds on top of it.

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
        // Adds the line about the launch, the bottom or the depth to dangers.
        void DepthNotice()
        {
            if(TowNotice(out string tow)){dangers.Add(DangerKind.Launch,Urgency.Soon,tow);return;}
            var (under,ahead,touch,end)=Keel(latest);
            string advice=Shoals.Advice(HardAground,touch,end,CanCallTow(latest.Get(Me)),Tow.Stage==TowStage.Leaving);
            if(advice!=null){dangers.Add(DangerKind.Ground,Urgency.Now,advice);return;}
            dangers.Depth(under,ahead);
        }
        // Once for every new snapshot at sea.
        void DepthSounds(Snapshot next)
        {
            var (_,ahead,down,_)=Keel(next);
            bool first=!bottomKnown; // Just joined, perhaps a boat already aground.
            bottomKnown=next.BookRevision==0 || board!=null; // A guest learns the company's boat and waters from its first report.
            if(first){onBottom=down;return;}
            if(down && !onBottom)
            {
                if(Time.unscaledTime>=scrapeQuiet)
                {
                    PrepareDangerAudio();
                    warning.PlayOneShot(library["Scrape"],.8f);
                    scrapeQuiet=Time.unscaledTime+3;
                }
                Caption("Keel strikes bottom",2); // Also when the dent it made was heard first.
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
        // False when no beach lies within 1500 m ahead, a quay does, she is already waiting for a tow, or the kraken is here.
        public bool Strand()
        {
            if(returnClock.Active || !net.IsHost || !Sailing || sim.Held || sim.Kraken.Here || sim.Tug.Stage!=TowStage.None || company!=null && !company.Book.Testing || local==null)return false;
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
