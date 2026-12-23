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
        // Makes the prefab with the front of Bell Bank's pier, from Gull Inlet's quay models, and the decals of the whole port. The solid edge is at the same place in both.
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
            Decals(root);
            // levels hides the whole front at a distance. saved is the finished prefab.
            var levels=root.gameObject.AddComponent<LODGroup>();
            levels.SetLODs(new[]{new LOD(.12f,root.GetComponentsInChildren<Renderer>())}); // Hidden below 12% of the screen's height, some 250 m away.
            levels.RecalculateBounds();
            var saved=PrefabUtility.SaveAsPrefabAsset(root.gameObject,TrialBuilder.Dir+"/BellPier.prefab");
            Object.DestroyImmediate(root.gameObject);
            if(!saved)throw new InvalidOperationException("Bell Bank pier save failed");
            return saved;
        }
        // Lettering, painted lines, rust, cracks and dirt, projected onto what BellArt and BellPort draw. Tools/BellDecals/draw.py makes the pictures.
        // Lettering and surface marks are always decals, never 3D shapes. root: the pier prefab. Positions are metres from Harbor.Berth.
        static void Decals(Transform root)
        {
            const string art="Assets/Minnow/Art/BellDecals/";
            // name: picture. at: middle of the marked surface. into: direction into it. up: top of the picture. w, h: size.
            // far: how far off it still shows. shine: 0 is matt, 1 is a mirror, the same for every use of one picture. across, down: how often the picture repeats.
            void Mark(string name,Vector3 at,Vector3 into,Vector3 up,float w,float h,float far,float shine=.25f,float depth=.2f,float across=1,float down=1)
            {
                string path=TrialBuilder.Dir+"/BellDecal-"+name+".mat";
                var m=AssetDatabase.LoadAssetAtPath<Material>(path);
                if(!m){m=new Material(Shader.Find("HDRP/Decal"));AssetDatabase.CreateAsset(m,path);}
                var picture=AssetDatabase.LoadAssetAtPath<Texture2D>(art+name+".png");
                if(!picture)throw new InvalidOperationException("Missing "+art+name+".png");
                m.SetTexture("_BaseColorMap",picture);
                m.SetFloat("_DecalBlend",1);                               // Full strength. The picture's own alpha says where.
                m.SetFloat("_AffectNormal",0);                             // Keeps the grain of the boards and concrete below.
                m.SetFloat("_Metallic",0);m.SetFloat("_Smoothness",shine);
                UnityEngine.Rendering.HighDefinition.HDMaterial.ValidateMaterial(m);EditorUtility.SetDirty(m);
                var go=new GameObject("Decal "+name);
                go.transform.SetParent(root,false);
                go.transform.localPosition=at;go.transform.localRotation=Quaternion.LookRotation(into,up);
                var decal=go.AddComponent<UnityEngine.Rendering.HighDefinition.DecalProjector>();
                decal.material=m;decal.pivot=Vector3.zero;decal.size=new Vector3(w,h,depth); // depth reaches half in front of the surface, half behind.
                decal.uvScale=new Vector2(across,down);decal.drawDistance=far;
            }
            // Marks the ground. x, z: middle. yaw: turn of the picture, degrees. y: height of the surface.
            void Ground(string name,float x,float z,float yaw,float w,float h,float shine=.25f,float across=1,float down=1,float y=.65f)=>
                Mark(name,new Vector3(x,y,z),Vector3.down,Quaternion.Euler(0,yaw,0)*Vector3.forward,w,h,220,shine,.16f,across,down);
            // The shed's front stands at x -35, and its sign's board ends at x -34.595.
            Mark("Sign",new Vector3(-34.6f,4.97f,-9),Vector3.left,Vector3.up,4.3f,1.31f,900,.35f,.1f);
            Mark("Peel",new Vector3(-34.96f,1.66f,-9.06f),Vector3.left,Vector3.up,12.8f,2,300);
            Ground("Slab",-26.75f,0,0,20.4f,34,across:4,down:6);
            foreach(float z in new[]{4.55f,7.45f})Ground("Line",-23.1f,z,0,13,.1f);           // Edges of the cart's lane.
            Ground("KeepClear",-20.2f,6,-90,2.3f,.58f);
            Ground("Tracks",-24,6.1f,0,12.5f,1.5f);Ground("Tracks",-26.5f,2.6f,24,10,1.5f);
            Ground("Oil",-19.6f,11.6f,40,1.7f,1.5f,.55f);Ground("Oil",-28.4f,1.1f,160,1.2f,1.3f,.55f);Ground("Oil",-14.4f,-1.4f,75,1,1,.55f,y:Quayside.Top);
            Ground("Puddle",-22.6f,-5.2f,10,3.4f,2.3f,.9f);Ground("Puddle",-30,-1.6f,120,2.4f,1.8f,.9f);Ground("Puddle",-18.6f,-13.4f,200,2.2f,1.7f,.9f);
            // The lighthouse. axis: its middle at the water. Its wall is 2.2 m from there below the gallery and 3.3 m lower down.
            var axis=new Vector3(-71,0,65);
            void Tower(string name,float turn,float y,float radius,float w,float h) // turn: degrees round it. y: middle. w, h: size.
            {
                var away=Quaternion.Euler(0,turn,0)*Vector3.forward;             // Straight out from the wall.
                Mark(name,axis+away*radius+Vector3.up*y,-away,Vector3.up,w,h,600,depth:.7f);
            }
            for(int i=0;i<9;i++)Tower("Rust",i*40+7,24-i%3*.14f,2.2f,.55f+i%2*.2f,1.3f+i%3*.28f);
            for(int i=0;i<5;i++)Tower("Crack",i*72+24,8.4f+i*37%5*.9f,3.25f,.7f,1.6f);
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
