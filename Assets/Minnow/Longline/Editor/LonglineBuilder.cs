using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using Object=UnityEngine.Object;

namespace Minnow.Longline.Editor
{
    public static class LonglineBuilder
    {
        const string Dir="Assets/MinnowGeneratedLongline";
        public const string Path=Dir+"/NeedleSound.unity";
        static readonly Dictionary<string,Material> paints=new Dictionary<string,Material>();
        static Material Paint(string hex)
        {
            if(paints.TryGetValue(hex,out var material))return material;
            string path=Dir+"/Enamel"+hex+".mat";
            material=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(!material){material=new Material(Shader.Find("HDRP/Lit"));AssetDatabase.CreateAsset(material,path);}
            ColorUtility.TryParseHtmlString("#"+hex,out Color color);
            material.SetColor("_BaseColor",color);
            material.SetFloat("_Smoothness",hex=="8B9C9D"?.68f:.39f);
            material.SetFloat("_Metallic",hex=="8B9C9D"?.59f:.08f);
            var tex=AssetDatabase.LoadAssetAtPath<Texture2D>(Dir+"/Salt.asset");
            material.SetTexture("_BaseColorMap",tex);EditorUtility.SetDirty(material);
            return paints[hex]=material;
        }
        static void Wear()
        {
            const string path=Dir+"/Salt.asset";
            var tex=AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if(!tex){tex=new Texture2D(128,128,TextureFormat.RGBA32,true);AssetDatabase.CreateAsset(tex,path);}
            var noise=new System.Random(16);
            for(int y=0;y<128;y++)for(int x=0;x<128;x++)
            {
                float patina=Mathf.PerlinNoise(x*.19f,y*.07f);
                float n=(float)noise.NextDouble();
                var c=Color.white*(.76f+.16f*patina+.08f*n);
                if(patina>.68f&&n>.64f)c=new Color(.75f,.46f,.32f);
                c.a=1;tex.SetPixel(x,y,c);
            }
            tex.Apply();EditorUtility.SetDirty(tex);
        }
        static float Num(string x)=>float.Parse(x,CultureInfo.InvariantCulture);
        static Vector3 Vec(string[] row,int i)=>new Vector3(Num(row[i]),Num(row[i+1]),Num(row[i+2]));
        static void Add(Transform root,string[] row)
        {
            bool rod=row[1]=="rod";
            var go=GameObject.CreatePrimitive(rod?PrimitiveType.Cylinder:row[1]=="box"?PrimitiveType.Cube:PrimitiveType.Sphere);
            var a=Vec(row,2);var b=Vec(row,5);
            go.transform.SetParent(root,false);go.transform.localPosition=rod?(a+b)*.5f:a;
            go.transform.localScale=rod?new Vector3(2*Num(row[8]),(b-a).magnitude*.5f,2*Num(row[8])):b;
            if(rod)go.transform.localRotation=Quaternion.FromToRotation(Vector3.up,b-a);
            Object.DestroyImmediate(go.GetComponent<Collider>());
            go.GetComponent<Renderer>().sharedMaterial=Paint(row[row.Length-1]);
        }
        static GameObject Save(GameObject go)
        {
            var result=PrefabUtility.SaveAsPrefabAsset(go,Dir+"/"+go.name+".prefab");
            Object.DestroyImmediate(go);if(!result)throw new InvalidOperationException("Cannot save fitting");
            return result;
        }
        [MenuItem("Minnow/Longline/Build crew test (Windows)")]
        public static void BuildCrew()
        {
            if(!System.IO.File.Exists(Path)||UnityEngine.SceneManagement.SceneManager.GetActiveScene().path!=Path||
                UnityEngine.SceneManagement.SceneManager.GetActiveScene().isDirty)
                throw new InvalidOperationException("Regenerate Needle Sound and open the saved scene first.");
            PracticeLighting.Verify();
            var result=BuildPipeline.BuildPlayer(new[]{Path},"Builds/Longline/NeedleSound.exe",
                BuildTarget.StandaloneWindows64,BuildOptions.None);
            if(result.summary.result!=UnityEditor.Build.Reporting.BuildResult.Succeeded)
                throw new InvalidOperationException("Crew test build failed.");
        }

        [MenuItem("Minnow/Longline/Generate Needle Sound practice")]
        public static void Build()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)throw new InvalidOperationException("Exit play mode first");
            if(!Application.isBatchMode&&!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            if(!(GraphicsSettings.currentRenderPipeline is HDRenderPipelineAsset))throw new InvalidOperationException("Use the HDRP project");
            if(!AssetDatabase.IsValidFolder(Dir))AssetDatabase.CreateFolder("Assets","MinnowGeneratedLongline");
            paints.Clear();Wear();
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var station=new GameObject("Needle Sound 1.6").AddComponent<LineStation>();
            var models=new Dictionary<string,GameObject>();
            var source=AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Minnow/Longline/Kit.csv");
            foreach(var line in source.text.Split('\n'))
            {
                if(string.IsNullOrWhiteSpace(line))continue;
                var row=line.Trim().Split(',');
                if(!models.TryGetValue(row[0],out var root))models[row[0]]=root=new GameObject(row[0]);
                Add(root.transform,row);
            }
            // Detailed Astra models. part: the piece it belongs to. name: model. at: where its base goes. yaw: turn, degrees.
            Transform Detail(string part,string name,Vector3 at,float yaw)
            {
                if(!models.TryGetValue(part,out var root))models[part]=root=new GameObject(part);
                return Minnow.Editor.AstraModels.Place(name,root.transform,at,yaw);
            }
            Detail("Rack","BaitTable",new Vector3(-2.02f,0,5.17f),180);       // hook rail toward the crew
            Detail("Rack","BaitTray",new Vector3(-2.03f,.903f,5.24f),0);      // on the table top
            Detail("Rack","LineControlBox",new Vector3(-1.59f,.735f,4.69f),90); // on the table's side, buttons toward the crew
            Detail("Wheel","LineHaulerWheel",Vector3.down*.228f,90);          // the piece turns about its middle, along the boat
            Detail("Weight","LineWeight",Vector3.down*.15f,0);                // the line meets it just under the steel eye
            Detail("Lever","NetLever",new Vector3(-.01f,-.112f,0),90).localScale=new Vector3(1,1.1f,1); // its plate on the box's roof, its grip at the hand
            var parts=new List<GameObject>();
            foreach(var pair in models)parts.Add(Save(pair.Value));
            station.Parts=parts.ToArray();
            station.Metal=Paint("8B9C9D");station.Ink=Paint("182C35");station.Yellow=Paint("E5AA49");
            station.Orange=Paint("E06425");station.Bait=Paint("ED8663");station.Light=Paint("DFDBBD");station.Green=Paint("657957");
            station.DeckRoot=new GameObject("B2 / transom datum").transform;
            foreach(string name in new[]{"Hull","Rack","Lead"})
                PrefabUtility.InstantiatePrefab(parts.Find(g=>g.name==name),station.DeckRoot);
            var cam=new GameObject("Deck camera"){tag="MainCamera"};
            station.Eyes=cam.AddComponent<Camera>();cam.AddComponent<AudioListener>();
            station.Eyes.nearClipPlane=.025f;station.Eyes.fieldOfView=73;
            station.WetVolume=PracticeLighting.Install(station.Eyes,Dir+"/Exposure.asset",false);
            station.FollowRig=BottomBuilder.CreateRig(true);
            station.FollowRig.Observer=station.Eyes;
            station.FollowRig.gameObject.SetActive(false);
            var water=GameObject.CreatePrimitive(PrimitiveType.Plane);water.name="ISea / practice surface";
            water.transform.localScale=new Vector3(30,1,30);water.GetComponent<Renderer>().sharedMaterial=Paint("246270");
            Object.DestroyImmediate(water.GetComponent<Collider>());station.SeaTile=water.transform;
            var peer=new GameObject("LinePeer");peer.AddComponent<NetworkObject>();peer.AddComponent<LinePeer>();
            var player=Save(peer);
            var net=new GameObject("Longline practice network");station.Transport=net.AddComponent<UnityTransport>();
            station.Net=net.AddComponent<NetworkManager>();
            station.Net.NetworkConfig=new NetworkConfig{PlayerPrefab=player,NetworkTransport=station.Transport,
                TickRate=50,ProtocolVersion=1611,EnableSceneManagement=false,ConnectionApproval=true};
            EditorUtility.SetDirty(station);EditorUtility.SetDirty(station.Net);
            if(!EditorSceneManager.SaveScene(scene,Path))throw new InvalidOperationException("Save failed");
            AssetDatabase.SaveAssets();
        }
    }
}
