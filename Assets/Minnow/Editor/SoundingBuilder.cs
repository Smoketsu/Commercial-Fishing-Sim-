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
                // yaw: degrees about the vertical. size: how much bigger it is shown. mirror: swaps its east and west ends.
                // far: share of the screen's height below which it is hidden.
                void Put(string name,float x,float z,float y=0,float yaw=0,float size=1,bool mirror=false,float far=.005f)
                {
                    var levels=new GameObject(name).AddComponent<LODGroup>(); // A holder, because a model with a light copy has levels of its own.
                    levels.transform.SetParent(root,false);
                    var model=AstraModels.Place(name,levels.transform,new Vector3(x,y,z),yaw);
                    model.localScale=Vector3.Scale(model.localScale,new Vector3(mirror?-size:size,size,size));
                    if(model.GetComponent<LODGroup>()){Object.DestroyImmediate(levels);return;}
                    levels.SetLODs(new[]{new LOD(far,model.GetComponentsInChildren<Renderer>())});
                    levels.RecalculateBounds();
                }
                Put("OilDrums",-41.39f,-109.67f); // Three on the fish dock, beside the hose reel. The model's own bottom is at the deck's height.
                // The boats along the fish dock, with their fenders toward it. The sizes are the old boats' lengths over the model's.
                Put("DockBoatA",-74.99f,-116.05f);
                Put("DockBoatB",-55.01f,-116.12f);
                Put("DockBoatB",-35.01f,-115.81f,size:.905f,mirror:true); // Bow the other way than her neighbor's.
                Put("DockBoatB",-75.01f,-76,yaw:180,size:.955f);
                Put("DockBoatA",-54.99f,-76.42f,yaw:180,size:.798f);
                Put("DockBoatC",-35,-76.89f);
                if(!SoundingView.Whole(root.gameObject))throw new InvalidOperationException("A model of The Sounding has no mesh, or SoundingView.Models is not the number of Put lines");

                // saved: the finished prefab.
                var saved=PrefabUtility.SaveAsPrefabAsset(root.gameObject,TrialBuilder.Dir+"/SoundingGear.prefab");
                if(!saved)throw new InvalidOperationException("The Sounding's gear save failed");
                return saved;
            }
            finally{Object.DestroyImmediate(root.gameObject);} // Also after an error, so nothing stays in the open scene.
        }
    }
}
