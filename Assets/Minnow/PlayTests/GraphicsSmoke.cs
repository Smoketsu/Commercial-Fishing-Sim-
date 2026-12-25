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
