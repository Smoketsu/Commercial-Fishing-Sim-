using UnityEngine;

namespace Minnow
{
    // The coast of the region the company sails in. The host and every guest take the region from the same signed contract.
    public sealed partial class SeaTrial
    {
        public Material[] bellSurfaces; // Textures of Bell Quay, set when the scene is generated. Older scenes get flat colours.
        public Material[] needleSurfaces; // The same for Needle Sound, in the order of NeedleArt.Surfaces.
        public Material[] soundingSurfaces; // The same for The Sounding: SoundingArt.Surfaces, then SoundingLand.Surfaces.
        MonoBehaviour coast;            // The coast on show: a BellPractice, a NeedleView or a SoundingView. Null in Gull Inlet.
        NeedleView needle;             // Needle Sound's coast, once built. Hidden between trips, because building its meshes takes long enough to notice.
        SoundingView sounding;          // The Sounding's coast, kept the same way.
        float sight;                    // How far the camera sees in every other region, metres. 0 until The Sounding is first shown.
        RegionId coastOf;               // Region that coast was built for. Gull Inlet when there is none.
        // Where the boat is. Between trips every company lies in Gull Inlet, whose quay has the shops. b: the company.
        static RegionId Waters(Company b)=>b.Stage==TripStage.Sailing?b.Contract.Region:RegionId.GullInlet;
        // Called every frame. Gull Inlet is part of the scene and hides itself in InletView.
        void ShowRegion()
        {
            if(coastOf!=Region.Now.Id)
            {
                if(needle)needle.gameObject.SetActive(Region.Now.Id==RegionId.NeedleSound);
                if(sounding)sounding.gameObject.SetActive(Region.Now.Id==RegionId.TheSounding);
                if(coast && coast!=needle && coast!=sounding)Destroy(coast.gameObject); // Bell Bank's sounds would not start again after hiding.
                coastOf=Region.Now.Id;
                coast=coastOf switch
                {
                    RegionId.BellBank=>BellPractice.Visit(ocean,eyes,bellSurfaces),
                    RegionId.NeedleSound=>needle?needle:needle=NeedleView.Visit(needleSurfaces),
                    RegionId.TheSounding=>sounding?sounding:sounding=SoundingView.Visit(soundingSurfaces),
                    _=>null
                };
                // Seward's mountains stand up to 15 km off, so the camera sees farther there and the air is clearer in good weather.
                bool far=coastOf==RegionId.TheSounding;
                if(far && sight==0)sight=eyes.farClipPlane;
                if(sight>0)eyes.farClipPlane=far?SoundingView.Sight:sight;
                ocean.Clear(far?4:1);
            }
            if(coast is BellPractice bell && bell)bell.Present(latest.Tick*Motor.Dt,latest.Hull.Origin,EnvironmentGain);
        }
        // Host only. Stops the boat at reefs, needles and marks. The shore itself has collision shapes.
        void KeepOffShoals(Frame pose)
        {
            if(Region.Now.Id==RegionId.GullInlet)return;
            var way=vessel.body.linearVelocity;
            var clear=Region.Fend(pose.Origin,way.N(),Deck.Pick(3,3.5f,5),Deck.Pick(6.3f,10,18)).U();
            vessel.body.linearVelocity=new Vector3(clear.x,way.y,clear.z);
        }
    }
}
