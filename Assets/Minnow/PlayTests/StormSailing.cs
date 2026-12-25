#if UNITY_EDITOR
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
    // Two views of one host. A fresh camera pair and a single telemetry
    // stream per take, never a second simulation to get a different angle.
    public sealed partial class StormSailing
    {
        const int Steps=800,Settle=250;
        const int W=960,H=540;
        const string Scene="Assets/MinnowGenerated/SeaTrial.unity";
        static readonly string[] Views={"Helm","Exterior"};

        // Milliseconds. Four takes and four films took 166 s once, too close to the 180 s default.
        [UnityTest,Explicit,Timeout(600000)]
        public IEnumerator PairedGameplay()
        {
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)
                Assert.Ignore("Storm sailing requires graphics and HDRP");
            var folder=Path.Combine(Application.temporaryCachePath,"StormGameplay-"+System.Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(folder);
            Debug.Log("Storm gameplay folder "+folder);
            string[] courses={"Ahead","Astern"};
            float[] response=new float[4],brightness=new float[8];
            int[] misses=new int[4];
            float dt=Time.captureDeltaTime,scale=Time.timeScale;
            try
            {
                Time.timeScale=1;
                Time.captureDeltaTime=Motor.Dt;
                for(int n=0;n<4;n++)
                {
                    yield return SceneManager.LoadSceneAsync(Scene);
                    var trial=SeaTrial.Active;
                    trial.HostTrial();
                    for(int wait=0;wait<500 && trial.Latest.Tick<50;wait++)yield return null;
                    Assert.That(trial.Latest.Tick,Is.GreaterThanOrEqualTo(50),"Host did not board");
                    yield return Take(trial,folder,courses[n/2],n,response,brightness,misses);
                    yield return Disconnect();
                }
            }
            finally
            {
                Time.timeScale=scale;
                Time.captureDeltaTime=dt;
            }
            // Preserve all source frames even if the platform encoder fails.
            foreach(string course in courses)
            foreach(string view in Views)
                yield return StormMovies.Encode(folder,course,view,W,H,Steps/2);
            for(int n=0;n<4;n++)
                Assert.That(misses[n],Is.Zero,$"Projection loss in take {n}. See Storm log for type.");
            for(int pair=0;pair<4;pair++)
            {
                int b=4*(pair/2)+pair%2;
                Assert.That(brightness[b+2],Is.GreaterThan(brightness[b]*1.2f),"Review "+Views[pair%2]+" storm exposure");
            }
            Assert.That(response[3],Is.GreaterThan(response[1]),"Review native travel direction");
        }

        [UnityTearDown]
        public IEnumerator Disconnect()
        {
            var trial=SeaTrial.Active;
            if(trial && trial.net && trial.net.IsListening)trial.net.Shutdown();
            for(int i=0;i<100 && trial && trial.net && (trial.net.IsListening || trial.net.ShutdownInProgress);i++)
                yield return null;
            yield return null;
            yield return null;
            if(SystemInfo.supportsAsyncGPUReadback)AsyncGPUReadback.WaitAllRequests();
        }

        static IEnumerator Take(SeaTrial trial,string folder,string course,int run,float[] response,float[] brightness,int[] misses)
        {
            bool before=run%2==0;
            var ocean=trial.ocean;
            var fx=ocean.contact;
            var boat=trial.vessel;
            var helm=trial.eyes;
            var original=helm.targetTexture;
            var outside=Object.Instantiate(helm);
            outside.tag="Untagged";
            outside.name="Storm exterior";
            if(outside.TryGetComponent<AudioListener>(out var listener))listener.enabled=false;
            var textures=new[]{new RenderTexture(W,H,24,RenderTextureFormat.ARGB32),
                new RenderTexture(W,H,24,RenderTextureFormat.ARGB32)};
            var image=new Texture2D(W,H,TextureFormat.RGBA32,false);
            string name=course+(before?"Before":"After");
            int helmFrame=-1,deckFrame=-1;
            void Position(ScriptableRenderContext context,List<Camera> cameras)
            {
                if(cameras.Contains(outside))trial.PlaceStormCamera(outside);
            }
            void Rendered(ScriptableRenderContext context,Camera camera)
            {
                if(camera==helm)helmFrame=Time.frameCount;
                if(camera==outside)deckFrame=Time.frameCount;
            }
            try
            {
                helm.targetTexture=textures[0];
                outside.targetTexture=textures[1];
                RenderPipelineManager.beginContextRendering+=Position;
                RenderPipelineManager.endCameraRendering+=Rendered;
                var foam=fx.GetComponent<MeshRenderer>().sharedMaterial;
                Assert.That(foam.GetTexture("_Froth").name,Is.EqualTo("MinnowFoam001"));
                Assert.That(foam.GetTexture("_Lace").name,Is.EqualTo("MinnowFoam003"));
                Assert.That(foam.GetTexture("_Spume").name,Is.EqualTo("MinnowSpume"));
                // The seventh reply measured positive flux on this axis in
                // every run. Keep the course fixed across all comparisons.
                float a=ocean.settings.direction*Mathf.Deg2Rad;
                V axis=new V(Mathf.Cos(a),0,Mathf.Sin(a));
                ocean.Set(2,1,2);
                ocean.CompareStormPresentation(before);
                ocean.Follow(18,true);
                for(int warm=0;warm<20;warm++)yield return null;
                // "Ahead" sails toward the coast, about 103 m in a take. From 60 m farther out she stays in deep water.
                trial.StartStormTake(before,new V(0,0,150)+(run<2?60*axis:V.Zero),run<2?-axis:axis);
                Assert.That(ocean.EncounterEnabled && boat.seaSettings && !boat.StockDrive,Is.True);
                Assert.That(ocean.CameraEV,Is.EqualTo(before?12.6f:10.5f).Within(.02f));
                int hits=0,shots=0,first=trial.Latest.Tick;
                int lost=ocean.Misses,spikes=ocean.Spikes,display=ocean.DisplayMisses;
                float peak=0;
                using var csv=new StreamWriter(Path.Combine(folder,name+".csv"));
                csv.WriteLine("tick,host_tick,frame,clock,x,y,z,heading,pitch,roll,speed_kn,slam_mps2,strike,following,stern_mps2,rudder,prop_wet,misses,spikes,display_misses,ev");
                for(int i=-Settle;i<Steps;i++)
                {
                    var snap=trial.Latest;
                    if(i>=0)
                    {
                        Assert.That(snap.Tick,Is.EqualTo(first+i+Settle),"Skipped or duplicated host step");
                        Assert.That(snap.Pilot,Is.Not.Zero,"Lost helm");
                        var f=snap.Hull;
                        var e=boat.Encounter;
                        if(e.Strike)hits++;
                        response[run]+=e.Following/Steps;
                        peak=Mathf.Max(peak,e.Slam);
                        var angles=f.Rotation.U().eulerAngles;
                        float pitch=Mathf.DeltaAngle(0,angles.x),roll=Mathf.DeltaAngle(0,angles.z);
                        float speed=Fishery.Flat(f.Velocity).Length()*1.94384f;
                        Assert.That(f.Direction(V.UnitY).Y,Is.GreaterThan(.45f),"Unstable rotation");
                        csv.WriteLine(System.FormattableString.Invariant($"{i},{snap.Tick},{Time.frameCount},{fx.CaptureWaterTime:F4},{f.Origin.X:F3},{f.Origin.Y:F3},{f.Origin.Z:F3},{f.Heading:F3},{pitch:F3},{roll:F3},{speed:F3},{e.Slam:F4},{(e.Strike?1:0)},{e.Following:F4},{e.Stern:F4},{e.Rudder:F4},{boat.PropWet:F4},{ocean.Misses-lost},{ocean.Spikes-spikes},{ocean.DisplayMisses-display},{ocean.CameraEV:F2}"));
                    }
                    int frame=Time.frameCount;
                    yield return null;
                    if(i<0 || i%2!=0)continue;
                    Assert.That(helmFrame,Is.EqualTo(frame),"Missing helm render");
                    Assert.That(deckFrame,Is.EqualTo(frame),"Missing exterior render");
                    for(int j=0;j<2;j++)
                    {
                        var active=RenderTexture.active;
                        try
                        {
                            RenderTexture.active=textures[j];
                            image.ReadPixels(new Rect(0,0,W,H),0,0,false);
                            image.Apply(false);
                            File.WriteAllBytes(Path.Combine(folder,$"{name}-{Views[j]}-{shots:D4}.jpg"),image.EncodeToJPG(94));
                            if(shots%25==0)brightness[run*2+j]+=Mean(image)/(Steps/50);
                        }
                        finally{RenderTexture.active=active;}
                    }
                    shots++;
                }
                Debug.Log($"Storm {name} paired={shots} helm={brightness[run*2]:F1} exterior={brightness[run*2+1]:F1} follow={response[run]:F3} strikes={hits} peak={peak:F3} spikes={ocean.Spikes-spikes} hostMiss={ocean.Misses-lost} displayMiss={ocean.DisplayMisses-display} recovered={ocean.DisplayRecovered} unavailable={ocean.DisplayUnavailable} rejected={ocean.DisplayRejected}");
                Assert.That(shots,Is.EqualTo(Steps/2));
                // Never lose a take to a failed quality check. Encode all four
                // movies before reporting projection or exposure failures.
                misses[run]=(ocean.Misses-lost)+(ocean.DisplayMisses-display);
            }
            finally
            {
                RenderPipelineManager.beginContextRendering-=Position;
                RenderPipelineManager.endCameraRendering-=Rendered;
                outside.enabled=false;
                outside.targetTexture=null;
                helm.targetTexture=original;
                trial.StopStormTake();
                if(SystemInfo.supportsAsyncGPUReadback)AsyncGPUReadback.WaitAllRequests();
                foreach(var rt in textures){rt.Release();Object.Destroy(rt);}
                Object.Destroy(outside.gameObject);
                Object.Destroy(image);
            }
        }

        static float Mean(Texture2D image)
        {
            var pixels=image.GetPixels32();
            float sum=0;
            for(int i=0;i<pixels.Length;i+=5)
            {
                var p=pixels[i];
                sum+=.2126f*p.r+.7152f*p.g+.0722f*p.b;
            }
            return 5*sum/pixels.Length;
        }
    }
}
#endif
