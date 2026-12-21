using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using Object=UnityEngine.Object;

namespace Minnow.Marine
{
    public static class MarineBuilder
    {
        const string Dir="Assets/MinnowMarineLab",Art="Assets/Minnow/Marine/Art/";
        static T Save<T>(T value,string name) where T:Object{
            string path=Dir+"/"+name+".asset";var prior=AssetDatabase.LoadAssetAtPath<T>(path);
            if(prior){EditorUtility.CopySerialized(value,prior);EditorUtility.SetDirty(prior);Object.DestroyImmediate(value);return prior;}
            AssetDatabase.CreateAsset(value,path);return value;
        }
        static Material Paint(string name,Color tint,float gloss,Texture map=null,bool fin=false){
            var m=new Material(Shader.Find("HDRP/Lit")){name=name};
            m.SetColor("_BaseColor",tint);m.SetFloat("_Smoothness",gloss);m.SetFloat("_Metallic",.035f);
            if(map)m.SetTexture("_BaseColorMap",map);
            if(fin){
                m.SetFloat("_DoubleSidedEnable",1);m.SetFloat("_SurfaceType",1);
                m.SetFloat("_BlendMode",0);m.SetFloat("_ZWrite",0);m.renderQueue=3000;
            }
            HDMaterial.ValidateMaterial(m);
            return Save(m,name);
        }
        static Transform Child(Transform parent,string name,Vector3 position){
            var t=new GameObject(name).transform;t.SetParent(parent,false);t.localPosition=position;return t;
        }
        static GameObject Prefab(GameObject root){
            string path=Dir+"/"+root.name+".prefab";var p=PrefabUtility.SaveAsPrefabAsset(root,path);
            Object.DestroyImmediate(root);return p;
        }
        static GameObject Bake(StockKind k,bool low,bool atlantic)
        {
            string stem=(atlantic?"Atlantic":"")+k;
            string name=stem+(low?"Shoal":"");
            var raw=AssetDatabase.LoadAssetAtPath<TextAsset>(Art+name+".bytes");
            var map=AssetDatabase.LoadAssetAtPath<Texture2D>(Art+stem+".png");
            using var r=new BinaryReader(new MemoryStream(raw.bytes));
            Vector3 Point()=>new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
            int count=r.ReadInt32(),faces=r.ReadInt32();
            var root=new GameObject(name);var rig=root.AddComponent<MarineRig>();rig.Species=k;rig.Atlantic=atlantic;
            var b=rig.Bones=new Transform[14];var bind=new Matrix4x4[14];var rest=new Vector3[14];
            string[] parts={"Collar","Spine1","Spine2","Spine3","Spine4","Spine5","Peduncle","Fork","Jaw","GillR","GillL","FinR","FinL","Barbel"};
            for(int j=0;j<14;j++){
                rest[j]=Point()-Vector3.right*.5f;
                int parent=j==0?-1:j<8?j-1:0;
                b[j]=Child(parent<0?root.transform:b[parent],parts[j],rest[j]-(parent<0?Vector3.zero:rest[parent]));
                bind[j]=b[j].worldToLocalMatrix;
            }
            Transform Target(string title,int index,float u)=>Child(b[index],title,Vector3.right*(u-.5f)-rest[index]);
            rig.Mouth=Target("Hook",8,.005f);rig.Midbody=Target("Midbody",3,.48f);
            rig.ForeSupport=Target("Cradle A",1,.28f);rig.AftSupport=Target("Cradle B",5,.72f);rig.Tail=Target("Tail",7,.921f);
            var v=new Vector3[count];var n=new Vector3[count];var uv=new Vector2[count];var w=new BoneWeight[count];
            for(int j=0;j<count;j++){
                v[j]=Point()-Vector3.right*.5f;n[j]=Point();uv[j]=new Vector2(r.ReadSingle(),r.ReadSingle());
                int special=(int)r.ReadSingle(),a=0;
                while(a<6&&v[j].x>rest[a+1].x)a++;
                float t=Mathf.InverseLerp(rest[a].x,rest[a+1].x,v[j].x);
                if(special>=0){w[j]=new BoneWeight{boneIndex0=special,weight0=1};continue;}
                w[j]=new BoneWeight{boneIndex0=a,boneIndex1=a+1,weight0=1-t,weight1=t};
            }
            var sub=new[]{new List<int>(),new List<int>(),new List<int>()};
            for(int j=0;j<faces;j++){
                int a=r.ReadInt32(),d=r.ReadInt32(),c=r.ReadInt32(),s=r.ReadInt32();
                sub[s].Add(a);sub[s].Add(d);sub[s].Add(c);
            }
            var mesh=new Mesh{name=name,vertices=v,normals=n,uv=uv,bindposes=bind,boneWeights=w,subMeshCount=low?1:3};
            if(low)sub[0].AddRange(sub[1]);
            for(int j=0;j<mesh.subMeshCount;j++)mesh.SetTriangles(sub[j],j);
            mesh.RecalculateTangents();mesh.RecalculateBounds();
            var skin=root.AddComponent<SkinnedMeshRenderer>();skin.sharedMesh=Save(mesh,name+"Mesh");
            skin.bones=b;skin.rootBone=b[0];skin.localBounds=new Bounds(Vector3.right*.32f,Vector3.one*1.6f);
            var body=Paint(name+"Skin",Color.white,k==StockKind.Halibut?.48f:.68f,map,low);
            if(low)skin.sharedMaterials=new[]{body};
            else skin.sharedMaterials=new[]{body,Paint(name+"Web",new Color(1,1,1,.83f),.49f,map,true),Paint(name+"Cornea",Color.white,.94f,map)};
            root.transform.localScale=Vector3.one*(Regional.Typical(k,atlantic)*.001f);
            return Prefab(root);
        }
        static T Setting<T>(VolumeProfile profile) where T:VolumeComponent{
            if(!profile.TryGet<T>(out var item)){
                item=profile.Add<T>();AssetDatabase.AddObjectToAsset(item,profile);
            }
            item.active=true;EditorUtility.SetDirty(item);return item;
        }
        [MenuItem("Minnow/Marine 1.8/Generate catch practice")]
        public static void Generate()
        {
            if(!Application.isBatchMode&&!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            if(!AssetDatabase.IsValidFolder(Dir))AssetDatabase.CreateFolder("Assets","MinnowMarineLab");
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var station=new GameObject("Gull Inlet • species practice").AddComponent<MarineStation>();
            station.Models=new GameObject[20];
            for(int j=0;j<20;j++)station.Models[j]=Bake((StockKind)(j%5+1),j%10>=5,j>=10);
            station.Board=AssetDatabase.LoadAssetAtPath<Texture2D>(Art+"Wheelhouse.png");
            station.HandlingBoard=AssetDatabase.LoadAssetAtPath<Texture2D>(Art+"HandlingBoard.png");
            station.Steel=Paint("Steel",new Color(.21f,.29f,.29f),.44f);
            station.Glove=Paint("Grip",new Color(.96f,.32f,.047f),.39f);
            station.Line=Paint("Braid",new Color(.88f,.71f,.39f),.31f);
            station.Sea=Paint("PracticeSea",new Color(.04f,.23f,.28f),.78f);
            station.Guide=Paint("FieldGuide",Color.white,.15f,station.Board);
            var cam=new GameObject("Deck camera"){tag="MainCamera"};
            station.Eyes=cam.AddComponent<Camera>();cam.AddComponent<AudioListener>();
            station.Eyes.nearClipPlane=.025f;station.Eyes.fieldOfView=73;
            var hd=cam.GetComponent<HDAdditionalCameraData>()??cam.AddComponent<HDAdditionalCameraData>();
            hd.clearColorMode=HDAdditionalCameraData.ClearColorMode.Sky;hd.volumeLayerMask=1;
            var light=new GameObject("Winter sun").AddComponent<Light>();light.type=LightType.Directional;
            if(!light.GetComponent<HDAdditionalLightData>())light.gameObject.AddComponent<HDAdditionalLightData>();
            light.lightUnit=UnityEngine.Rendering.LightUnit.Lux;RenderSettings.sun=light;
            light.shadows=LightShadows.Soft;light.intensity=72000f;light.transform.rotation=Quaternion.Euler(47,-28,0);
            var vol=new GameObject("Practice exposure").AddComponent<Volume>();vol.isGlobal=true;
            const string profilePath=Dir+"/Exposure.asset";
            var profile=AssetDatabase.LoadAssetAtPath<VolumeProfile>(profilePath);
            if(!profile)
            {
                profile=ScriptableObject.CreateInstance<VolumeProfile>();AssetDatabase.CreateAsset(profile,profilePath);
            }
            // Match the exposure convention used in the updated longline practice.
            // Refresh existing subassets, including early EV 0 profiles.
            vol.priority=200;
            var exposure=Setting<Exposure>(profile);
            exposure.mode.Override(ExposureMode.Fixed);exposure.fixedExposure.Override(13.4f);
            exposure.compensation.Override(0);
            Setting<Tonemapping>(profile).mode.Override(TonemappingMode.ACES);
            Setting<VisualEnvironment>(profile).skyType.Override((int)SkyType.Gradient);
            var sky=Setting<GradientSky>(profile);
            sky.top.Override(new Color(.06f,.35f,.43f));sky.middle.Override(new Color(.04f,.20f,.27f));
            sky.bottom.Override(new Color(.015f,.055f,.08f));sky.exposure.Override(12);
            Setting<Fog>(profile).enabled.Override(false);
            EditorUtility.SetDirty(profile);
            vol.sharedProfile=profile;
            var peer=new GameObject("MarinePeer");peer.AddComponent<NetworkObject>();peer.AddComponent<MarinePeer>();
            var player=Prefab(peer);
            var network=new GameObject("Practice only");station.Transport=network.AddComponent<UnityTransport>();
            station.Net=network.AddComponent<NetworkManager>();
            station.Net.NetworkConfig=new NetworkConfig{PlayerPrefab=player,NetworkTransport=station.Transport,
                TickRate=50,ProtocolVersion=1803,EnableSceneManagement=false,ConnectionApproval=true};
            EditorUtility.SetDirty(station);EditorUtility.SetDirty(station.Net);
            if(!EditorSceneManager.SaveScene(scene,Dir+"/CatchPractice.unity"))throw new InvalidOperationException("Scene save failed");
            AssetDatabase.SaveAssets();
        }
    }
}
