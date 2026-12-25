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
                Put("DockCrane",-61.67f,-110.68f);
                Put("DockCrane",-35.03f,-81.37f,yaw:185); // Across the dock, facing the first one.
                Put("TimberHoist",-77,-109.52f);
                Put("IceShed",-88.89f,-83.24f);
                Put("DockForklift",-54.53f,-89.11f);
                Put("NetHeap",-50.65f,-105.64f); // Its see-through netting is a second file, NetHeap-Net.fbx, which AstraModels adds.
                Put("HoseReel",-43.45f,-109.55f);
                // Four pallets high. sunk hides the lowest one in the deck's boards, which leaves three.
                const float sunk=-.157f;
                Put("PalletStack",-84.17f,-81.51f);
                Put("PalletStack",-82.61f,-81.58f,sunk,184);
                Put("PalletStack",-80.62f,-47.94f,sunk,179);
                Put("PalletStack",-37.79f,-110.67f,sunk,7,mirror:true);
                Put("PalletStack",-65.41f,-88.15f,sunk,177,mirror:true);
                // Where SoundingArt has three totes on each other. Every second one is turned round, and every third one mirrored, so that no two neighbors match.
                var totes=new[]{ // x and z as in Put, then yaw.
                    (-56.62f,-48.33f,-1f),(-69,-82.38f,3),(-68.96f,-81.26f,3),(-58.03f,-108.07f,-2),(-56.71f,-107.96f,-4),(-56.76f,-106.82f,-4),
                    (-29.25f,-85.04f,5),(-27.95f,-85.12f,2),(-31.83f,-83.77f,4),(-27.9f,-84,2),(-89.97f,-105.68f,-5),(-91.4f,-104.67f,-5),(-90.08f,-104.56f,-5),
                    (-79.35f,-88.22f,6),(-78.01f,-88.37f,3),(-77.95f,-87.19f,4),(-24.29f,-108.25f,-5),(-25.69f,-107.16f,-4),(-24.33f,-107.09f,-2)};
                for(int i=0;i<totes.Length;i++)
                    Put("ToteStack",totes[i].Item1,totes[i].Item2,yaw:totes[i].Item3+i%2*180,mirror:i%3==0,far:.01f);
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
