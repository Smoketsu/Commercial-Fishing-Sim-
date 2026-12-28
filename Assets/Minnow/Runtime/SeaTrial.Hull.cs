using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Dents in the hull. The host turns collisions into hits, and every player's game draws the same dents from them.
    // Core/HullBlows keeps the list, and Core/HullDamage bends the plating.
    public sealed partial class SeaTrial
    {
        HullBlows blowsSeen;      // Guest: the newest list, null before the first.
        int blowsEpoch=-1;        // Guest: trial it belongs to.
        int blowsSent;            // Host: revision in the last packet.

        // Marks on the hull now. Null when nothing has been hit.
        HullBlows Blows=>net.IsServer?sim.Blows:blowsEpoch==latest.Epoch?blowsSeen:null;

        void ForgetBlows(){blowsSeen=null;blowsEpoch=-1;}
        // Host, from the physics step. hit: made by Vessel from a collision. True when it left a dent.
        bool HullStruck(HullHit hit)=>net.IsServer && running && Sailing && sim.Strike(hit);
        // Host, once a tick.
        void ShareBlows()
        {
            bool fresh=blowsSent!=sim.Blows.Revision; // Something changed. Otherwise repeat once a second for late joiners.
            if(!fresh && (sim.Blows.Hits.Count==0 || tick%50!=7))return;
            blowsSent=sim.Blows.Revision;
            if(net.ConnectedClientsIds.Count>1)local.HullRpc(sim.Blows.Write(epoch),fresh); // Before the sound, so that nothing wrong with it can hold this up.
            if(fresh && sim.Blows.Hits.Count>0)HearBlow();
        }
        // fresh: it just happened, so it can be heard.
        public void ReadBlows(byte[] data,bool fresh)
        {
            if(net.IsServer)return;
            var next=HullBlows.Read(data,out int age); // age: the trial it belongs to.
            if(next==null || age<latest.Epoch || age<blowsEpoch || age==blowsEpoch && next.Revision<=blowsSeen.Revision)return;
            blowsSeen=next;blowsEpoch=age;
            if(fresh && next.Hits.Count>0)HearBlow();
        }
        // Heard all over the ship: the wheel is 24 m from the bow. Running aground can dent her too, and then the scrape is heard as well.
        void HearBlow()
        {
            if(Time.unscaledTime<bottomQuiet)return;
            PrepareDangerAudio();
            if(KrakenNow.Stage==KrakenStage.Grip){Spot("Groan",V.Zero,1,Bus.Gear,"The hull groans");return;} // The arm presses it in slowly.
            warning.PlayOneShot(crash,.8f);
            // Those two tell the crew more, so they stay on screen.
            if(Time.unscaledTime>=captionEnd || caption!="Depth alarm" && caption!="Keel strikes bottom")Caption("Hull struck",2);
            bottomQuiet=Time.unscaledTime+3;
        }
    }
}
