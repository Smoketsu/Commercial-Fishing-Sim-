using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Dropping: on its way to the bottom while the engine stops the boat. Holding: it keeps her in place.
    public enum AnchorState : byte { Up, Dropping, Holding }

    // The hard stop and the anchor. The host decides both. Vessel.Drive turns them into forces.
    public sealed partial class Watch
    {
        const float Fall=12;                            // How fast the anchor sinks, metres a second.
        const float Still=.5f;                          // Speed below which it bites, m/s. About 1 knot.
        public AnchorState Anchored {get;private set;}  // Sent to guests in Snapshot.Anchored.
        public V AnchorAt {get;private set;}            // Where the boat is held, on flat water. Only means something while Holding.
        bool braking;                                   // The captain holds the hard stop this tick.
        public bool Horn {get;private set;}             // The captain holds the horn this tick. Sent to guests in Snapshot.Horn.
        int sinking;                                    // Ticks until the anchor reaches the bottom.
        public bool HardStop=>!Towed && (braking || Anchored==AnchorState.Dropping); // Vessel.Drive brakes the hull, but never against the launch.

        public void RaiseAnchor()=>Anchored=AnchorState.Up;
        // The captain's order from the wheel. f: the hull. Dug in, under tow or in the kraken's arm, the anchor stays aboard.
        void DropAnchor(Frame f)
        {
            if(Anchored!=AnchorState.Up || Held || Towed || Kraken.Carries)return;
            Anchored=AnchorState.Dropping;
            sinking=(int)MathF.Ceiling(Bottom(f.Origin)/Fall/Motor.Dt); // It reaches every depth, but takes longer in deep water.
        }
        bool Towed=>Tug.Stage==TowStage.Tying || Tug.Stage==TowStage.Towing;
        // Host, once a tick, after the lever moved and before anything reads it. inputs: by crew slot. f: the hull.
        void StepAnchor(Command[] inputs,Frame f)
        {
            int helm=Pilot==0?-1:Find(Pilot);           // The captain's crew slot, or -1.
            braking=helm>=0 && inputs[helm].Has(Buttons.Sprint); // At the wheel this bit is Space. Unlike Jump, it survives a late packet.
            Horn=helm>=0 && inputs[helm].Has(Buttons.Work);      // At the wheel this bit is H.
            if(Held || Towed || Kraken.Carries)RaiseAnchor();
            if(!braking && Anchored==AnchorState.Up)return;
            Throttle=0;
            if(Anchored==AnchorState.Up)return;
            Risk.Auto=0;                                // No course to hold while she lies still.
            if(sinking>0)sinking--;
            if(Anchored==AnchorState.Dropping && sinking==0 && Fishery.Flat(f.Velocity).Length()<Still)
            {
                Anchored=AnchorState.Holding;AnchorAt=Fishery.Flat(f.Origin);
            }
        }
        // Words at the wheel. They come up when the captain takes the power off, which is when they are useful.
        // speed: over the ground, m/s.
        public static string HelmPrompt(AnchorState anchor,float throttle,float speed)=>
            anchor!=AnchorState.Up?"X  Raise anchor":throttle>.05f?"":
            speed>1?"Hold Space  Hard stop     X  Drop anchor":"X  Drop anchor";
    }
}
