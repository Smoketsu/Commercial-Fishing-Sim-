using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using V=System.Numerics.Vector3;
using static Minnow.BellWater;

namespace Minnow
{
    public sealed partial class BellPractice
    {
        public Texture2D airNoise;
        public Mesh airCube;
        public Shader airShader;
        public AudioClip[] gullTakes;
        readonly Transform[] tenders=new Transform[BellAir.Boats];
        readonly V[] wings=new V[BellAir.Birds*BellAir.GullVertices];
        readonly Vector3[] flying=new Vector3[BellAir.Birds*BellAir.GullVertices];
        float mist,localClock;
        Material skyLayer;
        Mesh wingMesh,tenderMesh;
        InletGulls resident;
        GradientSky skyTint;
        Fog seaFog;

        void StartWeather()
        {
            // Volume.profile instantiates a private copy for this practice scene.
            var profile=ocean.sky.profile;
            profile.TryGet<Fog>(out seaFog);
            if(profile.TryGet<GradientSky>(out skyTint))
            {
                skyTint.top.Override(new Color(.25f,.32f,.41f));
                skyTint.middle.Override(new Color(.69f,.76f,.82f));
                skyTint.bottom.Override(new Color(.22f,.30f,.35f));
            }
            if(!profile.TryGet<ScreenSpaceReflection>(out var ssr))ssr=profile.Add<ScreenSpaceReflection>();
            ssr.enabled.Override(true);
            ssr.enabledTransparent.Override(true);
            var hd=eyes.GetComponent<HDAdditionalCameraData>();
            if(hd)
            {
                hd.customRenderingSettings=true;
                foreach(var field in new[]{FrameSettingsField.SSR,FrameSettingsField.TransparentSSR})
                {
                    hd.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)field]=true;
                    hd.renderingPathCustomFrameSettings.SetEnabled(field,true);
                }
            }
            if(airShader && airShader.isSupported && airNoise && airCube)
            {
                skyLayer=new Material(airShader){name="Bell Bank stratus"};
                skyLayer.SetTexture("_AirNoise",airNoise);
            }
            var port=BellPort.Tender();
            var vertices=new List<Vector3>();
            var materials=new List<Material>();
            tenderMesh=new Mesh{name="Inshore tender",subMeshCount=port.Faces.Count};
            foreach(var batch in port.Faces)foreach(var v in batch.Value)vertices.Add(v.U());
            tenderMesh.SetVertices(vertices);
            int k=0;
            foreach(var batch in port.Faces)
            {
                var ids=new int[batch.Value.Count];
                for(int j=0;j<ids.Length;j++)ids[j]=k++;
                tenderMesh.SetTriangles(ids,materials.Count);
                materials.Add(Paint(batch.Key));
            }
            tenderMesh.RecalculateNormals();
            for(int i=0;i<tenders.Length;i++)
            {
                var boat=tenders[i]=Root("Tender "+i,V.Zero);
                boat.gameObject.AddComponent<MeshFilter>().sharedMesh=tenderMesh;
                var colors=materials.ToArray();
                if(i==1)for(int j=0;j<colors.Length;j++)if(colors[j]==Paint("235979"))colors[j]=Paint("A13B2B");
                boat.gameObject.AddComponent<MeshRenderer>().sharedMaterials=colors;
            }
            var pivot=Root("Quay gulls",P(0,0));
            wingMesh=new Mesh{name="Resident wings",vertices=flying,subMeshCount=2};
            wingMesh.MarkDynamic();
            var light=new List<int>();var tips=new List<int>();
            for(int j=0;j<flying.Length;j++)(j%24>=12&&j%24<18?tips:light).Add(j);
            wingMesh.SetTriangles(light,0);wingMesh.SetTriangles(tips,1);
            pivot.gameObject.AddComponent<MeshFilter>().sharedMesh=wingMesh;
            pivot.gameObject.AddComponent<MeshRenderer>().sharedMaterials=new[]{Paint(Snow),Paint("262E36")};
            var voice=Root("Calls over the works",V.Zero).gameObject;
            resident=voice.AddComponent<InletGulls>();
            resident.birds=new Transform[BellAir.Birds];
            for(int i=0;i<BellAir.Birds;i++)resident.birds[i]=Root("Resident "+i,V.Zero);
            resident.calls=gullTakes;
            var audio=resident.voice=voice.AddComponent<AudioSource>();
            audio.playOnAwake=false;audio.spatialBlend=1;audio.dopplerLevel=0;
            audio.minDistance=5;audio.maxDistance=GullCalls.Range;
            audio.rolloffMode=AudioRolloffMode.Linear;audio.priority=205;
        }

        void Weather()
        {
            localClock+=Time.deltaTime;
            if(fogRun)mist=sailing?BellFog.Density(ship.Pose.Origin):0;
            else mist=Mathf.MoveTowards(mist,fog?1:0,Time.deltaTime/6);
            if(seaFog)seaFog.meanFreePath.Override(fogRun?BellFog.Range(mist):BellAir.Range(mist));
            if(skyTint)skyTint.exposure.Override(NightReturn?BellNight.SkyEV(mist):BellAir.SkyEV(mist));
            ocean.sun.intensity=NightReturn?BellNight.Moon(mist):Mathf.Lerp(25000,11500,mist);
            if(!NightReturn)ocean.sun.color=new Color(1,.97f,.92f); // Overcast is white: the storm's blue sun made grass look like snow.
            ocean.Tint();
            ocean.OpenLens(NightReturn?BellNight.Stops:BellAir.Stops(mist));
            if(NightReturn)LightStation();
            var eye=eyes.transform.position;
            if(skyLayer && eye.y>=0)
            {
                var sun=-ocean.sun.transform.forward;
                skyLayer.SetVector("_Breeze",new Vector4(localClock,1,.76f,.07f+.66f*mist));
                skyLayer.SetVector("_Daylight",new Vector4(sun.x,sun.y,sun.z,0));
                skyLayer.SetFloat("_Drift",BellAir.Drift(localClock));
                var rp=new RenderParams(skyLayer){camera=eyes,shadowCastingMode=ShadowCastingMode.Off,
                    receiveShadows=false,lightProbeUsage=LightProbeUsage.Off};
                Graphics.RenderMesh(rp,airCube,0,Matrix4x4.TRS(eye,Quaternion.identity,Vector3.one*16));
            }
            for(int i=0;i<tenders.Length;i++)
            {
                var b=BellAir.Boat(i,localClock,out var course);
                var p=P(b.X,b.Z);
                tenders[i].SetPositionAndRotation(p.U()+Vector3.up*ocean.DisplayHeight(p),
                    Quaternion.LookRotation(course.U())*Quaternion.Euler(0,0,2*Mathf.Sin(1.2f*localClock+i)));
            }
            for(int i=0;i<BellAir.Birds;i++)
            {
                var q=BellAir.Bird(i,localClock,wings,BellAir.GullVertices*i);
                resident.birds[i].position=P(q.X,q.Z).U()+Vector3.up*q.Y;
            }
            for(int i=0;i<wings.Length;i++)flying[i]=wings[i].U();
            wingMesh.vertices=flying;wingMesh.RecalculateNormals();wingMesh.RecalculateBounds();
            if(gullTakes!=null && gullTakes.Length==8)
                resident.Present(localClock,eye,bells[0].isPlaying||bells[1].isPlaying?.18f:.58f,mute);
        }
        void EndWeather()
        {
            if(skyLayer)Destroy(skyLayer);
            if(beamDepth)Destroy(beamDepth);
            if(beamScatter)Destroy(beamScatter);
            if(wingMesh)Destroy(wingMesh);
            if(tenderMesh)Destroy(tenderMesh);
        }
    }
}
