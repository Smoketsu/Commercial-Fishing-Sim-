using UnityEngine;

namespace Minnow
{
    // The coast of the region the company sails in. The host and every guest take the region from the same signed contract.
    public sealed partial class SeaTrial
    {
        public Material[] bellSurfaces; // Textures of Bell Quay, set when the scene is generated. Older scenes get flat colours.
        public Material[] needleSurfaces; // The same for Needle Sound, in the order of NeedleArt.Surfaces.
        public Material[] shelfSurfaces; // The same for the White Shelf, in the order of WhiteShelfArt.Surfaces, and last the scanned rock's.
        public TextAsset shelfScans;     // Shapes of the White Shelf's scanned rock. Null in older scenes, which show plain rock there.
        MonoBehaviour coast;            // The coast on show: a BellPractice, a NeedleView or a ShelfView. Null in Gull Inlet.
        NeedleView needle;             // Needle Sound's coast, once built. Hidden between trips, because building its meshes takes long enough to notice.
        ShelfView shelf;               // The White Shelf's coast, kept the same way.
        RegionId coastOf;               // Region that coast was built for. Gull Inlet when there is none.
        float coastRetry;               // Unscaled game time before which the next coast is not tried again, seconds. 0 unless building one failed.
        // Where the boat is. Between trips every company lies in Gull Inlet, whose quay has the shops. b: the company.
        static RegionId Waters(Company b)=>b.Stage==TripStage.Sailing?b.Contract.Region:RegionId.GullInlet;
        // The crew may be on its way to this region, so have its coast ready. Does nothing for a coast that is quick to build or already there.
        void Expect(RegionId region)
        {
            if(region==RegionId.IceStrait)ExpectIceCoast();
            else if(region==RegionId.NeedleSound && !needle)NeedleView.Prepare();
            else if(region==RegionId.WhiteShelf && !shelf)ShelfView.Prepare(shelfScans);
        }
        // Called every frame. Gull Inlet is part of the scene and hides itself in InletView.
        void ShowRegion()
        {
            if(coastOf!=Region.Now.Id && Time.unscaledTime>=coastRetry)
            {
                coastRetry=Time.unscaledTime+5; // Stands only if something below fails.
                if(needle)needle.gameObject.SetActive(Region.Now.Id==RegionId.NeedleSound);
                if(shelf)shelf.gameObject.SetActive(Region.Now.Id==RegionId.WhiteShelf);
                if(coast && coast!=needle && coast!=shelf)Destroy(coast.gameObject); // Bell Bank's sounds would not start again after hiding.
                coast=Region.Now.Id switch
                {
                    RegionId.BellBank=>BellPractice.Visit(ocean,eyes,bellSurfaces),
                    RegionId.NeedleSound=>needle?needle:needle=NeedleView.Visit(needleSurfaces),
                    RegionId.WhiteShelf=>shelf?shelf:shelf=ShelfView.Visit(shelfSurfaces,shelfScans),
                    _=>null
                };
                coastOf=Region.Now.Id;coastRetry=0;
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
