using System;
using UnityEditor;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Editor
{
    internal static class IceBuilder
    {
        // Makes the prefab with the gear on the seaward end of Ice Strait's pier, from Gull Inlet's quay models. IceArt.PierHead draws the piles, boards, snow and icicles there.
        // Nobody walks here and hulls stop at IceStrait.Land, so the models are only for looks. Positions are metres from Harbor.Berth.
        internal static GameObject Pier()
        {
            const float deck=.65f; // Top of IceArt's pier boards above the water. The models stand on them, so the snow lies around their feet.
            const float lower=deck-Quayside.Top; // The tyres and the ladder hang from the deck's edge, which is lower here than on Gull Inlet's quay.
            const float edge=-11.3f; // Seaward face of the pier's edge beam.
            var root=new GameObject("Ice Strait pier gear").transform;
            try
            {
                // name: model. x, y, z: its origin. yaw: degrees.
                void Put(string name,float x,float y,float z,float yaw=0)=>AstraModels.Place(name,root,new Vector3(x,y,z),yaw);
                foreach(float z in new[]{-13.6f,0,6.8f,13.6f})Put("QuayTyre",edge,.1f+lower,z); // Between IceArt's piles, which stand 3.4 m apart.
                Put("QuayLadder",edge,lower,-6.8f);
                Put("QuayCratesFull",-14.9f,deck,-9.2f,90);
                for(int i=0;i<3;i++)Put("QuayCrates",-15.6f,deck,-11.4f-i,i*4-3);
                Put("QuayScale",-14.4f,deck,-5.2f);
                Put("QuayGearStand",-14.6f,deck,10.2f,84);
                for(int i=0;i<5;i++)Put("QuayTrap",-15.7f+i%2*.62f,deck+i/4*.39f,6.6f+i/2%2,i*7%5-2); // Four on the deck and one on top.
                Put("QuayRopeCoil",-13.2f,deck,2.6f);Put("QuayRopeCoil",-13.1f,deck,-10.8f,120);
                // levels hides the whole prefab at a distance. saved is the finished prefab.
                var levels=root.gameObject.AddComponent<LODGroup>();
                levels.SetLODs(new[]{new LOD(.06f,root.GetComponentsInChildren<Renderer>())}); // Hidden below 6% of the screen's height.
                levels.RecalculateBounds();
                var saved=PrefabUtility.SaveAsPrefabAsset(root.gameObject,TrialBuilder.Dir+"/IcePier.prefab");
                if(!saved)throw new InvalidOperationException("Ice Strait pier save failed");
                return saved;
            }
            finally{Object.DestroyImmediate(root.gameObject);} // Also after an error, so no half pier stays in the open scene.
        }
    }
}
