using UnityEngine;

namespace Minnow
{
    // The coast of the region the company sails in. The host and every guest take the region from the same signed contract.
    public sealed partial class SeaTrial
    {
        public Material[] bellSurfaces; // Textures of Bell Bank's gear and coast, set when the scene is generated. Older scenes get flat colours.
        BellPractice bellCoast;              // Bell Bank's coast while the company is there, otherwise null.
        // Where the boat is. Between trips every company lies in Gull Inlet, whose quay has the shops. b: the company.
        static RegionId Waters(Company b)=>b.Stage==TripStage.Sailing?b.Contract.Region:RegionId.GullInlet;
        // Called every frame. Gull Inlet is part of the scene and hides itself in InletView.
        void ShowRegion()
        {
            bool there=Region.Now.Id==RegionId.BellBank;
            if(there && !bellCoast)bellCoast=BellPractice.Visit(ocean,eyes,bellSurfaces);
            else if(!there && bellCoast){Destroy(bellCoast.gameObject);bellCoast=null;}
            if(there)bellCoast.Present(latest.Tick*Motor.Dt,latest.Hull.Origin,EnvironmentGain);
        }
        // Host only. Stops the boat at reefs and marks. The shore itself has collision shapes.
        void KeepOffShoals(Frame pose)
        {
            if(Region.Now.Id==RegionId.GullInlet)return;
            var way=vessel.body.linearVelocity;
            var clear=Region.Fend(pose.Origin,way.N(),Deck.Pick(3,3.5f,5),Deck.Pick(6.3f,10,18)).U();
            vessel.body.linearVelocity=new Vector3(clear.x,way.y,clear.z);
        }
    }
}
