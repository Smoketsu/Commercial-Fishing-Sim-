using System;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;
using Object=UnityEngine.Object;

namespace Minnow.Editor
{
    public static class BellBuilder
    {
        // Makes the prefab with the front of Bell Bank's pier, from Gull Inlet's quay models. The solid edge is at the same place in both.
        // Positions are metres from Harbor.Berth. Far away it is hidden, and BellArt's simpler front shows.
        internal static GameObject Pier()
        {
            var root=new GameObject("Bell Bank pier front").transform;
            // name: model. x, y, z: its origin. yaw: degrees.
            void Put(string name,float x,float y,float z,float yaw=0)=>AstraModels.Place(name,root,new Vector3(x,y,z),yaw);
            const float top=Quayside.Top; // Top of the planks above the water.
            for(int i=0;i<10;i++)Put(i%2==0?"QuayDeckA":"QuayDeckB",-14,0,-15.3f+i*3.4f,i/2%2*180); // Turned both ways for four looks.
            for(int i=-6;i<=6;i++)
            {
                float z=i*2.51f; // Middle of this length of the face.
                Put("QuayFace",-11.9f,0,z);
                Put(i%2==0?"QuayTyre":"QuayFender",-11.6f,i%2==0?.1f:.02f,z);
                if(i%3==0)Put("QuayPost",-11.76f,top,z,i*47%60-30);
            }
            for(int end=-1;end<=1;end+=2)
            {
                Put("QuayFace",-11.9f,0,end*16.62f);root.GetChild(root.childCount-1).localScale=new Vector3(1,1,.24f); // Last short length to the corner.
                Put("QuayBollard",-11.76f,top,end*14,end*20);
            }
            Put("QuayLadder",-11.3f,0,-12.2f);
            Put("QuayCratesFull",-15.2f,top,-6.2f,90);
            for(int i=0;i<3;i++)Put("QuayCrates",-15.7f,top,-8.6f-i,i*3-3);
            Put("QuayScale",-14.2f,top,1.5f);
            Put("QuayRopeCoil",-12.8f,top,11.4f);Put("QuayRopeCoil",-12.9f,top,-10.6f,120);
            // levels hides the whole front at a distance. saved is the finished prefab.
            var levels=root.gameObject.AddComponent<LODGroup>();
            levels.SetLODs(new[]{new LOD(.12f,root.GetComponentsInChildren<Renderer>())}); // Hidden below 12% of the screen's height, some 250 m away.
            levels.RecalculateBounds();
            var saved=PrefabUtility.SaveAsPrefabAsset(root.gameObject,TrialBuilder.Dir+"/BellPier.prefab");
            Object.DestroyImmediate(root.gameObject);
            if(!saved)throw new InvalidOperationException("Bell Bank pier save failed");
            return saved;
        }
        [MenuItem("Minnow/Practice/Build Bell Bank from Sea Trial")]
        public static void Build()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)return;
            const string src=TrialBuilder.Dir+"/SeaTrial.unity";
            if(!AssetDatabase.LoadAssetAtPath<SceneAsset>(src))throw new InvalidOperationException("Generate Sea Trial first.");
            if(!Application.isBatchMode&&!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            const string file=TrialBuilder.Dir+"/BellBank.unity"; // Replaces the last build, so tests and the menu open the new one.
            var scene=EditorSceneManager.OpenScene(src);
            if(!EditorSceneManager.SaveScene(scene,file))throw new InvalidOperationException("Cannot copy Sea Trial"); // From here on the open scene is the copy.
            SeaTrial srcTrial=null;
            foreach(var go in scene.GetRootGameObjects())if(go.TryGetComponent<SeaTrial>(out var t))srcTrial=t;
            if(!srcTrial)throw new InvalidOperationException("Missing generated trial");
            var b=new GameObject("Bell Bank • local practice").AddComponent<BellPractice>();
            var air=Object.FindFirstObjectByType<InletAtmosphere>(FindObjectsInactive.Include);
            var gulls=Object.FindFirstObjectByType<InletGulls>(FindObjectsInactive.Include);
            b.airShader=AssetDatabase.LoadAssetAtPath<Shader>("Assets/Minnow/Runtime/BellAir.shader");
            if(!air || !air.density || !air.boundsMesh || !gulls || gulls.calls==null ||
               gulls.calls.Length!=Enum.GetNames(typeof(GullCalls.Take)).Length ||
               Array.Exists(gulls.calls,clip=>!clip) || !b.airShader)
                throw new InvalidOperationException("Check BellAir.shader and regenerate Sea Trial with air and gull audio.");
            b.airNoise=air.density;b.airCube=air.boundsMesh;b.gullTakes=gulls.calls;
            b.portSurfaces=BellSurfaceBake.Build();b.pier=Pier();
            b.ship=srcTrial.vessel;b.view=srcTrial.view;b.ocean=srcTrial.ocean;b.eyes=srcTrial.eyes;
            var h=srcTrial.harbor;h.gameObject.SetActive(true);h.name="Bell Quay / buyer";
            // White-list only the existing weather, presentation and vessel roots in the copy.
            foreach(var go in scene.GetRootGameObjects())
            {
                var x=go.transform;
                if(x==b.transform||x==b.ship.transform.root||x==b.view.transform.root||x==b.eyes.transform.root||
                   x==h.root||x==b.ocean.transform.root||x==b.ocean.water.transform.root||
                   x==b.ocean.sun.transform.root||x==b.ocean.bank.transform.root)continue;
                Object.DestroyImmediate(go);
            }
            b.view.fish.Hide();
            if(!EditorSceneManager.SaveScene(scene,file))throw new InvalidOperationException("Practice scene save failed");
            Debug.Log("Local only. Open "+file+" and press Play. Sea Trial and build list unchanged.");
        }
    }
}
