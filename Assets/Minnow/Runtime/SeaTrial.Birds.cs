using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The wild birds round the boat. Core/BirdLife.cs says where each one is, the same on the host and on every guest.
    public sealed partial class SeaTrial
    {
        BirdLife birdLife;   // The birds of this trip. Null until the first one.
        BirdView birdView;   // Draws them. Null until the first trip.
        float birdTime;      // Trip time of the drawn birds, seconds. Runs on smoothly between snapshots.
        // Called every frame, after the coast.
        void ShowBirds()
        {
            // Waiting: a guest has the first snapshot, but not yet the company's report, which names the region.
            if(local==null || latest.Tick==0 || latest.RecoveryClock.Active || ShownScreen==PortView.Waiting){if(birdView)birdView.gameObject.SetActive(false);return;}
            int seed=latest.Fishing.TripSeed;                                    // 0 between trips.
            if(birdLife==null || !birdLife.Matches(Region.Now.Id,seed))birdLife=new BirdLife(Region.Now.Id,seed);
            if(!birdView){birdView=new GameObject("Birds").AddComponent<BirdView>();birdView.Ship=view;}
            birdView.gameObject.SetActive(true);
            float t=latest.Tick*Motor.Dt;                                        // Time of the newest snapshot, seconds.
            birdTime=Mathf.Clamp(birdTime+Time.deltaTime,t,t+2*Motor.Dt);
            birdView.Schools.Clear();
            for(int i=0;i<(Region.Now.Id==RegionId.NoioBay?latest.Fishing.SchoolCount:0);i++) // Only skipjack are among them, bait has no birds.
            {
                var at=latest.Fishing.Centre(i);                                 // Middle of the school.
                int ground=0;                                                    // The one it keeps to, which is its number.
                for(int g=1;g<NoioFish.Sea.Length;g++)if(V.Distance(at,NoioFish.Sea[g].Point)<V.Distance(at,NoioFish.Sea[ground].Point))ground=g;
                birdView.Schools.Add((ground,at));
            }
            FlyRaiders();
            birdView.Show(birdLife,birdTime,eyes.transform.position,latest.Hull.Origin,ocean,inlet && inlet.lowDetail);
        }
    }
}
