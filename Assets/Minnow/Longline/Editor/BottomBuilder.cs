using System.IO;
using UnityEngine;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using U=UnityEngine.Vector3;

namespace Minnow.Longline.Editor
{
    public static class BottomBuilder
    {
        const string Out="Assets/MinnowBottomLab";
        const string Art="Assets/Minnow/Longline/Specimens/";
        static Material Paint(string label,string hex,Texture2D map=null)
        {
            string file=Out+"/"+label+".mat";
            var m=AssetDatabase.LoadAssetAtPath<Material>(file);
            if(!m){m=new Material(Shader.Find("HDRP/Lit"));AssetDatabase.CreateAsset(m,file);}
            ColorUtility.TryParseHtmlString("#"+hex,out Color tint);
            m.SetColor("_BaseColor",tint);m.SetTexture("_BaseColorMap",map);
            m.SetFloat("_Smoothness",map != null ? .54f : .27f);
            m.SetFloat("_DoubleSidedEnable",1);m.SetFloat("_CullMode",0);m.SetFloat("_CullModeForward",0);
            m.EnableKeyword("_DOUBLESIDED_ON");EditorUtility.SetDirty(m);return m;
        }
        // The original 1.8 mesh has eight blended spine controls and six rigid controls.
        // Use mouth-relative coordinates so both renderers can consume the same host pose.
        static SkinnedMeshRenderer Bake(string label)
        {
            var src=AssetDatabase.LoadAssetAtPath<TextAsset>(Art+label+".bytes");
            var tex=AssetDatabase.LoadAssetAtPath<Texture2D>(Art+label+".png");
            if(!src||!tex)throw new FileNotFoundException(label+" mesh or skin");
            using var reader=new BinaryReader(new MemoryStream(src.bytes));
            U Point()=>new U(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle());
            int n=reader.ReadInt32(),faces=reader.ReadInt32();
            var skin=new GameObject(label).AddComponent<SkinnedMeshRenderer>();
            var bone=new Transform[14];var rest=new U[14];var bind=new Matrix4x4[14];
            for(int j=0;j<14;j++)
            {
                rest[j]=Point();
                bone[j]=new GameObject("Joint "+j).transform;
                bone[j].SetParent(j==0?skin.transform:bone[j<8?j-1:0],false);
                bone[j].position=rest[j];bind[j]=bone[j].worldToLocalMatrix;
            }
            var v=new U[n];var normals=new U[n];var uv=new Vector2[n];var weights=new BoneWeight[n];
            for(int i=0;i<n;i++)
            {
                v[i]=Point();normals[i]=Point();uv[i]=new Vector2(reader.ReadSingle(),reader.ReadSingle());
                int special=(int)reader.ReadSingle();
                if(special>=0){weights[i]=new BoneWeight{boneIndex0=special,weight0=1};continue;}
                int k=0;
                while(k<6&&rest[k+1].x<v[i].x)k++;
                float f=Mathf.InverseLerp(rest[k].x,rest[k+1].x,v[i].x);
                weights[i]=new BoneWeight{boneIndex0=k,weight0=1-f,boneIndex1=k+1,weight1=f};
            }
            int[] indices=new int[faces*3];
            for(int i=0;i<faces;i++)
            {
                for(int j=0;j<3;j++)indices[3*i+j]=reader.ReadInt32();
                reader.ReadInt32(); // All surfaces share the same UV atlas.
            }
            string path=Out+"/"+label+".asset";
            var mesh=AssetDatabase.LoadAssetAtPath<Mesh>(path);
            if(!mesh){mesh=new Mesh{name=label};AssetDatabase.CreateAsset(mesh,path);}
            mesh.Clear();mesh.vertices=v;mesh.normals=normals;mesh.uv=uv;
            mesh.boneWeights=weights;mesh.bindposes=bind;mesh.triangles=indices;
            mesh.RecalculateTangents();mesh.RecalculateBounds();EditorUtility.SetDirty(mesh);
            skin.sharedMesh=mesh;skin.bones=bone;skin.rootBone=bone[0];
            skin.localBounds=new Bounds(U.right*.32f,U.one*2);
            skin.sharedMaterial=Paint(label,"FFFFFF",tex);
            return skin;
        }
        static AudioClip Clip(string label)=>Resources.Load<AudioClip>("DeckAudio/"+label);
        static AudioSource Sound(string label,float level)
        {
            var a=new GameObject(label).AddComponent<AudioSource>();
            a.loop=a.playOnAwake=label!="Strikes";a.volume=level;
            if(a.loop)a.clip=Clip(label);
            a.gameObject.AddComponent<AudioLowPassFilter>().cutoffFrequency=515;
            return a;
        }
        [MenuItem("Minnow/Longline/Generate underwater drill")]
        public static void Generate()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)throw new System.InvalidOperationException("Exit Play first");
            if(!Application.isBatchMode&&!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            if(!(GraphicsSettings.currentRenderPipeline is HDRenderPipelineAsset))throw new System.InvalidOperationException("Open the HDRP project");
            if(!AssetDatabase.IsValidFolder(Out))AssetDatabase.CreateFolder("Assets","MinnowBottomLab");
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var bench=new GameObject("Bottom observation").AddComponent<BottomCamera>();
            var cod=Bake("Cod");
            bench.Fish=new[]{cod,Object.Instantiate(cod),Bake("Halibut")};
            bench.Cord=Paint("Twine","E4DFB8");bench.Steel=Paint("Steel","ABBBC4");
            bench.Brass=Paint("Swivel","F59E38");bench.Rope=Paint("Groundline","885828");
            bench.Flesh=Paint("Bait","FF7049");
            var floor=GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.transform.position=new U(0,-BottomWatch.Depth,14);
            floor.transform.localScale=U.one*7;
            floor.GetComponent<Renderer>().sharedMaterial=Paint("Gravel","827E62");
            var cam=bench.Observer=new GameObject("Bottom camera").AddComponent<Camera>();
            cam.gameObject.tag="MainCamera";cam.gameObject.AddComponent<AudioListener>();
            cam.fieldOfView=39;cam.nearClipPlane=.018f;
            cam.transform.position=new U(1,-4,3);cam.transform.LookAt(new U(.42f,-5,0));
            var hd=cam.GetComponent<HDAdditionalCameraData>()??cam.gameObject.AddComponent<HDAdditionalCameraData>();
            hd.clearColorMode=HDAdditionalCameraData.ClearColorMode.Color;
            hd.backgroundColorHDR=new Color(.016f,.122f,.148f);
            for(int i=0;i<2;i++)
            {
                var sun=new GameObject(i==0?"Key":"Bounce").AddComponent<Light>();
                sun.type=LightType.Directional;sun.intensity=i==0?6:2;
                sun.transform.rotation=i==0?Quaternion.Euler(63,131,0):Quaternion.Euler(-16,-150,0);
                sun.color=i==0?new Color(.78f,1,.96f):new Color(.5f,.78f,.88f);
                if(i==0)sun.shadows=LightShadows.Soft;
            }
            var vol=new GameObject("Fixed exposure").AddComponent<Volume>();vol.isGlobal=true;
            const string profilePath=Out+"/Light.asset";
            var profile=AssetDatabase.LoadAssetAtPath<VolumeProfile>(profilePath);
            if(!profile)
            {
                profile=ScriptableObject.CreateInstance<VolumeProfile>();AssetDatabase.CreateAsset(profile,profilePath);
                var exposure=profile.Add<Exposure>();AssetDatabase.AddObjectToAsset(exposure,profile);
                exposure.mode.Override(ExposureMode.Fixed);exposure.fixedExposure.Override(0);
                EditorUtility.SetDirty(exposure);EditorUtility.SetDirty(profile);
            }
            vol.sharedProfile=profile;
            bench.Water=Sound("Water",.28f);bench.Water.pitch=.68f;
            bench.Motor=Sound("Winch",0);bench.Splash=Sound("Strikes",.6f);
            bench.Bite=Clip("Fish0");bench.Kick=Clip("Slap0");
            EditorUtility.SetDirty(bench);AssetDatabase.SaveAssets();
            if(!EditorSceneManager.SaveScene(scene,Out+"/Underwater.unity"))throw new IOException("Save failed");
        }
    }
}
