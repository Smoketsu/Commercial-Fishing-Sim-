using System.Collections.Generic;
using UnityEngine;

namespace Minnow
{
    // The coast of the region the company sails in. The host and every guest take the region from the same signed contract.
    public sealed partial class SeaTrial
    {
        public Material[] needleSurfaces; // Textures of Needle Sound, in the order of NeedleArt.Surfaces, set when the scene is generated. Older scenes get flat colours.
        // The textures of Bell Bank, the White Shelf and The Sounding are not here, because the scene would load them at the main menu. See Kit.
        readonly Dictionary<RegionId,ResourceRequest> kits=new Dictionary<RegionId,ResourceRequest>(); // Those asked for so far, loading or loaded.
        MonoBehaviour coast;            // The coast on show: a BellPractice, a NeedleView, a ShelfView, a SoundingView or a NoioView. Null in Gull Inlet.
        NeedleView needle;             // Needle Sound's coast, once built. Hidden between trips, because building its meshes takes long enough to notice.
        ShelfView shelf;               // The White Shelf's coast, kept the same way.
        SoundingView sounding;          // The Sounding's coast, kept the same way.
        NoioView noio;                  // Noio Bay's coast, kept the same way.
        float sight;                    // How far the camera sees in every other region, metres. 0 until the first frame.
        float shoreSight;               // The same for the region that is shown.
        SurfView surfView;              // White water along that coast. Built at the first frame.
        RegionId coastOf;               // Region that coast was built for. Gull Inlet when there is none.
        float coastRetry;               // Unscaled game time before which the next coast is not tried again, seconds. 0 unless building one failed.
        // Where the boat is. Between trips every company lies in Gull Inlet, whose quay has the shops. b: the company.
        static RegionId Waters(Company b)=>b.Stage==TripStage.Sailing?b.Contract.Region:RegionId.GullInlet;
        // The crew may be on its way to this region, so have its coast ready. Does nothing for a coast that is quick to build or already there.
        void Expect(RegionId region)
        {
            if(region==RegionId.IceStrait)ExpectIceCoast();
            else if(region==RegionId.NeedleSound && !needle)NeedleView.Prepare();
            else if(region==RegionId.BellBank && coastOf!=region)
            {
                Ask(region);BellPractice.Prepare(); // The shapes don't need the textures.
            }
            else if(region==RegionId.WhiteShelf && !shelf)
            {
                if(Ask(region).isDone)ShelfView.Prepare(Kit(region)?.scans);
            }
            else if(region==RegionId.TheSounding && !sounding)
            {
                SoundingView.Prepare(); // The shapes don't need the textures.
                if(Ask(region).isDone)SoundingView.Prepare(Kit(region)?.materials,Kit(region)?.pier);
            }
            else if(region==RegionId.NoioBay && !noio){Ask(region);NoioView.Prepare();}
        }
        // Starts loading a region's textures in the background, once. When they are there, Expect goes on.
        ResourceRequest Ask(RegionId region)
        {
            if(kits.TryGetValue(region,out var load))return load;
            kits[region]=load=Resources.LoadAsync<CoastSurfaces>(CoastSurfaces.Folder+region);
            load.completed+=_=>{if(this)Expect(region);}; // The game may have closed meanwhile.
            return load;
        }
        // A region's textures. Waits for them if nobody asked early enough. Null when the scene was generated before there were any, which gives flat colours.
        CoastSurfaces Kit(RegionId region)
        {
            var kit=Ask(region).asset as CoastSurfaces;
            return kit?kit:null; // A plain null, so that ?. works.
        }
        // Called every frame. Gull Inlet is part of the scene and hides itself in InletView.
        void ShowRegion()
        {
            if(sight==0)sight=shoreSight=eyes.farClipPlane; // Here, because Gull Inlet never comes past the next line until another region has been shown.
            if(coastOf!=Region.Now.Id && Time.unscaledTime>=coastRetry)
            {
                coastRetry=Time.unscaledTime+5; // Stands only if something below fails.
                if(needle)needle.gameObject.SetActive(Region.Now.Id==RegionId.NeedleSound);
                if(shelf)shelf.gameObject.SetActive(Region.Now.Id==RegionId.WhiteShelf);
                if(sounding)sounding.gameObject.SetActive(Region.Now.Id==RegionId.TheSounding);
                if(noio)noio.gameObject.SetActive(Region.Now.Id==RegionId.NoioBay);
                if(coast && coast!=needle && coast!=shelf && coast!=sounding && coast!=noio)Destroy(coast.gameObject); // Bell Bank's sounds would not start again after hiding.
                coast=Region.Now.Id switch
                {
                    RegionId.BellBank=>BellPractice.Visit(ocean,eyes,Kit(RegionId.BellBank)?.materials,Kit(RegionId.BellBank)?.pier,view.closet),
                    RegionId.NeedleSound=>needle?needle:needle=NeedleView.Visit(needleSurfaces),
                    RegionId.WhiteShelf=>shelf?shelf:shelf=ShelfView.Visit(Kit(RegionId.WhiteShelf)?.materials,Kit(RegionId.WhiteShelf)?.scans),
                    RegionId.TheSounding=>sounding?sounding:sounding=SoundingView.Visit(Kit(RegionId.TheSounding)?.materials,Kit(RegionId.TheSounding)?.pier),
                    RegionId.NoioBay=>noio?noio:noio=NoioView.Visit(Kit(RegionId.NoioBay)?.materials),
                    _=>null
                };
                // Seward's mountains stand up to 15 km off and the Koʻolau 5 to 10 km, so the camera sees farther there and the air is clearer in good weather.
                bool far=Region.Now.Id is RegionId.TheSounding or RegionId.NoioBay;
                shoreSight=far?SoundingView.Sight:sight;
                ocean.Clear(far?4:1);
                coastOf=Region.Now.Id;coastRetry=0;
            }
            // The sea ends where the camera's sight ends. From the kraken's throw the brown ground of the sky would show below that edge.
            float now=KrakenNow.Stage==KrakenStage.Flight?Kraken.Sight:shoreSight; // How far it should see in this frame, metres.
            if(eyes.farClipPlane!=now)eyes.farClipPlane=now;
            if(coast is BellPractice bell && bell)bell.Present(latest.Tick*Motor.Dt,latest.Hull.Origin,EnvironmentGain,inlet && inlet.lowDetail);
            ShowBirds();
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
