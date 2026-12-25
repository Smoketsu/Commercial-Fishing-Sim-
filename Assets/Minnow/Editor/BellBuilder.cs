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
            // levels hides the whole front at a distance. saved is the finished prefab.
            var levels=root.gameObject.AddComponent<LODGroup>();
            levels.SetLODs(new[]{new LOD(.12f,root.GetComponentsInChildren<Renderer>())}); // Hidden below 12% of the screen's height, some 250 m away.
            levels.RecalculateBounds();
            Yard(root); // After the front's LODGroup, so the crane and the lamps stay when the front is hidden.
            // The laid-up seiner on her keel timbers in the yard, chart 181 east and 338 north. Her heights are above the sea, so y is 0. seen: hides her below half a percent of the screen's height.
            var seen=new GameObject("LaidUpSeiner").AddComponent<LODGroup>(); // After the front's LODGroup, so that she stays when the front is hidden.
            seen.transform.SetParent(root,false);
            seen.SetLODs(new[]{new LOD(.005f,AstraModels.Place("LaidUpSeiner",seen.transform,new Vector3(181-225,0,338-300)).GetComponentsInChildren<Renderer>())});
            seen.RecalculateBounds();
            Decals(root);AssetDatabase.SaveAssets(); // After the LODGroup, so the sign and lighthouse marks stay when the front is hidden.
            var saved=PrefabUtility.SaveAsPrefabAsset(root.gameObject,TrialBuilder.Dir+"/BellPier.prefab");
            Object.DestroyImmediate(root.gameObject);
            if(!saved)throw new InvalidOperationException("Bell Bank pier save failed");
            return saved;
        }
        // The gear on the concrete behind the planks, from Tools/Quay. root: the pier prefab.
        static void Yard(Transform root)
        {
            const float ground=.65f;                      // Top of the concrete above the water.
            var gear=new GameObject("Yard gear").transform;
            gear.SetParent(root,false);
            // name: model. e, n: where it stands on the chart. y: height above the water. yaw: degrees.
            Transform Put(string name,float e,float n,float y=ground,float yaw=0)=>AstraModels.Place(name,gear,new Vector3(e-225,y,n-300),yaw);
            for(int i=0;i<4;i++)for(int j=0;j<2;j++)      // Fish tubs in rows, up to three high. The sorter works at the single one, which is open.
                for(int k=0,high=i==3?j==0?2:1:1+(i+j)%3;k<high;k++)
                    Put(i==3&&j==1?"FishTubOpen":k==2?"FishTubBlue":"FishTub",194+1.62f*i,286+4*j,ground+k*.86f,(i*7+j*3+k*5)%4-1.5f+(k%2==1?180:0));
            foreach(float n in new[]{285,315})Put("YardLight",204,n);
            foreach(float n in new[]{285,297,300,314})Put("WallLight",n<299?190.45f:186.45f,n);
            Put("BellCrane",202,312);
            Put("DunnageBed",206,310);
            Put("BellSteps",192,308.12f);
            Put("BellSpout",198,306,ground+.45f);         // High enough that the worker behind the cart walks under its strips.
            Put("PalletPile",193,313);
            Put("HoseCoil",196,313,yaw:200);
            for(int j=0;j<10;j++)Put("QuayTyre",167+4*j,283,.1f,90); // Fenders on the south wall.
            // The tub on the crane's hook hangs from root itself, where BellYard finds it by name and moves it.
            var lifted=AstraModels.Place("FishTubSling",root,new Vector3(206-225,BellShift.Tub,310-300));
            // The ice cart that a worker pushes, moved the same way. Its model measures height from the water.
            var trolley=AstraModels.Place("IceCart",root,new Vector3(BellShift.Cart(0)-225,0,306-300));
            var looks=new System.Collections.Generic.List<Renderer>(gear.GetComponentsInChildren<Renderer>());
            looks.AddRange(lifted.GetComponentsInChildren<Renderer>());looks.AddRange(trolley.GetComponentsInChildren<Renderer>());
            var levels=gear.gameObject.AddComponent<LODGroup>();
            levels.SetLODs(new[]{new LOD(.05f,looks.ToArray())}); // Hidden below 5% of the screen's height, some 700 m away.
            levels.RecalculateBounds();
        }
        // Lettering, painted lines, rust, cracks and dirt: flat see-through pictures a few millimetres in front of what BellArt and BellPort draw.
        // Lettering and surface marks are always pictures, never 3D shapes. Tools/BellDecals/draw.py makes them.
        // HDRP's decal projectors also painted the moving cart and cost .6 to .8 ms a frame on an RTX 3060, so these are plain cards.
        // root: the pier prefab. Positions are metres from Harbor.Berth.
        static void Decals(Transform root)
        {
            const string art="Assets/Minnow/Art/BellDecals/";
            // name: picture. at: its middle. into: direction into the surface. up: top of the picture. w, h: size.
            // shine: 0 is matt, 1 is a mirror. across, down: how often the picture repeats. All three are shared by every use of one picture.
            void Mark(string name,Vector3 at,Vector3 into,Vector3 up,float w,float h,float shine=.25f,float across=1,float down=1)
            {
                string path=TrialBuilder.Dir+"/BellMark-"+name+".mat";
                var m=AssetDatabase.LoadAssetAtPath<Material>(path);
                if(!m){m=new Material(Shader.Find("HDRP/Lit"));AssetDatabase.CreateAsset(m,path);}
                var picture=AssetDatabase.LoadAssetAtPath<Texture2D>(art+name+".png");
                if(!picture)throw new InvalidOperationException("Missing "+art+name+".png");
                m.SetTexture("_BaseColorMap",picture);m.SetTextureScale("_BaseColorMap",new Vector2(across,down));
                m.SetFloat("_Smoothness",shine);
                m.SetFloat("_SurfaceType",1);m.SetFloat("_BlendMode",0);   // See-through, with ordinary blending.
                m.SetFloat("_EnableBlendModePreserveSpecularLighting",0);  // Otherwise the clear parts shine too.
                // Drawn before mist and rain (-40 and -20), which then cover the marks too. Slab wear lies lowest, then yellow paint, then the rest.
                m.SetFloat("_TransparentSortPriority",name=="Slab"?-50:name=="Line"||name=="KeepClear"?-49:-48);
                UnityEngine.Rendering.HighDefinition.HDMaterial.ValidateMaterial(m);EditorUtility.SetDirty(m);
                var card=GameObject.CreatePrimitive(PrimitiveType.Quad);   // One flat rectangle, seen from the front only.
                card.name="Mark "+name;
                Object.DestroyImmediate(card.GetComponent<Collider>());
                card.transform.SetParent(root,false);
                card.transform.localPosition=at;card.transform.localRotation=Quaternion.LookRotation(into,up);
                card.transform.localScale=new Vector3(w,h,1);
                var look=card.GetComponent<MeshRenderer>();
                look.sharedMaterial=m;look.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            // Marks the ground. x, z: middle. yaw: turn of the picture, degrees. y: height of the card. The yard's top is at .65.
            void Ground(string name,float x,float z,float yaw,float w,float h,float shine=.25f,float across=1,float down=1,float y=.658f)=>
                Mark(name,new Vector3(x,y,z),Vector3.down,Quaternion.Euler(0,yaw,0)*Vector3.forward,w,h,shine,across,down);
            // The shed's boards stand at x -35 and only their joints reach -34.98, and its sign's board ends at x -34.595.
            Mark("Sign",new Vector3(-34.588f,4.97f,-9),Vector3.left,Vector3.up,4.3f,1.31f,.35f);
            Mark("Peel",new Vector3(-34.993f,1.66f,-9.06f),Vector3.left,Vector3.up,12.8f,2);
            Ground("Slab",-26.75f,0,0,20.4f,34,across:4,down:6,y:.654f);
            foreach(float z in new[]{4.55f,7.45f})Ground("Line",-23.1f,z,0,13,.1f);           // Edges of the cart's lane.
            Ground("KeepClear",-20.2f,6,-90,2.3f,.58f);
            Ground("Tracks",-24,6.1f,0,12.5f,1.5f);Ground("Tracks",-26.5f,2.6f,24,10,1.5f);
            Ground("Oil",-19.6f,11.6f,40,1.7f,1.5f,.55f);Ground("Oil",-28.4f,1.1f,160,1.2f,1.3f,.55f);Ground("Oil",-14.4f,-1.4f,75,1,1,.55f,y:Quayside.Top+.01f);
            Ground("Puddle",-22.6f,-5.2f,10,3.4f,2.3f,.6f);Ground("Puddle",-30,-1.6f,120,2.4f,1.8f,.6f);Ground("Puddle",-18.6f,-13.4f,200,2.2f,1.7f,.6f);
            // The lighthouse stands 71 m west and 65 m north. BellArt.Tower builds it with 32 flat sides, and each mark fits on one side.
            // side: 0 to 31, clockwise from north, 8 faces the sea. y: middle. low, lowR, top, topR: heights and radii of that part of the wall. h: mark's height.
            void Tower(string name,int side,float y,float low,float lowR,float top,float topR,float h)
            {
                const float half=Mathf.PI/32;                                  // Half of one side's angle.
                float slope=(lowR-topR)/(top-low),r=lowR-(y-low)*slope;        // How much the wall leans in, and its radius here.
                var away=Quaternion.Euler(0,(side+.5f)*11.25f,0)*Vector3.forward; // Straight out from this side.
                Mark(name,new Vector3(-71,y,65)+away*(r*Mathf.Cos(half)+.012f),-(away+Vector3.up*slope),Vector3.up,2*r*Mathf.Sin(half),h);
            }
            for(int i=0;i<13;i++)
            {
                float h=1.5f+i*5%4*.45f;                                       // Length of the streak below the gallery.
                Tower("Rust",i*5%32,24.66f-h/2,19.1f,2.56f,24.7f,2.15f,h);
            }
            for(int i=0;i<5;i++)Tower("Crack",(9+i*6)%32,8.4f+i*2%5*.9f,3.5f,3.6f,14,2.91f,1.7f);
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
