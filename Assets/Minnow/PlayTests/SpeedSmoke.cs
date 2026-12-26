using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Reflection;
using System.Text;
using NUnit.Framework;
using Unity.Profiling;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using Debug=UnityEngine.Debug;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Checks that the quick search for the sea's height finds the same sea as HDRP's own, and measures what it saves.
    // WhatIsDrawn lists what fills the picture on each boat, so that the largest things can be made lighter first.
    public sealed class SpeedSmoke
    {
        const BindingFlags Hidden=BindingFlags.Instance|BindingFlags.NonPublic;

        // Starts a trip in the main game's scene.
        static IEnumerator Begin(Boat boat)
        {
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)Assert.Ignore("This test requires a graphics device and HDRP.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            yield return null;
            var trial=SeaTrial.Active;
            if(boat==Boat.Northbound)trial.HostNorthboundTrial();else if(boat==Boat.BlueHeron)trial.HostHeronTrial();else trial.HostTrial();
            yield return new WaitForSecondsRealtime(4);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That(Deck.Boat,Is.EqualTo(boat),"generate the scene with every boat's model");
        }

        [UnityTest,Timeout(120000)]
        public IEnumerator QuickSearchFindsTheSameSea()
        {
            yield return Begin(Boat.TinMinnow);
            var ocean=SeaTrial.Active.ocean;
            ocean.SlowSearch=false;
            ocean.DisplayHeight(new V(0,0,40));                  // In the Editor, Burst starts to compile at the first use.
            const int Points=1500;                               // Places looked at in each sea.
            var slow=new float[Points];                          // Heights by HDRP's own search, metres.
            for(int sea=0;sea<3;sea++)                           // Calm, swell and storm.
            {
                ocean.Set(sea,1,sea);
                yield return new WaitForSeconds(ocean.settings.blendSeconds+2);
                var origin=SeaTrial.Active.Latest.Hull.Origin;
                V At(int i)=>origin+new V(i%40*1.7f-33,0,i/40*1.7f-32); // A grid around the boat.
                double Run(System.Action<int,float> take)        // Milliseconds for one height.
                {
                    var watch=Stopwatch.StartNew();
                    for(int i=0;i<Points;i++)take(i,ocean.DisplayPlane(At(i),out _));
                    return watch.Elapsed.TotalMilliseconds/Points;
                }
                // Both in one frame, so that they see the same waves.
                ocean.SlowSearch=true;
                int lost=ocean.DisplayMisses;
                double before=Run((i,y)=>slow[i]=y);
                int slowLost=ocean.DisplayMisses-lost;           // Searches without an answer.
                ocean.SlowSearch=false;
                lost=ocean.DisplayMisses;
                int apart=0;float worst=0;                       // Places more than a centimetre different, and the largest difference, metres.
                double after=Run((i,y)=>{float d=Mathf.Abs(y-slow[i]);worst=Mathf.Max(worst,d);if(d>.01f)apart++;});
                int quickLost=ocean.DisplayMisses-lost;
                Debug.Log($"Water search, sea {sea}: {before*1000:F1} us before, {after*1000:F1} us now, {apart} of {Points} over 1 cm apart, worst {worst*100:F2} cm, no answer {slowLost} before, {quickLost} now");
                Assert.That(slow.Max()-slow.Min(),Is.GreaterThan(.005f),"the sea is flat, so nothing was compared");
                // On a folding crest the two may settle on different sides of the fold, as two neighbouring places also do.
                Assert.That(apart,Is.LessThanOrEqualTo(Points/100),"heights differ");
                Assert.That(quickLost,Is.LessThanOrEqualTo(slowLost+Points/200),"more searches fail");
            }
        }

        // Frame times of a boat under way with the old and the new search in turn. Only logs: a busy PC is no failure.
        [UnityTest,Timeout(180000)]
        public IEnumerator SpeedUnderWay()
        {
            yield return Begin(Boat.TinMinnow);
            var trial=SeaTrial.Active;
            var watch=(Watch)typeof(SeaTrial).GetField("sim",Hidden).GetValue(trial); // The host's rules, which hold the throttle.
            var counters=new[]{(ProfilerCategory.Internal,"CPU Main Thread Frame Time"),(ProfilerCategory.Internal,"GPU Frame Time"),(ProfilerCategory.Scripts,"LateBehaviourUpdate")};
            int sync=QualitySettings.vSyncCount;                 // Put back at the end.
            var timers=new ProfilerRecorder[counters.Length];
            try
            {
                QualitySettings.vSyncCount=0;                    // Waiting for the screen would hide the cost.
                watch.Throttle=1;
                yield return new WaitForSecondsRealtime(12);     // Speed and a full wake take a while.
                for(int i=0;i<timers.Length;i++)timers[i]=ProfilerRecorder.StartNew(counters[i].Item1,counters[i].Item2);
                const int Frames=250;
                for(int pass=0;pass<8;pass++)                    // Slow, quick, quick, slow, so that a drift of the PC evens out.
                {
                    bool slow=pass%4==0 || pass%4==3;
                    trial.ocean.SlowSearch=slow;watch.Throttle=1;
                    for(int i=0;i<30;i++)yield return null;
                    var sum=new double[timers.Length];           // Nanoseconds over all frames.
                    var frames=new List<float>();                // Every frame, milliseconds.
                    int heights=trial.ocean.Samples+trial.ocean.DisplaySamples; // Asked for so far.
                    for(int f=0;f<Frames;f++)
                    {
                        yield return null;
                        frames.Add(Time.unscaledDeltaTime*1000);
                        for(int i=0;i<sum.Length;i++)sum[i]+=timers[i].LastValue;
                    }
                    heights=trial.ocean.Samples+trial.ocean.DisplaySamples-heights;
                    float average=frames.Average();frames.Sort();
                    Debug.Log($"Under way, {(slow?"old":"new")} search: {average:F2} ms a frame, {frames[Frames*95/100]:F2} ms p95, {heights/(float)Frames:F0} heights a frame, "+
                        string.Join(", ",counters.Select((c,i)=>$"{c.Item2} {(timers[i].Valid?sum[i]/Frames/1e6:-1):F2} ms")));
                }
            }
            finally
            {
                foreach(var timer in timers)timer.Dispose();
                trial.ocean.SlowSearch=false;QualitySettings.vSyncCount=sync;
            }
        }

        // The shapes that cost most in what the player sees, by triangles and by how often they are drawn. A shape that only casts a shadow counts too.
        [UnityTest,Explicit,Timeout(300000)]
        public IEnumerator WhatIsDrawn()
        {
            foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
            {
                yield return Begin(boat);
                yield return new WaitForSecondsRealtime(2);
                var found=new Dictionary<string,(int Copies,int Parts,long Triangles,int Casting)>(); // By mesh. Parts: material slots, each drawn alone.
                foreach(var r in Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None))
                {
                    if(!r.isVisible || r.forceRenderingOff)continue; // Unity's own answer, which counts being seen by the sun's shadow.
                    var mesh=r is SkinnedMeshRenderer skin?skin.sharedMesh:r.TryGetComponent(out MeshFilter filter)?filter.sharedMesh:null;
                    if(!mesh)continue;
                    long corners=0;for(int i=0;i<mesh.subMeshCount;i++)corners+=mesh.GetIndexCount(i);
                    found.TryGetValue(mesh.name,out var sum);
                    found[mesh.name]=(sum.Copies+1,sum.Parts+mesh.subMeshCount,sum.Triangles+corners/3,sum.Casting+(r.shadowCastingMode==ShadowCastingMode.Off?0:1));
                }
                var text=new StringBuilder($"Drawn on {boat}: {found.Values.Sum(v=>v.Copies)} shapes, {found.Values.Sum(v=>v.Parts)} parts, {found.Values.Sum(v=>v.Triangles)} triangles, "+
                    $"{found.Values.Sum(v=>v.Casting)} cast shadows. Pictures in memory: {Texture.currentTextureMemory/1048576} MB\n");
                void List(string title,IEnumerable<KeyValuePair<string,(int Copies,int Parts,long Triangles,int Casting)>> rows)
                {
                    text.AppendLine(title);
                    foreach(var row in rows.Take(30))text.AppendLine($"{row.Value.Triangles,9} triangles, {row.Value.Copies,4} copies, {row.Value.Parts,4} parts, {row.Value.Casting,4} cast  {row.Key}");
                }
                List("Most triangles",found.OrderByDescending(v=>v.Value.Triangles));
                List("Most parts",found.OrderByDescending(v=>v.Value.Parts));
                Debug.Log(text);
                SeaTrial.Active.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);
            }
        }

        // The Blue Heron is read while the menu is up and her picture comes with the scene, so building her for a company takes little time. Logs how long. The freeze was about 700 ms.
        [UnityTest]
        public IEnumerator BlueHeronIsReadyForACompany()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var view=SeaTrial.Active.view;
            Assert.That(view.heronSkin,Is.Not.Null,"generate Sea Trial again");
            Assert.That(view.heronSkin.width,Is.EqualTo(4096),"her picture has its full size");
            yield return new WaitForSecondsRealtime(3);          // As long as a quick player needs to host.
            var clock=Stopwatch.StartNew();
            typeof(ShipView).GetMethod("BuildHeron",Hidden).Invoke(view,new object[]{SeaTrial.Active.ocean});
            Debug.Log($"Blue Heron built in {clock.Elapsed.TotalMilliseconds:F0} ms");
            var heron=typeof(ShipView).GetField("heron",Hidden).GetValue(view); // Her model.
            var deck=(Transform)heron.GetType().GetProperty("Deck").GetValue(heron); // Parent of all her parts.
            foreach(string lit in new[]{"05_Helm","Navigation"})
                Assert.That(deck.Find(lit).GetComponent<MeshRenderer>().sharedMaterials,Has.Length.EqualTo(2),lit+" has parts that glow");
        }

        // What a company needs at first is loaded and compiled while the menu is up. Logs how long that took, and the longest frame meanwhile.
        [UnityTest,Timeout(120000)]
        public IEnumerator MenuGetsTheGameReady()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var done=typeof(SeaTrial).GetField("compiled",BindingFlags.Static|BindingFlags.NonPublic); // True once the code is compiled.
            var kept=(List<Object>)typeof(SeaTrial).GetField("deskKept",BindingFlags.Static|BindingFlags.NonPublic).GetValue(null); // What is loaded and stays so.
            var wanted=new[]{"MenuTable","MenuStamp","MenuCard-GullInlet","MenuFish-Mackerel","AlfaSlabOne"}; // Some of it.
            bool Loaded()=>wanted.All(name=>kept.Any(o=>o && o.name==name));
            float from=Time.realtimeSinceStartup,longest=0;      // Start of the wait, and the longest frame of it, seconds.
            yield return null;                                   // The first frame still has the scene's loading in it.
            while(!(bool)done.GetValue(null) || !Loaded())
            {
                yield return null;longest=Mathf.Max(longest,Time.unscaledDeltaTime);
                Assert.That(Time.realtimeSinceStartup-from,Is.LessThan(90),"still not ready");
            }
            Debug.Log($"Ready for a company after {Time.realtimeSinceStartup-from:F1} s in the menu, longest frame {longest*1000:F0} ms");
            Assert.That(typeof(SeaTrial).GetField("failed",BindingFlags.Static|BindingFlags.NonPublic).GetValue(null),Is.EqualTo(0),"methods that could not be compiled. The log names them after [AHEAD]");
            yield return Resources.UnloadUnusedAssets();
            Assert.That(Loaded(),"a clean-up of unused pictures leaves the desk's alone");
        }

        [UnityTearDown]
        public IEnumerator Stop()
        {
            if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            yield return null;yield return null;
        }
    }
}
