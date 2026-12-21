using System.Collections;
using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A visual fixture only. Keep one trajectory for the depth and lighting runs.
    public sealed class WakeImage
    {
        // One-second samples of X, Z, heading (degrees) from the 50 Hz port trial.
        static readonly Vector3[] path={
            new Vector3(0,201.980f,0),new Vector3(0,208.174f,0),new Vector3(0,214.402f,0),
            new Vector3(0,220.594f,0),new Vector3(0,226.797f,0),new Vector3(0,233.007f,0),
            new Vector3(.195f,239.215f,-7.173f),new Vector3(-.181f,245.331f,-20.956f),
            new Vector3(-1.869f,251.086f,-36.622f),new Vector3(-4.946f,256.009f,-52.631f),
            new Vector3(-9.198f,259.869f,-68.567f),new Vector3(-14.302f,262.418f,-84.369f),
            new Vector3(-19.887f,263.316f,-93.572f),new Vector3(-25.684f,263.169f,-96.604f),
            new Vector3(-31.603f,262.613f,-97.603f),new Vector3(-37.586f,261.878f,-97.932f),
            new Vector3(-43.637f,261.090f,-98.040f),new Vector3(-49.003f,260.337f,-98.076f),
            new Vector3(-53.349f,259.715f,-98.087f),new Vector3(-56.936f,259.177f,-98.091f),
            new Vector3(-59.97f,258.75f,-98.093f)
        };
        static Vector3 Track(float t)
        {
            if(t<0)return path[0]+Vector3.up*(6.204f*t);
            int k=Mathf.FloorToInt(t);
            return Vector3.Lerp(path[k],path[k+1],t-k);
        }
        static float Blend(float a,float b,float t)=>Mathf.SmoothStep(0,1,Mathf.InverseLerp(a,b,t));

        enum Capture { Normal, Bands, Adaptive, Day, Storm }
        [UnityTest]
        public IEnumerator CalmPortTurn()=>Run(Capture.Normal);

        #if UNITY_EDITOR
        [UnityTest]
        public IEnumerator DepthBands()=>Run(Capture.Bands);
        [UnityTest]
        public IEnumerator AdaptiveClearance()=>Run(Capture.Adaptive);
        [UnityTest]
        public IEnumerator FoamDay()=>Run(Capture.Day);
        [UnityTest]
        public IEnumerator FoamStorm()=>Run(Capture.Storm);
        #endif

        // Freeze the original mesh and repeat just its trail triangles five
        // times. Last visible depth wins in a single draw with depth writes off.
        static void MakeBands(Mesh source,Mesh bands)
        {
            var uv=new List<Vector4>();
            source.GetUVs(0,uv);
            var src=source.vertices;
            var triangles=source.triangles;
            var points=new List<Vector3>();
            var codes=new List<Vector4>();
            var indices=new List<int>();
            var remap=new int[src.Length];
            for(int code=10;code<=14;code++)
            {
                for(int k=0;k<src.Length;k++)
                {
                    var v=uv[k];
                    if(v.w!=1 && v.w!=2)continue;
                    remap[k]=points.Count;
                    points.Add(src[k]);
                    codes.Add(new Vector4(v.x,v.y,v.z,code));
                }
                for(int k=0;k<triangles.Length;k+=3)
                {
                    float kind=uv[triangles[k]].w;
                    if(kind!=1 && kind!=2)continue;
                    for(int j=0;j<3;j++)indices.Add(remap[triangles[k+j]]);
                }
            }
            Assert.That(indices.Count,Is.GreaterThan(0),"No wake triangles");
            bands.Clear();
            bands.SetVertices(points);
            bands.SetUVs(0,codes);
            bands.SetTriangles(indices,0);
        }

        // Post-processed colors are approximate. Treat this as supporting
        // evidence and always keep the unmodified PNGs for pixel inspection.
        static void Report(int tick,Color32[] before,Color32[] trial,Color32[] mask,Color32[] repeat)
        {
            int stable=0,recovered=0,unchanged=0;
            for(int i=0;i<mask.Length;i++)
            {
                var m=mask[i];
                // Yellow or orange pixels passed only with 4 or 8 cm extra.
                if(m.r<125 || m.g<55 || m.b>70 || m.r<m.b+80)continue;
                if(before[i].g>30 || repeat[i].g>30)continue;
                stable++;
                if(trial[i].g>Mathf.Max(before[i].g,repeat[i].g)+30)recovered++;
                if(trial[i].g<=30)unchanged++;
            }
            Debug.Log($"Wake {tick} dark in both controls inside 4/8 cm bands: {stable}, green channel increased >30: {recovered}, still dark: {unchanged}");
        }

        // Use copies of the generated Sea Trial gear. Neither presentation
        // nor authoritative fishing state needs to advance for these shots.
        static void PlaceGear(SeaTrial trial,Transform parent,Mesh mesh,Camera cam)
        {
            var hull=trial.view.hull;
            var uv=new List<Vector4>();
            mesh.GetUVs(0,uv);
            var vertices=mesh.vertices;
            var stern=hull.TransformPoint(new Vector3(0,-.8f,-trial.ocean.settings.transom));
            var target=stern-hull.forward*2.7f;
            int row=-1;
            float closest=float.MaxValue;
            for(int k=1;k<uv.Count-1;k++)
            {
                if(uv[k].w!=1 || uv[k].x!=0 || uv[k].y<.32f)continue;
                float d=(vertices[k]-target).sqrMagnitude;
                if(d<closest){row=k;closest=d;}
            }
            Assert.That(row,Is.Positive,"No center row for gear test");
            var center=vertices[row];
            var side=(vertices[row+1]-vertices[row-1]).normalized;
            var rig=trial.view.fish.rods[0];
            var buoy=Object.Instantiate(trial.practiceBuoy,parent,false);
            buoy.position=center+side*.68f;
            buoy.gameObject.SetActive(true);
            var bob=Object.Instantiate(rig.bob,parent,false);
            bob.position=center-side*.6f;
            bob.gameObject.SetActive(true);
            var line=Object.Instantiate(rig.trace,parent,false);
            line.gameObject.SetActive(true);
            line.enabled=true;
            line.useWorldSpace=true;
            line.positionCount=3;
            line.SetPosition(0,bob.position+Vector3.up*.09f);
            line.SetPosition(1,center+Vector3.up*.045f);
            line.SetPosition(2,buoy.position+Vector3.up*.14f);
            cam.fieldOfView=44;
            cam.transform.position=center-hull.forward*3.1f+Vector3.up*1.8f+side*.46f;
            cam.transform.LookAt(center+hull.forward*.64f);
        }

        static void CheckGuard(Color32[] before,Color32[] after,Color32[] marked,Color32[] repeat,int width,int tick)
        {
            // Skip antialiased edges. Magenta identifies fragments rejected
            // by the opaque waterline check on history strips and prop boils.
            bool Protected(int i)=>marked[i].r>145 && marked[i].b>145 && marked[i].g<85;
            int count=0,changed=0,darkened=0;
            for(int i=width+1;i<marked.Length-width-1;i++)
            {
                if(!Protected(i) || !Protected(i-1) || !Protected(i+1) ||
                    !Protected(i-width) || !Protected(i+width))continue;
                if(Mathf.Abs(before[i].g-repeat[i].g)>8)continue;
                count++;
                if(after[i].g>Mathf.Max(before[i].g,repeat[i].g)+30)changed++;
                if(after[i].g<Mathf.Min(before[i].g,repeat[i].g)-30)darkened++;
            }
            Debug.Log($"Wake gear {tick}: {count} stable guard interior pixels, {changed} brightened >30, {darkened} darkened >30");
            if(count==0 || changed+darkened!=0)Debug.LogWarning("Inspect guard captures manually. No automatic clearance sign-off.");
        }

        // The control is the actual 7f9e71a light model, including fog.
        // Use the same sun direction as the new draw, even with the inlet clock.
        static Vector4 PreviousLight(Light sun,int preset,float extinction)
        {
            var c=sun.color.linear;
            float direct=sun.isActiveAndEnabled?sun.intensity*Mathf.Clamp01(-sun.transform.forward.y):0;
            float sky=19500*Mathf.Pow(2,preset==2?-1.8f:0);
            Vector3 rgb=(new Vector3(c.r,c.g,c.b)*direct+new Vector3(.68f,.84f,1)*sky)*(.19f/Mathf.PI);
            return new Vector4(rgb.x,rgb.y,rgb.z,extinction);
        }

        static void ReportLight(Capture mode,int tick,Color32[] before,Color32[] lit,Color32[] repeat)
        {
            int unstable=0,dimmer=0,brighter=0;
            for(int i=0;i<before.Length;i++)
            {
                if(Mathf.Abs(before[i].g-repeat[i].g)>8){unstable++;continue;}
                if(lit[i].g<Mathf.Min(before[i].g,repeat[i].g)-12)dimmer++;
                if(lit[i].g>Mathf.Max(before[i].g,repeat[i].g)+12)brighter++;
            }
            Debug.Log($"Wake {mode} {tick}: {unstable} control changes >8, {brighter} brighter and {dimmer} darker by >12 on stable pixels (green channel)");
        }

        static IEnumerator Run(Capture mode)
        {
            bool audit=mode!=Capture.Normal;
            bool lighting=mode==Capture.Day || mode==Capture.Storm;
            int preset=mode==Capture.Storm?2:0;
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)
                Assert.Ignore("Requires a graphics device and HDRP.");
            // Finish pending requests from the outgoing scene before HDRP
            // releases its buffers. This fence is solely for Play Mode tests.
            if(SystemInfo.supportsAsyncGPUReadback)AsyncGPUReadback.WaitAllRequests();
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            yield return null; // HullContact finds its Ocean in Start, which the warmup below reads
            var trial=SeaTrial.Active;
            var ocean=trial.ocean;
            var fx=ocean.contact;
            var hull=trial.view.hull;
            var cam=trial.eyes;
            var cameraPosition=cam.transform.position;
            var cameraRotation=cam.transform.rotation;
            var position=hull.position;
            var rotation=hull.rotation;
            float fov=cam.fieldOfView,dt=Time.captureDeltaTime;
            var target=cam.targetTexture;
            float scale=Time.timeScale;
            MeshFilter filter=null;
            MeshRenderer draw=null;
            Mesh original=null,bands=null,tangent=null;
            #if UNITY_EDITOR
            float waterRate=1,waterTime=0;
            #endif
            Material normal=null,probe=null,baseline=null,guard=null;
            GameObject gear=null;
            const int w=960,h=1080;
            var rt=new RenderTexture(w,h,24,RenderTextureFormat.ARGB32);
            var image=new Texture2D(w,h,TextureFormat.RGB24,false);
            string folder=Path.Combine(Application.temporaryCachePath,"MinnowWake-"+System.Guid.NewGuid().ToString("N"));
            void Pair(string name,int tick,Color32[] left,Color32[] right)
            {
                var pair=new Texture2D(2*w,h,TextureFormat.RGB24,false);
                try
                {
                    pair.SetPixels32(0,0,w,h,left);
                    pair.SetPixels32(w,0,w,h,right);
                    pair.Apply(false);
                    File.WriteAllBytes(Path.Combine(folder,$"{name}-{tick:D3}.png"),pair.EncodeToPNG());
                }
                finally {Object.Destroy(pair);}
            }
            void Save(string name,int tick)
            {
                var active=RenderTexture.active;
                try
                {
                    RenderTexture.active=rt;
                    image.ReadPixels(new Rect(0,0,w,h),0,0);
                    image.Apply(false);
                    File.WriteAllBytes(Path.Combine(folder,$"{name}-{tick:D3}.png"),image.EncodeToPNG());
                }
                finally {RenderTexture.active=active;}
            }
            try
            {
                Directory.CreateDirectory(folder);
                Debug.Log($"Wake {mode} camera captures in {folder}");
                trial.enabled=false;
                Time.timeScale=1;
                Time.captureDeltaTime=.04f;
                ocean.Set(preset,1,preset);
                ocean.Front(-1);
                ocean.Follow(19,true);
                cam.targetTexture=rt;
                cam.fieldOfView=51;
                #if UNITY_EDITOR
                if(lighting)
                {
                    // Warm at the same clock every time. An unavailable GPU
                    // slice is distinct from a bad inverse search on a crest.
                    waterRate=fx.CaptureWaterRate;
                    fx.CaptureWaterRate=0;
                    int ready=0,frames=0;
                    while(ready<5 && frames<100)
                    {
                        frames++;
                        yield return null;
                        int lost=ocean.DisplayMisses;
                        ocean.DisplayHeight(new V(0,0,47));
                        ocean.DisplayPlane(new V(2,0,43),out _);
                        ready=lost==ocean.DisplayMisses ? ready+1:0;
                    }
                    Debug.Log($"Wake {mode} ready in {frames} frames, warmup unavailable={ocean.DisplayUnavailable} rejected={ocean.DisplayRejected}");
                    Assert.That(ready,Is.EqualTo(5),"Native water never became ready");
                    fx.CaptureWaterRate=waterRate;
                }
                #endif
                for(int i=0;i<25;i++)yield return null;
                Assert.That(fx && fx.overlay && fx.overlay.isSupported,Is.True);
                if(audit)
                {
                    filter=fx.GetComponent<MeshFilter>();
                    draw=fx.GetComponent<MeshRenderer>();
                    original=filter.sharedMesh;
                    normal=draw.sharedMaterial;
                    probe=new Material(normal);
                    probe.EnableKeyword("MINNOW_WAKE_AUDIT");
                    Assert.IsTrue(probe.IsKeywordEnabled("MINNOW_WAKE_AUDIT"),"Import matching SailingFoam shader");
                    probe.SetFloat("_WakeAudit",1);
                    baseline=new Material(probe);
                    baseline.SetFloat("_WakeAudit",0);
                    if(lighting)
                    {
                        // Retain the previous opaque guard for the control.
                        baseline.SetFloat("_WakeAudit",5);
                        tangent=new Mesh{name="Previous tangent wake"};
                        probe.SetFloat("_WakeAudit",4);
                    }
                    if(mode==Capture.Bands)bands=new Mesh{name="Wake depth audit"};
                    else
                    {
                        guard=new Material(probe);
                        guard.SetFloat("_WakeAudit",2);
                    }
                    draw.sharedMaterial=baseline;
                }
                #if UNITY_EDITOR
                waterRate=fx.CaptureWaterRate;
                #endif
                int misses=ocean.DisplayMisses;
                int unavailable=ocean.DisplayUnavailable,rejected=ocean.DisplayRejected;
                int retries=ocean.DisplayRetries,recovered=ocean.DisplayRecovered;
                int wide=ocean.WideSearches,rescued=ocean.WideRecovered,limited=ocean.WideLimited;
                int firstLoss=int.MinValue,firstWide=int.MinValue;
                for(int tick=-625;tick<500;tick++)
                {
                    bool photo=tick==30 || tick==255 || tick==317 || tick==475;
                    #if UNITY_EDITOR
                    if(lighting && photo)
                    {
                        Time.timeScale=0;
                        fx.CaptureWaterRate=0;
                        // Let pending GPU readbacks settle before fitting either mesh.
                        for(int i=0;i<4;i++)yield return null;
                        waterTime=fx.CaptureWaterTime;
                    }
                    #endif
                    float t=tick*.04f;
                    var p=Track(t);
                    var rate=(p-Track(t-.04f))*25;
                    var origin=new V(p.x,0,p.y);
                    origin.Y=ocean.DisplayHeight(origin)+.8f;
                    var q=Quaternion.Euler(0,p.z,0);
                    var frame=new Frame(origin,q.N(),new V(rate.x,0,rate.y),
                        V.UnitY*(rate.z*Mathf.Deg2Rad),origin-V.UnitY*.85f);
                    hull.SetPositionAndRotation(origin.U(),q);
                    float hi=Blend(4,12,t),end=Blend(15,19.8f,t);
                    var angle=Quaternion.Euler(34+29*hi-12*end,
                        -29+13*Blend(0,5,t)+p.z*(1-.57f*hi),0);
                    var focus=hull.position+Vector3.up+hull.forward*(-5.65f-13*hi+10*end)
                        -Vector3.forward*(9*hi*(1-end));
                    cam.transform.SetPositionAndRotation(focus-angle*Vector3.forward*(23.5f+53*hi-36*end),angle);
                    int displayStart=ocean.DisplaySamples;
                    fx.Show(frame,1,45+t,t<16?.7f:0,cam,false);
                    if(firstWide==int.MinValue && ocean.WideSearches!=wide)firstWide=tick;
                    if(firstLoss==int.MinValue && ocean.DisplayMisses!=misses)
                    {
                        firstLoss=tick;
                        Debug.LogWarning($"Wake {mode} first unresolved projection at {tick}, unavailable={ocean.DisplayUnavailable-unavailable} rejected={ocean.DisplayRejected-rejected}");
                    }
                    if(audit)
                    {
                        // Show updates the live material, not its diagnostic copies.
                        var light=normal.GetVector("_FoamLight");
                        baseline.SetVector("_FoamLight",lighting?PreviousLight(ocean.sun,preset,light.w):light);
                        #if UNITY_EDITOR
                        if(lighting && photo)
                        {
                            int previousStart=ocean.DisplaySamples;
                            fx.CopyTangentSurface(frame,cam,tangent);
                            Debug.Log($"Wake {mode} {tick}: {original.vertexCount} vertices vs {tangent.vertexCount}, {previousStart-displayStart} live display queries, {ocean.DisplaySamples-previousStart} control mesh queries");
                            filter.sharedMesh=tangent;
                        }
                        #endif
                        probe.SetVector("_FoamLight",light);
                        if(guard)guard.SetVector("_FoamLight",light);
                    }
                    yield return null;
                    if(!photo)continue;
                    Assert.That(fx.Stations,Is.GreaterThan(10));
                    Save(lighting?"Before":"Exterior",tick);
                    if(!audit)continue;
                    // Lighting captures share a pose and a frozen water clock.
                    // The older depth tests continue to share a single mesh.
                    var before=image.GetPixels32();
                    Time.timeScale=0;
                    if(mode==Capture.Adaptive || lighting)
                    {
                        if(mode==Capture.Storm)
                        {
                            var oldLight=baseline.GetVector("_FoamLight");
                            baseline.SetVector("_FoamLight",normal.GetVector("_FoamLight"));
                            yield return null;
                            Save("LightOnly",tick);
                            baseline.SetVector("_FoamLight",oldLight);
                        }
                        draw.sharedMaterial=normal;
                        filter.sharedMesh=original;
                        yield return null;
                        Save(lighting?"After":"Adaptive",tick);
                        var lit=lighting?image.GetPixels32():null;
                        if(lighting)filter.sharedMesh=tangent;
                        draw.sharedMaterial=baseline;
                        yield return null;
                        Save("Repeat",tick);
                        if(lighting)
                        {
                            Pair("Pair",tick,before,lit);
                            ReportLight(mode,tick,before,lit,image.GetPixels32());
                            var light=normal.GetVector("_FoamLight");
                            Debug.Log($"Wake {mode} {tick}: {ocean.sun.intensity} lux, foam {light.ToString("F5")}, sea {ocean.Severity}, {ocean.DisplayMisses-misses} display misses");
                            Assert.That(light.w,Is.EqualTo(1f/(preset==2?85:2100)).Within(.00001f));
                            Assert.That(ocean.Severity,Is.EqualTo(preset).Within(.01f));
                        }
                        else Debug.Log($"Wake adaptive {tick}: {ocean.DisplayMisses-misses} display misses");
                        if(tick==30 || tick==475)
                        {
                            var oldPos=cam.transform.position;
                            var oldRot=cam.transform.rotation;
                            gear=new GameObject("Wake test tackle");
                            PlaceGear(trial,gear.transform,filter.sharedMesh,cam);
                            yield return null;
                            yield return null;
                            Save("GearBefore",tick);
                            var gearBefore=image.GetPixels32();
                            var control=gearBefore;
                            filter.sharedMesh=original;
                            if(lighting)
                            {
                                // Remove only the protected draws. Native foam, bow
                                // spray and all other material inputs remain identical.
                                draw.sharedMaterial=probe;
                                yield return null;
                                Save("GearNoWash",tick);
                                control=image.GetPixels32();
                            }
                            draw.sharedMaterial=normal;
                            yield return null;
                            Save(lighting?"GearAfter":"GearAdaptive",tick);
                            var corrected=image.GetPixels32();
                            if(lighting)Pair("GearPair",tick,gearBefore,corrected);
                            draw.sharedMaterial=guard;
                            yield return null;
                            Save("GearGuard",tick);
                            var protectedPixels=image.GetPixels32();
                            if(lighting)
                            {
                                draw.sharedMaterial=probe;
                                yield return null;
                                Save("GearNoWashRepeat",tick);
                                CheckGuard(control,corrected,protectedPixels,image.GetPixels32(),w,tick);
                                filter.sharedMesh=tangent;
                            }
                            draw.sharedMaterial=baseline;
                            yield return null;
                            Save("GearRepeat",tick);
                            if(!lighting)CheckGuard(control,corrected,protectedPixels,image.GetPixels32(),w,tick);
                            gear.SetActive(false);
                            Object.Destroy(gear);
                            gear=null;
                            cam.transform.SetPositionAndRotation(oldPos,oldRot);
                            cam.fieldOfView=51;
                        }
                        filter.sharedMesh=original;
                        #if UNITY_EDITOR
                        if(lighting)
                        {
                            Assert.That(fx.CaptureWaterTime,Is.EqualTo(waterTime).Within(.001f),"Water moved between controls");
                            fx.CaptureWaterRate=waterRate;
                        }
                        #endif
                        Time.timeScale=scale;
                        continue;
                    }
                    MakeBands(original,bands);
                    Debug.Log($"Wake {tick}: {bands.vertexCount/5} trail vertices, {bands.triangles.Length/15} triangles, {ocean.DisplayMisses-misses} display misses");
                    draw.sharedMaterial=probe;
                    yield return null;
                    Save("Trial08",tick);
                    var after=image.GetPixels32();
                    filter.sharedMesh=bands;
                    yield return null;
                    Save("Depth",tick);
                    var mask=image.GetPixels32();
                    filter.sharedMesh=original;
                    draw.sharedMaterial=baseline;
                    yield return null;
                    Save("Repeat",tick);
                    Report(tick,before,after,mask,image.GetPixels32());
                    Time.timeScale=scale;
                }
                Debug.Log($"Wake {mode} course, retries={ocean.DisplayRetries-retries} recovered={ocean.DisplayRecovered-recovered} unavailable={ocean.DisplayUnavailable-unavailable} rejected={ocean.DisplayRejected-rejected}");
                Debug.Log($"Wake {mode} prior rejects={ocean.WideSearches-wide} recovered by wide search={ocean.WideRecovered-rescued} budget hits={ocean.WideLimited-limited} first wide tick={(firstWide==int.MinValue?"none":firstWide.ToString())}");
                Assert.That(ocean.DisplayMisses,Is.EqualTo(misses),"Inspect display projections");
                Assert.That(ocean.WideRecovered-rescued,Is.EqualTo(ocean.WideSearches-wide),"Unresolved native wake search");
            }
            finally
            {
                Time.timeScale=scale;
                Time.captureDeltaTime=dt;
                if(filter && original)filter.sharedMesh=original;
                if(draw && normal)draw.sharedMaterial=normal;
                if(gear)Object.Destroy(gear);
                if(guard)Object.Destroy(guard);
                if(baseline)Object.Destroy(baseline);
                if(probe)Object.Destroy(probe);
                if(bands)Object.Destroy(bands);
                if(tangent)Object.Destroy(tangent);
                #if UNITY_EDITOR
                if(fx && lighting)fx.CaptureWaterRate=waterRate;
                if(SystemInfo.supportsAsyncGPUReadback)AsyncGPUReadback.WaitAllRequests();
                #endif
                if(fx)fx.Clear();
                if(preset!=0 && ocean)ocean.Set(0,1,0);
                hull.SetPositionAndRotation(position,rotation);
                cam.targetTexture=target;
                cam.fieldOfView=fov;
                cam.transform.SetPositionAndRotation(cameraPosition,cameraRotation);
                trial.enabled=true;
                rt.Release();
                Object.Destroy(rt);
                Object.Destroy(image);
            }
        }
    }
}
