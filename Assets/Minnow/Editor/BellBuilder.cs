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
            b.portSurfaces=BellSurfaceBake.Build();
            b.ship=srcTrial.vessel;b.view=srcTrial.view;b.ocean=srcTrial.ocean;b.eyes=srcTrial.eyes;
            var h=srcTrial.harbor;h.gameObject.SetActive(true);h.name="Bell Quay / buyer";
            BoatBuilder.PlainFenders(h);                 // Gull Inlet's detailed quay is not in this scene.
            // BellArt draws timber and concrete here. The filling goes, and the pier's separate collision stays.
            h.Find("Quay").GetComponent<Renderer>().enabled=false;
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
