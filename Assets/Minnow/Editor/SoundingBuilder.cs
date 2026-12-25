using System;
using UnityEditor;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Editor
{
    internal static class SoundingBuilder
    {
        // Makes the prefab with The Sounding's detailed models. To add one, delete the lines of SoundingArt that draw the old shape, add its triangles to
        // the count there so that nothing else changes, and add a Put here.
        // They are only for looks: SoundingWater says where hulls and swimmers stop.
        internal static GameObject Gear()
        {
            var root=new GameObject("Sounding gear").transform; // Its origin is the world's.
            try
            {
                // name: model. x, z: world metres east and north, as in the index of the exported shapes. y: metres above the sea of its origin.
                // yaw: degrees about the vertical. far: share of the screen's height below which it is hidden.
                void Put(string name,float x,float z,float y=0,float yaw=0,float far=.005f)
                {
                    var levels=new GameObject(name).AddComponent<LODGroup>(); // A holder, because a model with a light copy has levels of its own.
                    levels.transform.SetParent(root,false);
                    var model=AstraModels.Place(name,levels.transform,new Vector3(x,y,z),yaw);
                    if(model.GetComponent<LODGroup>()){Object.DestroyImmediate(levels);return;}
                    levels.SetLODs(new[]{new LOD(far,model.GetComponentsInChildren<Renderer>())});
                    levels.RecalculateBounds();
                }
                Put("OilDrums",-41.39f,-109.67f); // Three on the fish dock, beside the hose reel. The model's own bottom is at the deck's height.

                // saved: the finished prefab.
                var saved=PrefabUtility.SaveAsPrefabAsset(root.gameObject,TrialBuilder.Dir+"/SoundingGear.prefab");
                if(!saved)throw new InvalidOperationException("The Sounding's gear save failed");
                return saved;
            }
            finally{Object.DestroyImmediate(root.gameObject);} // Also after an error, so nothing stays in the open scene.
        }
    }
}
