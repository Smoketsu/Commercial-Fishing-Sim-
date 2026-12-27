using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Minnow.Northbound;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using Object=UnityEngine.Object;

namespace Minnow.Editor
{
    // Turns the R6 FBX kit into the walkable scene. It writes only under Dir and leaves other scenes alone.
    public static class NorthboundWalkBuilder
    {
        const string Dir=TrialBuilder.Dir+"/Northbound";         // everything this builder generates
        const string Kit=Dir+"/Kit";                             // copy of the FBX kit's Full folder
        const string ScenePath=Dir+"/NorthboundWalk.unity";
        internal const string Prefab=Dir+"/Northbound ship.prefab"; // the visible ship, for the main game
        const string Model=Kit+"/Northbound-A2-R6.fbx";
        const int Swatches=256;                                  // palette width and height, one pixel per paint colour
        internal const string Exclusion="Packages/com.unity.render-pipelines.high-definition/Runtime/RenderPipelineResources/Material/MaterialWaterExclusion.mat";

        // The parts of Materials.json that are used. Names must match the file.
        [Serializable] class Slots { public Slot[] items; }
        [Serializable] class Slot
        {
            public string fbxMaterial;               // material name inside the FBX
            public Surface pbrMetallicRoughness;
            public Map normalTexture,emissiveTexture;
            public float[] emissiveFactor;           // glow colour, linear RGB
            public string alphaMode;                 // "BLEND" for the bridge glass
        }
        [Serializable] class Surface
        {
            public float metallicFactor=1,roughnessFactor=1;
            public float[] baseColorFactor;          // linear RGBA multiplier
            public Map baseColorTexture,metallicRoughnessTexture;
        }
        [Serializable] class Map { public string path; public float scale=1; }
        static bool Has(Map map)=>map!=null&&!string.IsNullOrEmpty(map.path);

        [MenuItem("Minnow/Northbound/Generate and open walkable ship")]
        public static void Generate()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)throw new InvalidOperationException("Exit Play Mode first");
            string source=null;                      // folder to copy the kit from, null to reuse the last copy
            if(!File.Exists(Model)){
                source=EditorUtility.OpenFolderPanel("Choose Tools/Northbound/R6/FBX/Ready/Full","","");
                if(string.IsNullOrEmpty(source))return;
            }
            if(!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            Create(source);
        }
        // Unity.exe -batchmode -executeMethod Minnow.Editor.NorthboundWalkBuilder.Batch -nbFull <Ready/Full folder> [-nbPlayer]
        public static void Batch()
        {
            var args=Environment.GetCommandLineArgs();
            int i=Array.IndexOf(args,"-nbFull");
            if(i<0||i+1>=args.Length)throw new ArgumentException("Missing -nbFull folder");
            Create(args[i+1]);
            if(args.Contains("-nbPlayer"))Player();
        }
        [MenuItem("Minnow/Northbound/Build Windows walkable ship")]
        public static void Player()
        {
            if(!File.Exists(ScenePath))throw new InvalidOperationException("Generate the walkable ship first.");
            Directory.CreateDirectory("Build/NorthboundWalk");
            var report=BuildPipeline.BuildPlayer(new[]{ScenePath},"Build/NorthboundWalk/NorthboundWalk.exe",
                BuildTarget.StandaloneWindows64,BuildOptions.None);
            if(report.summary.result!=UnityEditor.Build.Reporting.BuildResult.Succeeded)
                throw new InvalidOperationException("Northbound build failed. See the Console.");
        }

        // source: the kit's Ready/Full folder, or null to use the last copy.
        internal static void Create(string source)
        {
            if(!(GraphicsSettings.currentRenderPipeline is HDRenderPipelineAsset current))
                throw new InvalidOperationException("An active HDRP quality level is required.");
            var exclusion=AssetDatabase.LoadAssetAtPath<Material>(Exclusion);
            if(!exclusion)throw new InvalidOperationException("Missing HDRP water exclusion material");
            if(source!=null)CopyKit(source);
            if(!AssetDatabase.IsValidFolder(Dir+"/Meshes"))AssetDatabase.CreateFolder(Dir,"Meshes");
            if(!AssetDatabase.IsValidFolder(Dir+"/Materials"))AssetDatabase.CreateFolder(Dir,"Materials");
            var pipelines=new List<HDRenderPipelineAsset>{current};
            for(int i=0;i<QualitySettings.names.Length;i++)
                if(QualitySettings.GetRenderPipelineAssetAt(i) is HDRenderPipelineAsset asset)pipelines.Add(asset);
            foreach(var asset in pipelines){
                TrialBuilder.EnableWater(asset);
                var settings=asset.currentPlatformRenderPipelineSettings;
                if(settings.supportWaterExclusion)continue;
                settings.supportWaterExclusion=true;                   // or the sea shows inside the stairwells
                asset.currentPlatformRenderPipelineSettings=settings;
                EditorUtility.SetDirty(asset);
            }

            var layout=NorthboundLayout.Load();
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var walk=new GameObject("Northbound player").AddComponent<NorthboundWalk>();
            walk.Sea=TrialBuilder.Environment("Northbound ");
            walk.Eyes=TrialBuilder.CameraRig();
            var view=walk.Eyes.GetComponent<HDAdditionalCameraData>();
            view.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)FrameSettingsField.WaterExclusion]=true;
            view.renderingPathCustomFrameSettings.SetEnabled(FrameSettingsField.WaterExclusion,true);
            walk.Ship=new GameObject("Ship").transform;
            var collision=new GameObject("Collision").transform;
            Hull(layout,walk.Ship,collision);
            Stairs(layout,walk.Ship,collision);
            Lamps(layout,walk.Ship);
            Scar(walk.Ship);
            // An invisible sheet just under the main deck that stops the sea being drawn in the open stairwells.
            var sheet=Sheet("Water exclusion",walk.Ship,exclusion);
            sheet.localPosition=new Vector3(0,-.2f,16);
            sheet.localRotation=Quaternion.Euler(90,0,0);              // face up
            sheet.localScale=new Vector3(6.4f,29.4f,1);                // beam and length, inside the hull plating
            if(!PrefabUtility.SaveAsPrefabAsset(walk.Ship.gameObject,Prefab))throw new InvalidOperationException("Cannot save "+Prefab);
            // Another one across the whole view, used only below deck. 6 cm is just past the camera's near limit.
            var cover=Sheet("Below deck water exclusion",walk.Eyes.transform,exclusion);
            cover.localPosition=Vector3.forward*.06f;
            walk.Cover=cover.gameObject;

            if(!EditorSceneManager.SaveScene(scene,ScenePath))throw new InvalidOperationException("Cannot save "+ScenePath);
            AssetDatabase.SaveAssets();
            Debug.Log("Northbound walk ready. Press Play. K starts the guided tour.");
        }

        internal static Transform Sheet(string name,Transform parent,Material exclusion)
        {
            var sheet=GameObject.CreatePrimitive(PrimitiveType.Quad);
            Object.DestroyImmediate(sheet.GetComponent<Collider>());
            sheet.name=name;sheet.transform.SetParent(parent,false);
            var renderer=sheet.GetComponent<MeshRenderer>();
            renderer.sharedMaterial=exclusion;renderer.shadowCastingMode=ShadowCastingMode.Off;
            return sheet.transform;
        }

        // True once the kit was copied into the project.
        internal static bool Imported=>File.Exists(Model)&&File.Exists(Kit+"/Materials.json");
        // Stops when source is not the kit's Ready/Full folder.
        internal static void CheckKit(string source)
        {
            if(!File.Exists(source+"/Materials.json")||!File.Exists(source+"/Northbound-A2-R6.fbx"))
                throw new FileNotFoundException("Run Tools/Northbound/R6/FBX/Unpack.py and choose its Ready/Full folder",source);
        }
        static void CopyKit(string source)
        {
            CheckKit(source);
            Directory.CreateDirectory(Kit+"/Textures");
            foreach(string file in new[]{"Materials.json","Northbound-A2-R6.fbx"})File.Copy(source+"/"+file,Kit+"/"+file,true);
            foreach(string file in Directory.GetFiles(source+"/Textures"))
                File.Copy(file,Kit+"/Textures/"+Path.GetFileName(file),true);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            var importer=(ModelImporter)AssetImporter.GetAtPath(Model);
            importer.isReadable=true;                                  // the meshes are read below
            importer.materialImportMode=ModelImporterMaterialImportMode.ImportStandard; // keeps the slot names
            importer.importNormals=ModelImporterNormals.Import;
            importer.importTangents=ModelImporterTangents.CalculateMikk;
            importer.importCameras=importer.importLights=importer.importAnimation=false;
            importer.weldVertices=true;
            importer.SaveAndReimport();
        }

        static T Save<T>(T asset,string path) where T:Object
        {
            AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(asset,path);
            return asset;
        }

        static Texture2D Texture(string path,bool colour,bool normal=false)
        {
            var importer=(TextureImporter)AssetImporter.GetAtPath(path);
            if(!importer)throw new FileNotFoundException("Missing texture",path);
            importer.textureType=normal?TextureImporterType.NormalMap:TextureImporterType.Default;
            importer.sRGBTexture=colour;                               // only colour pictures are gamma encoded
            importer.wrapMode=TextureWrapMode.Repeat;importer.anisoLevel=4;importer.mipmapEnabled=true;
            importer.SaveAndReimport();
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
        // glTF stores roughness in green and metal in blue. HDRP wants metal in red, shade in green, smoothness in alpha.
        static Texture2D Mask(Slot slot)
        {
            var surface=slot.pbrMetallicRoughness;
            string path=Dir+"/Materials/"+slot.fbxMaterial+"-Mask.png";
            var raw=new Texture2D(2,2,TextureFormat.RGBA32,false,true);
            try{
                if(!raw.LoadImage(File.ReadAllBytes(Kit+"/"+surface.metallicRoughnessTexture.path)))
                    throw new IOException("Cannot read "+surface.metallicRoughnessTexture.path);
                var pixels=raw.GetPixels32();
                for(int i=0;i<pixels.Length;i++)
                    pixels[i]=new Color32((byte)(pixels[i].b*surface.metallicFactor),255,0,
                        (byte)(255-pixels[i].g*surface.roughnessFactor));
                var mask=new Texture2D(raw.width,raw.height,TextureFormat.RGBA32,false,true);
                mask.SetPixels32(pixels);
                File.WriteAllBytes(path,mask.EncodeToPNG());
                Object.DestroyImmediate(mask);
            }finally{Object.DestroyImmediate(raw);}
            AssetDatabase.ImportAsset(path,ImportAssetOptions.ForceSynchronousImport);
            return Texture(path,false);
        }

        // One HDRP material per slot. Textured slots are copied once per paint tint in Hull.
        static Dictionary<string,Material> Materials(out HashSet<string> textured)
        {
            var slots=JsonUtility.FromJson<Slots>("{\"items\":"+File.ReadAllText(Kit+"/Materials.json")+"}").items;
            var made=new Dictionary<string,Material>();                // finished materials by FBX slot name
            textured=new HashSet<string>();                            // slots whose colour comes from a picture
            foreach(var slot in slots){
                var surface=slot.pbrMetallicRoughness;
                var paint=new Material(Shader.Find("HDRP/Lit")){name=slot.fbxMaterial};
                var tint=surface.baseColorFactor;
                if(tint!=null&&tint.Length==4)paint.SetColor("_BaseColor",new Color(tint[0],tint[1],tint[2]).gamma+new Color(0,0,0,tint[3]-1));
                paint.SetFloat("_Metallic",surface.metallicFactor);
                paint.SetFloat("_Smoothness",1-surface.roughnessFactor);
                if(Has(surface.baseColorTexture)){
                    paint.SetTexture("_BaseColorMap",Texture(Kit+"/"+surface.baseColorTexture.path,true));
                    textured.Add(slot.fbxMaterial);
                }
                if(Has(surface.metallicRoughnessTexture))paint.SetTexture("_MaskMap",Mask(slot));
                if(Has(slot.normalTexture)){
                    paint.SetTexture("_NormalMap",Texture(Kit+"/"+slot.normalTexture.path,false,true));
                    paint.SetFloat("_NormalScale",slot.normalTexture.scale);
                }
                var glow=slot.emissiveFactor;
                if(glow!=null&&glow.Length==3&&glow[0]+glow[1]+glow[2]>0){
                    if(Has(slot.emissiveTexture))paint.SetTexture("_EmissiveColorMap",Texture(Kit+"/"+slot.emissiveTexture.path,true));
                    // 3500 nits is the Blue Heron instrument brightness under the same fixed exposure.
                    paint.SetColor("_EmissiveColor",new Color(glow[0],glow[1],glow[2])*3500);
                    paint.SetFloat("_EmissiveExposureWeight",1);
                }
                paint.SetFloat("_DoubleSidedEnable",1);
                if(slot.alphaMode=="BLEND"){
                    paint.SetFloat("_SurfaceType",1);paint.SetFloat("_BlendMode",0);
                    // Clear glass scatters little light. At full colour, sunlit panes turn into milky sheets.
                    var clear=paint.GetColor("_BaseColor");
                    paint.SetColor("_BaseColor",new Color(clear.r*.4f,clear.g*.4f,clear.b*.4f,clear.a));
                }
                HDMaterial.ValidateMaterial(paint);
                made.Add(slot.fbxMaterial,Save(paint,Dir+"/Materials/"+slot.fbxMaterial+".mat"));
            }
            return made;
        }

        // Bakes every FBX mesh into ship coordinates with its paint, then adds the visible part and its collision.
        static void Hull(NorthboundLayout layout,Transform ship,Transform collision)
        {
            var paints=Materials(out var textured);
            var tints=new Dictionary<string,Material>();               // slot plus tint to finished material
            var swatches=new Dictionary<int,int>();                    // packed RGB to palette pixel
            var palette=new Color32[Swatches*Swatches];                // linear paint colours
            var cutsUsed=new HashSet<string>();
            var model=(GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Model));
            try{
                // The file imports facing aft. Turning it puts x to starboard and z to the bow.
                model.transform.SetPositionAndRotation(Vector3.zero,Quaternion.Euler(0,180,0)*model.transform.rotation);
                CheckMarker(model,"NB21.wheel",new Vector3(.105f,4.023f,9.06f));
                CheckMarker(model,"NB21.line_block",new Vector3(5,2.94f,19.5f));
                var filters=model.GetComponentsInChildren<MeshFilter>();
                if(filters.Length!=67)throw new InvalidDataException("Expected 67 ship meshes, found "+filters.Length);
                foreach(var filter in filters){
                    var cuts=layout.cuts.Where(cut=>cut.mesh==filter.name).ToArray();
                    var marks=layout.paint.Where(mark=>mark.mesh==filter.name).ToArray();
                    var mesh=Bake(filter,cuts,marks,cutsUsed,paints,textured,tints,swatches,palette,out var materials);
                    Save(mesh,Dir+"/Meshes/"+filter.name+".asset");
                    var part=new GameObject(filter.name);
                    part.transform.SetParent(ship,false);
                    part.AddComponent<MeshFilter>().sharedMesh=mesh;
                    var renderer=part.AddComponent<MeshRenderer>();
                    renderer.sharedMaterials=materials;
                    if(filter.name.StartsWith("Glass"))renderer.shadowCastingMode=ShadowCastingMode.Off;
                    if(layout.ignore.Any(filter.name.StartsWith))continue;
                    var solid=new GameObject(filter.name);
                    solid.transform.SetParent(collision,false);
                    solid.AddComponent<MeshCollider>().sharedMesh=Save(Solid(mesh),Dir+"/Meshes/"+filter.name+" solid.asset");
                }
            }finally{Object.DestroyImmediate(model);}
            foreach(var cut in layout.cuts.Concat(layout.paint))
                if(!cutsUsed.Contains(cut.name))throw new InvalidDataException("Nothing found for "+cut.name);

            var picture=new Texture2D(Swatches,Swatches,TextureFormat.RGBA32,false,true)
                {name="Paint colours",filterMode=FilterMode.Point,wrapMode=TextureWrapMode.Clamp};
            picture.SetPixels32(palette);picture.Apply(false,false);        // stay readable or the saved asset is empty
            Save(picture,Dir+"/Materials/Paint colours.asset");
            foreach(var pair in paints)
                if(!textured.Contains(pair.Key)&&!pair.Key.Contains("glazing")){
                    pair.Value.SetTexture("_BaseColorMap",picture);
                    EditorUtility.SetDirty(pair.Value);
                }
            Debug.Log($"Northbound: 67 meshes, {tints.Count} tinted materials, {swatches.Count} paint colours");
        }
        // Unity collides only with the front of a triangle, and some parts of the model are inside out, among them
        // the engine room floor. Every collision triangle is therefore added facing both ways.
        static Mesh Solid(Mesh source)
        {
            var front=source.triangles;                                // corners of every submesh in one list
            var both=front.Concat(front.Reverse()).ToArray();
            var solid=new Mesh{name=source.name+" solid",indexFormat=IndexFormat.UInt32,vertices=source.vertices};
            solid.triangles=both;
            return solid;
        }
        static void CheckMarker(GameObject model,string name,Vector3 expected)
        {
            var marker=model.GetComponentsInChildren<Transform>().FirstOrDefault(t=>t.name==name);
            if(!marker)throw new InvalidDataException("Missing marker "+name);
            if(Vector3.Distance(marker.position,expected)>.05f)
                throw new InvalidDataException($"{name} is at {marker.position}, expected {expected}. Check the model's direction and scale.");
        }

        // HDRP/Lit has no vertex paint, and this ship's colours are vertex paint. Picture slots use flat tints,
        // so each tint gets its own material. Plain slots point their unused UVs at a palette pixel instead.
        static Mesh Bake(MeshFilter filter,NorthboundLayout.Box[] cuts,
            NorthboundLayout.Paint[] marks,HashSet<string> cutsUsed,
            Dictionary<string,Material> paints,HashSet<string> textured,Dictionary<string,Material> tints,
            Dictionary<int,int> swatches,Color32[] palette,out Material[] materials)
        {
            var source=filter.sharedMesh;
            var place=filter.transform.localToWorldMatrix;             // FBX axes to ship axes
            var points=source.vertices.Select(place.MultiplyPoint3x4).ToArray();
            var laid=(Vector3[])points.Clone();                        // the same points with raised paint laid flat
            var normals=source.normals.Select(n=>place.MultiplyVector(n).normalized).ToArray();
            var tangents=source.tangents;var uv=source.uv;var colours=source.colors;
            var slots=filter.GetComponent<MeshRenderer>().sharedMaterials;
            var outPoints=new List<Vector3>();var outNormals=new List<Vector3>();
            var outTangents=new List<Vector4>();var outUv=new List<Vector2>();
            var copies=new Dictionary<(int vertex,int key),int>();     // source vertex and paint to new vertex
            var parts=new Dictionary<Material,List<int>>();            // triangle corners per finished material
            var corner=new int[3];
            for(int s=0;s<source.subMeshCount;s++){
                string slot=slots[s].name;
                if(!paints.TryGetValue(slot,out var basePaint))throw new InvalidDataException("Unknown material slot "+slot);
                bool picture=textured.Contains(slot),glass=slot.Contains("glazing");
                var index=source.GetTriangles(s);
                for(int i=0;i<index.Length;i+=3){
                    var low=points[index[i]];var high=low;             // bounds of this triangle
                    var tint=Color.clear;                              // average vertex paint, linear
                    for(int j=0;j<3;j++){
                        corner[j]=index[i+j];
                        low=Vector3.Min(low,points[corner[j]]);high=Vector3.Max(high,points[corner[j]]);
                        tint+=(colours.Length>0?colours[corner[j]]:Color.white)/3;
                    }
                    if(Cut(cuts,low,high,cutsUsed)||Flatten(marks,corner,low,high,laid,cutsUsed))continue;
                    Color32 flat=tint;                                 // the same paint in 0 to 255 steps
                    int rgb=flat.r<<16|flat.g<<8|flat.b;
                    var paint=basePaint;var swatch=Vector2.zero;
                    if(picture||glass)paint=Tinted(slot,basePaint,flat,rgb,tints);
                    else{
                        if(!swatches.TryGetValue(rgb,out int pixel)){
                            pixel=swatches.Count;
                            if(pixel>=palette.Length)throw new InvalidDataException("Too many paint colours");
                            swatches.Add(rgb,pixel);palette[pixel]=new Color32(flat.r,flat.g,flat.b,255);
                        }
                        swatch=new Vector2((pixel%Swatches+.5f)/Swatches,(pixel/Swatches+.5f)/Swatches);
                    }
                    if(!parts.TryGetValue(paint,out var list))parts.Add(paint,list=new List<int>());
                    foreach(int old in corner){
                        // Picture slots keep their own UVs, so every tint can share the vertex.
                        var key=(old,picture||glass?-1:rgb);
                        if(!copies.TryGetValue(key,out int made)){
                            made=outPoints.Count;copies.Add(key,made);
                            outPoints.Add(laid[old]);outNormals.Add(normals[old]);
                            var tangent=tangents.Length>0?tangents[old]:new Vector4(1,0,0,1);
                            var turned=place.MultiplyVector(tangent).normalized;
                            outTangents.Add(new Vector4(turned.x,turned.y,turned.z,tangent.w));
                            outUv.Add(key.Item2>=0?swatch:uv.Length>0?uv[old]:Vector2.zero);
                        }
                        list.Add(made);
                    }
                }
            }
            var mesh=new Mesh{name=filter.name,indexFormat=IndexFormat.UInt32};
            mesh.SetVertices(outPoints);mesh.SetNormals(outNormals);mesh.SetTangents(outTangents);mesh.SetUVs(0,outUv);
            mesh.subMeshCount=parts.Count;
            materials=parts.Keys.ToArray();
            for(int i=0;i<materials.Length;i++)mesh.SetTriangles(parts[materials[i]],i);
            mesh.RecalculateBounds();
            return mesh;
        }
        static bool Cut(NorthboundLayout.Box[] cuts,Vector3 low,Vector3 high,HashSet<string> used)
        {
            foreach(var cut in cuts)
                if(Inside(cut,low,high)){used.Add(cut.name);return true;}
            return false;
        }
        static bool Inside(NorthboundLayout.Box box,Vector3 low,Vector3 high)
        {
            var min=NorthboundLayout.V(box.min);var max=NorthboundLayout.V(box.max);
            return low.x>=min.x&&low.y>=min.y&&low.z>=min.z&&high.x<=max.x&&high.y<=max.y&&high.z<=max.z;
        }
        // Markings are flat paint. Of each raised slab only the outer face stays, moved down to the plating in laid.
        // corner, low, high: one triangle and its bounds. True when the triangle is a side or the back, which goes.
        static bool Flatten(NorthboundLayout.Paint[] marks,int[] corner,Vector3 low,Vector3 high,Vector3[] laid,HashSet<string> used)
        {
            foreach(var mark in marks){
                if(!Inside(mark,low,high))continue;
                var size=NorthboundLayout.V(mark.max)-NorthboundLayout.V(mark.min);
                int across=size.x<size.y?0:1;                          // slabs lie on the hull side (x) or a deck (y)
                float middle=(mark.min[across]+mark.max[across])/2;    // parts the outer face from the back
                if(high[across]-low[across]>.001f||Mathf.Abs(low[across]-mark.at)<Mathf.Abs(middle-mark.at))return true;
                foreach(int point in corner)laid[point][across]=mark.at;
                used.Add(mark.name);
                return false;
            }
            return false;
        }
        static Material Tinted(string slot,Material basePaint,Color32 flat,int rgb,Dictionary<string,Material> tints)
        {
            string name=slot+"-"+rgb.ToString("X6");
            if(tints.TryGetValue(name,out var made))return made;
            var linear=basePaint.GetColor("_BaseColor").linear*(Color)flat;   // paint times slot colour, both linear
            var colour=linear.gamma;                                         // materials store gamma colours
            colour.a=basePaint.GetColor("_BaseColor").a;
            made=new Material(basePaint){name=name};
            made.SetColor("_BaseColor",colour);
            HDMaterial.ValidateMaterial(made);
            tints.Add(name,Save(made,Dir+"/Materials/"+name+".mat"));
            return made;
        }

        static void Stairs(NorthboundLayout layout,Transform ship,Transform collision)
        {
            // Hidden slopes level with the step edges. Walking a slope is smooth where separate steps would jolt.
            foreach(var ramp in layout.ramps){
                var low=NorthboundLayout.V(ramp.low);var high=NorthboundLayout.V(ramp.high);
                var slope=new GameObject(ramp.name).transform;
                slope.SetParent(collision,false);
                slope.localRotation=Quaternion.LookRotation(high-low);
                // 3 cm above the step edges, 10 cm thick.
                slope.localPosition=(low+high)/2+Vector3.up*.03f-slope.localRotation*Vector3.up*.05f;
                slope.gameObject.AddComponent<BoxCollider>().size=new Vector3(ramp.width,.1f,(high-low).magnitude);
            }
            var steel=AssetDatabase.LoadAssetAtPath<Material>(Dir+"/Materials/Full_Galvanized_steel.mat");
            var tread=new Material(steel){name="Added treads"};
            tread.SetTexture("_BaseColorMap",null);                    // cubes have no palette UVs
            tread.SetColor("_BaseColor",new Color(.42f,.45f,.45f));
            HDMaterial.ValidateMaterial(tread);
            Save(tread,Dir+"/Materials/Added treads.mat");
            foreach(var box in layout.treads){
                var min=NorthboundLayout.V(box.min);var max=NorthboundLayout.V(box.max);
                var step=GameObject.CreatePrimitive(PrimitiveType.Cube);
                step.name=box.name;
                step.transform.SetParent(ship,false);
                step.transform.localPosition=(min+max)/2;step.transform.localScale=max-min;
                step.GetComponent<MeshRenderer>().sharedMaterial=tread;
                Object.DestroyImmediate(step.GetComponent<Collider>()); // the moving copy is only for looking at
                var solid=new GameObject(box.name).transform;
                solid.SetParent(collision,false);
                solid.localPosition=(min+max)/2;
                solid.gameObject.AddComponent<BoxCollider>().size=max-min;
            }
        }
        // Draws nothing. It carries the material for scraped paint into the game, so that a build keeps the shader it needs.
        static void Scar(Transform ship)
        {
            var paint=new Material(Shader.Find("HDRP/Lit")){name="Hull scar"};
            var filler=AssetDatabase.LoadAssetAtPath<Texture2D>(Dir+"/Materials/Paint colours.asset"); // Any picture will do. NorthboundDents puts in its own.
            paint.SetTexture("_BaseColorMap",filler);paint.SetTexture("_MaskMap",filler);
            paint.SetFloat("_AlphaCutoffEnable",1);paint.SetFloat("_AlphaCutoff",.5f);
            HDMaterial.ValidateMaterial(paint);
            var holder=new GameObject(NorthboundDents.ScarName);
            holder.transform.SetParent(ship,false);
            holder.AddComponent<MeshRenderer>().sharedMaterial=Save(paint,Dir+"/Materials/Hull scar.mat");
        }
        // Size of a lamp's shine on smooth things, metres. HDRP's .025 mirrors the lamp in the bridge windows as a white ball
        // some 58 times brighter than white paper. 1.5 spreads it to about 1% of white. The lamp lights the room as before.
        const float GlassSoft=1.5f;
        static void Lamps(NorthboundLayout layout,Transform ship)
        {
            foreach(var lamp in layout.lamps){
                var fixture=new GameObject("Cabin lamp");
                fixture.transform.SetParent(ship,false);
                fixture.transform.localPosition=NorthboundLayout.V(lamp.at);
                var bulb=fixture.AddComponent<Light>();
                bulb.type=LightType.Point;
                if(!fixture.TryGetComponent(out HDAdditionalLightData glow))glow=fixture.AddComponent<HDAdditionalLightData>(); // HDRP's own settings of this lamp.
                if(lamp.at[2]<15)glow.shapeRadius=GlassSoft;           // These reach a window, some of them through a floor. Those further forward don't.
                bulb.lightUnit=LightUnit.Candela;bulb.intensity=lamp.power;bulb.range=lamp.range;
                bulb.color=new Color(1,.93f,.82f);                     // warm white
                bulb.shadows=LightShadows.None;                        // 20 shadowed lamps would be costly
            }
        }
    }
}
