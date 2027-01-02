using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using NUnit.Framework;
using Unity.Profiling;
using Unity.Profiling.LowLevel;
using Unity.Profiling.LowLevel.Unsafe;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // Turns the player's head on the How to fish trip at each graphics level. Logs the frame times and saves a picture of each.
    public sealed class GraphicsSmoke
    {
        [UnityTest,Timeout(180000)]
        public IEnumerator EveryLevelDrawsWhatItPromises()
        {
            if(SystemInfo.graphicsDeviceType==UnityEngine.Rendering.GraphicsDeviceType.Null)
                Assert.Ignore("This test requires a graphics device and HDRP.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            yield return null;
            var yaw=typeof(SeaTrial).GetField("yaw",BindingFlags.Instance|BindingFlags.NonPublic); // Where the player looks, degrees.
            var view=trial.eyes.GetComponent<HDAdditionalCameraData>();
            string folder=Path.Combine(Application.temporaryCachePath,"Graphics"); // Same place as the other tests' pictures.
            Directory.CreateDirectory(folder);
            int sync=QualitySettings.vSyncCount;                 // Put back at the end. Waiting for the screen would hide the cost.
            int halved=QualitySettings.globalTextureMipmapLimit; // The same, for the size of the pictures on models.
            try
            {
                QualitySettings.vSyncCount=0;
                trial.HostTrial();
                yield return new WaitForSecondsRealtime(4);
                Assert.That(trial.net.IsHost,Is.True);
                // The last run has the old picture, blur included, so the two can be compared.
                foreach(var (level,blur) in new[]{(GraphicsLevel.Low,false),(GraphicsLevel.Medium,false),(GraphicsLevel.High,false),(GraphicsLevel.High,true)})
                {
                    string name=level+(blur ? " with blur":"");
                    var choice=GraphicsChoice.Of(level);
                    trial.UseGraphics(level,blur);
                    yaw.SetValue(trial,0f);
                    for(int i=0;i<60;i++)yield return null;      // New shadow and picture sizes settle.
                    Assert.That(view.renderingPathCustomFrameSettings.IsEnabled(FrameSettingsField.MotionBlur),Is.EqualTo(blur),name+" blur");
                    int full=trial.eyes.pixelWidth,drawn=HDCamera.GetOrCreate(trial.eyes).actualWidth; // Pixels across the screen, and across the 3D picture.
                    Assert.That(drawn,Is.EqualTo(full*choice.Scale/100).Within(4),name+" picture size. Generate Sea Trial again if it is full size");
                    Assert.That(QualitySettings.globalTextureMipmapLimit,Is.EqualTo(choice.Halved),name+" pictures on models");
                    var times=new List<float>();                 // Every frame, milliseconds.
                    for(float left=5;left>0;left-=Time.unscaledDeltaTime)
                    {
                        yaw.SetValue(trial,Mathf.Repeat((float)yaw.GetValue(trial)+120*Time.unscaledDeltaTime,360)); // A brisk turn, 120 degrees a second.
                        yield return null;
                        times.Add(Time.unscaledDeltaTime*1000);
                    }
                    float sum=0;foreach(float ms in times)sum+=ms;
                    times.Sort();
                    Debug.Log($"Graphics {name}: {full} px screen, {drawn} px drawn, {sum/times.Count:F2} ms average, {times[times.Count*95/100]:F2} ms p95, {times.Count} frames, "+
                        // All pictures in use, and everything the graphics driver holds for the game.
                        $"{Texture.currentTextureMemory/1048576} MB of pictures, {UnityEngine.Profiling.Profiler.GetAllocatedMemoryForGraphicsDriver()/1048576} MB on the card");
                    yaw.SetValue(trial,30f);                     // The same view for every picture, one frame into a turn.
                    yield return null;
                    yaw.SetValue(trial,33f);
                    yield return new WaitForEndOfFrame();
                    var shot=ScreenCapture.CaptureScreenshotAsTexture();
                    File.WriteAllBytes(Path.Combine(folder,name+".png"),shot.EncodeToPNG());
                    Object.Destroy(shot);
                    Debug.Log("Picture: "+Path.Combine(folder,name+".png"));
                }
            }
            finally{QualitySettings.vSyncCount=sync;QualitySettings.globalTextureMipmapLimit=halved;trial.net.Shutdown();}
        }

        // Holds the whole game still for pictures: nobody moves the camera, no text covers it, and the boat stays afloat where she is.
        // Switching off SeaTrial alone is not enough. It holds the boat up, so she would fall through the sea while the pictures are taken.
        static void Freeze(SeaTrial trial){Time.timeScale=0;trial.enabled=false;}

        // Beams in the haze on High: each place with them and without, for the eye, and what they cost. Guide: Docs/Light-In-Fog.md.
        [UnityTest,Timeout(480000)]
        public IEnumerator LightShowsInTheFog()
        {
            if(SystemInfo.graphicsDeviceType==UnityEngine.Rendering.GraphicsDeviceType.Null)
                Assert.Ignore("This test requires a graphics device and HDRP.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            yield return null;
            string folder=Path.Combine(Application.temporaryCachePath,"Graphics"); // Same place as the other tests' pictures.
            Directory.CreateDirectory(folder);
            int sync=QualitySettings.vSyncCount;                 // Put back at the end. Waiting for the screen would hide the cost.
            var eyes=trial.eyes.transform;
            var faint=new List<(string name,float gain)>();      // How much brighter the beam makes the picture, for each night view of the deck.
            try
            {
                QualitySettings.vSyncCount=0;
                foreach(bool night in new[]{false,true})
                {
                    if(night)trial.HostSquidTrial();else trial.HostTrial();
                    yield return new WaitForSecondsRealtime(4);
                    Assert.That(trial.net.IsHost,Is.True);
                    trial.UseGraphics(GraphicsLevel.High,false);
                    var haze=GameObject.Find("Light in the fog");
                    Assert.That(haze,Is.Not.Null,"High draws light in the fog");
                    foreach(int weather in new[]{0,1,2})         // Clear, overcast, rain.
                    {
                        Time.timeScale=1;trial.enabled=true;     // The sky follows the weather only while the game runs.
                        trial.ocean.Set(trial.ocean.SeaState,trial.ocean.Gain,weather);
                        yield return new WaitForSecondsRealtime(9); // The light eases over, and the sky follows it.
                        Freeze(trial);
                        var hull=trial.view.hull;
                        var sun=trial.ocean.sun.transform.forward;sun.y=0;
                        var deck=hull.GetComponentsInChildren<LampGlow>().FirstOrDefault(l=>l.casts); // One of the two deck lamps.
                        Assert.That(deck,Is.Not.Null,"the deck lamps burn");
                        var berth=trial.inlet.transform.TransformPoint(Harbor.Berth.U()+new Vector3(-16.55f,3.65f,0)); // The middle lamp of Gull Inlet's yard, see InletArt.YardLamps.
                        var lamp=trial.inlet.GetComponentsInChildren<LampGlow>(true).OrderBy(l=>(l.transform.position-berth).sqrMagnitude).First();
                        for(var t=lamp.transform;t;t=t.parent)t.gameObject.SetActive(true); // By day, and from afar, the harbor keeps it off.
                        var views=new List<(string name,Vector3 from,Vector3 to)>{
                            ("deck",hull.TransformPoint(new Vector3(2.6f,3.2f,-9)),hull.TransformPoint(new Vector3(0,2.5f,0))),
                            ("against the sun",hull.position+sun.normalized*14+Vector3.up*2.5f,hull.position+Vector3.up*3),
                            ("at the wheel",hull.TransformPoint(new Vector3(0,2,1.9f)),hull.TransformPoint(new Vector3(0,1.7f,12))),
                            ("quay lamp",lamp.transform.position+new Vector3(8,-.6f,6),lamp.transform.position+Vector3.down)}; // From over the water.
                        foreach(var (place,from,to) in views)
                        {
                            eyes.SetPositionAndRotation(from,Quaternion.LookRotation(to-from));
                            string name=$"Haze {(night?"night":"day")} {new[]{"clear","overcast","rain"}[weather]} {place}";
                            var near=(place=="quay lamp"?lamp:deck).transform;
                            var spot=trial.eyes.WorldToScreenPoint(near.position+near.forward*.9f); // In the beam, 0.9 m from the lamp.
                            var cost=new float[3];               // Milliseconds a frame: as on Medium, with beams alone, and with the deck lamps' shadows too.
                            var bright=new float[3];             // How bright the picture is at that spot, 0 to 1.
                            for(int lit=0;lit<3;lit++)
                            {
                                haze.SetActive(lit>0);LampGlow.Draw(lit>0,lit==2);
                                for(int i=0;i<30;i++)yield return null;
                                var clock=System.Diagnostics.Stopwatch.StartNew();
                                for(int i=0;i<120;i++)yield return null;
                                cost[lit]=(float)clock.Elapsed.TotalMilliseconds/120;
                                yield return new WaitForEndOfFrame();
                                var shot=ScreenCapture.CaptureScreenshotAsTexture();
                                const int half=10;               // Pixels from the spot to the edge of the square that is measured.
                                int x=(int)spot.x-half,y=(int)spot.y-half;
                                if(x>=0 && y>=0 && x+2*half<=shot.width && y+2*half<=shot.height)
                                    bright[lit]=shot.GetPixels(x,y,2*half,2*half).Average(c=>c.grayscale);
                                if(lit!=1)File.WriteAllBytes(Path.Combine(folder,$"{name} {lit/2}.png"),shot.EncodeToPNG());
                                Object.Destroy(shot);
                            }
                            Debug.Log($"{name}: {cost[0]:F2} ms a frame without beams, {cost[1]:F2} with them, {cost[2]:F2} with lamp shadows too. "+
                                $"Brightness in the lamp's beam {bright[0]:F3}, {bright[1]:F3}, {bright[2]:F3}. {Path.Combine(folder,name)}");
                            if(night && place=="deck")faint.Add((name,bright[1]-bright[0]));
                        }
                    }
                    Time.timeScale=1;trial.enabled=true;
                    trial.net.Shutdown();
                    yield return new WaitForSecondsRealtime(2);
                }
                foreach(var (name,gain) in faint)Assert.That(gain,Is.GreaterThan(.04f),name+": the deck lamp's beam shows"); // Last, so that every picture is there.
                trial.UseGraphics(GraphicsLevel.Low,false);
                Assert.That(GameObject.Find("Light in the fog"),Is.Null,"Low draws none");
                Assert.That(Object.FindObjectsByType<HDAdditionalLightData>(FindObjectsSortMode.None).Where(l=>l.GetComponent<LampGlow>()).All(l=>l.volumetricDimmer==0),Is.True,"no beams on Low");
            }
            finally{QualitySettings.vSyncCount=sync;Time.timeScale=1;trial.enabled=true;trial.net.Shutdown();}
        }

        // Mirrors in the sea with and without ray tracing, for the eye, and what the rays cost. Guide: Docs/Ray-Tracing.md.
        [UnityTest,Timeout(180000)]
        public IEnumerator RaysMirrorWhatTheCameraMisses()
        {
            if(!SeaTrial.CanTrace && !SystemInfo.supportsRayTracing)Assert.Ignore("This test requires a graphics card with ray tracing, and Direct3D 12.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            Assert.That(SeaTrial.CanTrace,Is.True,"Generate Sea Trial again");
            var trial=SeaTrial.Active;
            yield return null;
            string folder=Path.Combine(Application.temporaryCachePath,"Graphics"); // Same place as the other tests' pictures.
            Directory.CreateDirectory(folder);
            int sync=QualitySettings.vSyncCount;                 // Put back at the end. Waiting for the screen would hide the cost.
            try
            {
                QualitySettings.vSyncCount=0;
                trial.HostTrial();
                yield return new WaitForSecondsRealtime(4);
                trial.UseGraphics(GraphicsLevel.High,false);
                yield return new WaitForSecondsRealtime(2);
                Freeze(trial);
                var hull=trial.view.hull;
                // Where the camera stands and what it looks at, world metres.
                var views=new (string name,Vector3 from,Vector3 to)[]{
                    ("beside the hull",hull.TransformPoint(new Vector3(9,2.2f,0)),hull.TransformPoint(new Vector3(3,-1.5f,0))), // The cabin is above the picture.
                    ("quay",new Vector3(12,3,-80),new Vector3(-12,-3,-94)),
                    ("open water",new Vector3(-66,2.4f,60),new Vector3(-110,0,90))};
                foreach(var (place,from,to) in views)
                {
                    trial.eyes.transform.SetPositionAndRotation(from,Quaternion.LookRotation(to-from));
                    var cost=new float[2];                       // Milliseconds a frame without rays, and with them.
                    for(int on=0;on<2;on++)
                    {
                        trial.UseGraphics(GraphicsLevel.High,false,on==1);
                        for(int i=0;i<60;i++)yield return null;
                        var clock=System.Diagnostics.Stopwatch.StartNew();
                        for(int i=0;i<120;i++)yield return null;
                        cost[on]=(float)clock.Elapsed.TotalMilliseconds/120;
                        yield return new WaitForEndOfFrame();
                        var shot=ScreenCapture.CaptureScreenshotAsTexture();
                        File.WriteAllBytes(Path.Combine(folder,$"Rays {place} {on}.png"),shot.EncodeToPNG());
                        Object.Destroy(shot);
                    }
                    Debug.Log($"Rays {place}: {cost[0]:F2} ms a frame without, {cost[1]:F2} with them. {folder}");
                }
                Assert.That(GameObject.Find("Ray-traced mirrors"),Is.Not.Null,"High draws them when asked");
                trial.UseGraphics(GraphicsLevel.Medium,false,true);
                Assert.That(GameObject.Find("Ray-traced mirrors"),Is.Null,"Medium never does");
            }
            finally{QualitySettings.vSyncCount=sync;Time.timeScale=1;trial.enabled=true;trial.net.Shutdown();}
        }

        // Gull Inlet's land in its textures and in its old plain paint, for the eye, and what the textures cost. Guide: Docs/Land-Materials.md.
        [UnityTest,Timeout(180000)]
        public IEnumerator GullInletLandHasTextures()
        {
            if(SystemInfo.graphicsDeviceType==UnityEngine.Rendering.GraphicsDeviceType.Null)
                Assert.Ignore("This test requires a graphics device and HDRP.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            yield return null;
            string folder=Path.Combine(Application.temporaryCachePath,"Graphics"); // Same place as the other tests' pictures.
            Directory.CreateDirectory(folder);
            int sync=QualitySettings.vSyncCount;                 // Put back at the end. Waiting for the screen would hide the cost.
            try
            {
                QualitySettings.vSyncCount=0;
                trial.HostTrial();
                yield return new WaitForSecondsRealtime(4);
                trial.UseGraphics(GraphicsLevel.High,false);
                yield return new WaitForSecondsRealtime(2);
                Assert.That(trial.inlet.land,Is.Not.Null,"Generate Sea Trial again");
                Freeze(trial);
                // Where the camera stands and what it looks at, world metres.
                var views=new (string name,Vector3 from,Vector3 to)[]{
                    ("quay",new Vector3(20,4,-72),new Vector3(-60,14,-85)),("lighthouse",new Vector3(-20,4,-60),new Vector3(-190,40,260)),
                    ("rocky shore",new Vector3(-66,2.4f,60),new Vector3(-110,6,90)),("beach",new Vector3(-92,2.2f,62),new Vector3(-99,3.5f,60)),
                    ("mountains",new Vector3(30,5,0),new Vector3(-700,60,500))};
                foreach(var (place,from,to) in views)
                {
                    trial.eyes.transform.SetPositionAndRotation(from,Quaternion.LookRotation(to-from));
                    var cost=new float[2];                       // Milliseconds a frame in plain paint, and with the textures.
                    for(int real=0;real<2;real++)
                    {
                        trial.inlet.Flatten(real==0);
                        for(int i=0;i<30;i++)yield return null;
                        var clock=System.Diagnostics.Stopwatch.StartNew();
                        for(int i=0;i<120;i++)yield return null;
                        cost[real]=(float)clock.Elapsed.TotalMilliseconds/120;
                        yield return new WaitForEndOfFrame();
                        var shot=ScreenCapture.CaptureScreenshotAsTexture();
                        File.WriteAllBytes(Path.Combine(folder,$"Land {place} {real}.png"),shot.EncodeToPNG());
                        Object.Destroy(shot);
                    }
                    Debug.Log($"Land {place}: {cost[0]:F2} ms a frame in plain paint, {cost[1]:F2} with textures. {folder}");
                }
            }
            finally{QualitySettings.vSyncCount=sync;Time.timeScale=1;trial.enabled=true;trial.net.Shutdown();}
        }

        // Which part of the game takes the time, for the processor on Low and for the graphics card on Low and High. Only logs: a slow PC is no failure.
        [UnityTest,Timeout(240000)]
        public IEnumerator WhereTheTimeGoes()
        {
            if(SystemInfo.graphicsDeviceType==UnityEngine.Rendering.GraphicsDeviceType.Null)
                Assert.Ignore("This test requires a graphics device and HDRP.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            yield return null;
            const BindingFlags hidden=BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public;
            var yaw=typeof(SeaTrial).GetField("yaw",hidden);     // Where the player looks, degrees.
            var watch=(Watch)typeof(SeaTrial).GetField("sim",hidden).GetValue(trial); // The host's rules, which hold the throttle.
            // Unity's own timers worth reading: whole threads and phases, and every script of the game.
            var wanted=new Regex(@"Minnow|\[Invoke\]|Thread Frame Time|GPU Frame Time|PlayerLoop$|BehaviourUpdate$|GUI\.|RenderLoop|WaitFor|Physics\.(Simulate|Processing)|Cull|Water|GC\.Collect");
            int sync=QualitySettings.vSyncCount;                 // Put back at the end.
            int halved=QualitySettings.globalTextureMipmapLimit; // The same, for the size of the pictures on models.
            try
            {
                QualitySettings.vSyncCount=0;
                trial.HostTrial();
                yield return new WaitForSecondsRealtime(4);
                Assert.That(trial.net.IsHost,Is.True);
                Debug.Log("Unity can time the graphics card: "+SystemInfo.supportsGpuRecorder);
                // card: times each step on the graphics card. Otherwise the wanted timers on the processor.
                foreach(var (name,level,throttle,card) in new[]{("lying still",GraphicsLevel.Low,0f,false),("on the card, Low",GraphicsLevel.Low,0f,true),
                    ("on the card, High",GraphicsLevel.High,0f,true),("under way",GraphicsLevel.Low,1f,false)})
                {
                    trial.UseGraphics(level,false);
                    watch.Throttle=throttle;
                    yield return new WaitForSecondsRealtime(throttle>0 ? 12:2); // Speed and a full wake take a while.
                    var all=new List<ProfilerRecorderHandle>();  // Listed late, because a timer exists only after its first use.
                    ProfilerRecorderHandle.GetAvailable(all);
                    var timers=new List<(string name,ProfilerRecorder timer)>();
                    foreach(var handle in all)
                    {
                        var about=ProfilerRecorderHandle.GetDescription(handle);
                        if(about.UnitType!=ProfilerMarkerDataUnit.TimeNanoseconds ||
                            !(card ? (about.Flags&MarkerFlags.SampleGPU)!=0:wanted.IsMatch(about.Name)))continue;
                        var timer=new ProfilerRecorder(handle,1,card ? ProfilerRecorderOptions.Default|ProfilerRecorderOptions.GpuRecorder:ProfilerRecorderOptions.Default);
                        timer.Start();timers.Add((about.Name,timer));
                    }
                    try
                    {
                        const int frames=300;
                        var sum=new double[timers.Count];        // Nanoseconds over all frames.
                        yield return null;                       // A timer's first value comes a frame later.
                        float start=Time.realtimeSinceStartup;   // Seconds.
                        int samples=trial.ocean.Samples+trial.ocean.DisplaySamples; // Water heights asked for so far.
                        for(int f=0;f<frames;f++)
                        {
                            yaw.SetValue(trial,Mathf.Repeat((float)yaw.GetValue(trial)+120*Time.unscaledDeltaTime,360));
                            yield return null;
                            for(int i=0;i<sum.Length;i++)sum[i]+=timers[i].timer.LastValue;
                        }
                        float average=(Time.realtimeSinceStartup-start)*1000/frames; // Milliseconds a frame.
                        samples=trial.ocean.Samples+trial.ocean.DisplaySamples-samples;
                        // Timers sit inside each other, so the lines do not add up to the frame.
                        var text=new StringBuilder($"Time {name}: {average:F2} ms a frame, {samples/(float)frames:F1} water heights a frame\n");
                        foreach(int i in Enumerable.Range(0,sum.Length).OrderByDescending(i=>sum[i]).Take(45))
                            text.AppendLine($"{sum[i]/frames/1e6:F3} ms  {timers[i].name}");
                        Debug.Log(text);
                    }
                    finally{foreach(var (_,timer) in timers)timer.Dispose();}
                }
            }
            finally{QualitySettings.vSyncCount=sync;QualitySettings.globalTextureMipmapLimit=halved;trial.net.Shutdown();}
        }
    }
}
