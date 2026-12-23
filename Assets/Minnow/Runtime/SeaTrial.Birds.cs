using UnityEngine;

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
            if(local==null || latest.Tick==0 || latest.RecoveryClock.Active){if(birdView)birdView.gameObject.SetActive(false);return;}
            int seed=board?.Last?.Seed ?? 0;                                     // Guests have it from the company's report.
            if(birdLife==null || !birdLife.Matches(Region.Now.Id,seed))birdLife=new BirdLife(Region.Now.Id,seed);
            if(!birdView)birdView=new GameObject("Birds").AddComponent<BirdView>();
            birdView.gameObject.SetActive(true);
            float t=latest.Tick*Motor.Dt;                                        // Time of the newest snapshot, seconds.
            birdTime=Mathf.Clamp(birdTime+Time.deltaTime,t,t+2*Motor.Dt);
            birdView.Show(birdLife,birdTime,eyes.transform.position,latest.Hull.Origin,ocean,inlet && inlet.lowDetail);
        }
    }
}
