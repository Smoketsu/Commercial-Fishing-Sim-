using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using NUnit.Framework;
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
                    var times=new List<float>();                 // Every frame, milliseconds.
                    for(float left=5;left>0;left-=Time.unscaledDeltaTime)
                    {
                        yaw.SetValue(trial,Mathf.Repeat((float)yaw.GetValue(trial)+120*Time.unscaledDeltaTime,360)); // A brisk turn, 120 degrees a second.
                        yield return null;
                        times.Add(Time.unscaledDeltaTime*1000);
                    }
                    float sum=0;foreach(float ms in times)sum+=ms;
                    times.Sort();
                    Debug.Log($"Graphics {name}: {full} px screen, {drawn} px drawn, {sum/times.Count:F2} ms average, {times[times.Count*95/100]:F2} ms p95, {times.Count} frames");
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
            finally{QualitySettings.vSyncCount=sync;trial.net.Shutdown();}
        }
    }
}
