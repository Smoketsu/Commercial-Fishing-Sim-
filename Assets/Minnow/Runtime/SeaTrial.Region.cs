using UnityEngine;

namespace Minnow
{
    // The coast of the region the company sails in. The host and every guest take the region from the same signed contract.
    public sealed partial class SeaTrial
    {
        public Material[] bellSurfaces; // Textures of Bell Quay, set when the scene is generated. Older scenes get flat colours.
        public Material[] needleSurfaces; // The same for Needle Sound, in the order of NeedleArt.Surfaces.
        MonoBehaviour coast;            // The coast on show: a BellPractice or a NeedleView. Null in Gull Inlet.
        RegionId coastOf;               // Region that coast was built for. Gull Inlet when there is none.
        // Called every frame. Gull Inlet is part of the scene and hides itself in InletView.
        void ShowRegion()
        {
            if(coastOf!=Region.Now.Id)
            {
                if(coast)Destroy(coast.gameObject);
                coastOf=Region.Now.Id;
                coast=coastOf switch
                {
                    RegionId.BellBank=>BellPractice.Visit(ocean,eyes,bellSurfaces),
                    RegionId.NeedleSound=>NeedleView.Visit(needleSurfaces),
                    _=>null
                };
            }
            if(coast is BellPractice bell && bell)bell.Present(latest.Tick*Motor.Dt,latest.Hull.Origin,EnvironmentGain);
        }
        // Host only. Stops the boat at reefs, needles and marks. The shore itself has collision shapes.
        void KeepOffShoals(Frame pose)
        {
            if(Region.Now.Id==RegionId.GullInlet)return;
            var way=vessel.body.linearVelocity;
            var clear=Region.Fend(pose.Origin,way.N(),Deck.Big?3.5f:3).U();
            vessel.body.linearVelocity=new Vector3(clear.x,way.y,clear.z);
        }
    }
}
