#if UNITY_EDITOR
using System.Collections;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // Not for merging. Pictures of the same places with the sky's soft light at 1, 2 and 3 times, for Nate to pick from.
    // Run in the Editor with a visible Game view. The console names the folder, which also gets brightness.csv.
    public sealed class ShadeImages
    {
        const int W=1920,H=1080;                        // Size of a picture, pixels.
        static readonly float[] Lifts={1,2,3,6};        // Multipliers of the soft light. 1 is the game today. 6 is only there in case 3 is still too dark.
        IndirectLightingController shade;               // Holds the multiplier in use.
        GameObject holder;                              // Carries the volume that applies it.
        RenderTexture target;                           // What the test's camera draws into, so no screens or labels show.
        Texture2D image;                                // The same picture, readable.
        string folder;                                  // Where the pictures go.

        [SetUp]
        public void Open()
        {
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null || Application.isBatchMode)Assert.Ignore("Needs a visible Game view.");
            folder=Path.Combine(Application.temporaryCachePath,"Shade");
            Directory.CreateDirectory(folder);
            target=new RenderTexture(W,H,24,RenderTextureFormat.ARGB32);
            image=new Texture2D(W,H,TextureFormat.RGB24,false);
        }
        [UnityTearDown]
        public IEnumerator Close()
        {
            if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            if(holder)Object.Destroy(holder);
            if(target){target.Release();Object.Destroy(target);}
            if(image)Object.Destroy(image);
            yield return null;
            yield return null;
        }
        // Adds the multiplier above the sea's own volume, which has priority 100. Call it after loading a scene.
        void AddShade()
        {
            holder=new GameObject("Shade comparison");
            var volume=holder.AddComponent<Volume>();
            volume.isGlobal=true;volume.priority=300;
            volume.sharedProfile=ScriptableObject.CreateInstance<VolumeProfile>();
            shade=volume.sharedProfile.Add<IndirectLightingController>();
        }
        // Saves what the camera sees. name: file name without its ending. lift: multiplier in use.
        // The file gets the mean brightness, 0 to 255, of the whole picture and of its darkest tenth.
        void Save(string name,float lift)
        {
            var before=RenderTexture.active;
            RenderTexture.active=target;
            image.ReadPixels(new Rect(0,0,W,H),0,0);image.Apply(false);
            RenderTexture.active=before;
            File.WriteAllBytes(Path.Combine(folder,$"{name} x{lift:0}.png"),image.EncodeToPNG());
            var count=new int[256];long sum=0;          // Pixels of each brightness, and all brightness together.
            foreach(var p in image.GetPixels32()){int b=(p.r*54+p.g*183+p.b*19)>>8;count[b]++;sum+=b;}
            int left=W*H/10;long dark=0;                // Pixels of the darkest tenth still to add, and their sum.
            for(int b=0;b<256 && left>0;b++){int n=Mathf.Min(left,count[b]);dark+=(long)n*b;left-=n;}
            File.AppendAllText(Path.Combine(folder,"brightness.csv"),
                System.FormattableString.Invariant($"{name},{lift},{sum/(double)(W*H):0.0},{dark/(W*H/10.0):0.0}\n"));
        }

        [UnityTest,Explicit,Timeout(600000)]
        public IEnumerator CoastAndBoat()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            try
            {
                typeof(SeaTrial).GetField("slotName",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(trial,slot);
                trial.HostTestSession();                // Puts the main menu and its own light away.
                yield return new WaitForSecondsRealtime(3);
                AddShade();
                var eye=Object.Instantiate(trial.eyes); // The test's own camera, which the game cannot move.
                foreach(var ears in eye.GetComponents<AudioListener>())Object.Destroy(ears);
                foreach(Transform child in eye.transform)Object.Destroy(child.gameObject); // Hands and things held in view.
                eye.targetTexture=target;eye.fieldOfView=50;
                Vector3 C(float e,float n,float y)=>ChartedWater.P(e,n).U()+Vector3.up*y; // Chart metres east and north, and height.
                var hull=trial.view.hull;
                var quay=Harbor.Berth.U();
                var views=new (string Name,RegionId Place,Vector3 From,Vector3 At)[]
                {
                    ("Gull quay",RegionId.GullInlet,quay+new Vector3(9,4,26),quay+new Vector3(-8,2,-4)),
                    ("Gull quay from the sun",RegionId.GullInlet,quay+new Vector3(14,5,-20),quay+new Vector3(-8,2,2)),
                    ("Boat aft deck",RegionId.GullInlet,hull.TransformPoint(new Vector3(1.6f,3.2f,-7.5f)),hull.TransformPoint(new Vector3(0,1,0))),
                    ("Boat bow",RegionId.GullInlet,hull.TransformPoint(new Vector3(3,3.2f,9)),hull.TransformPoint(new Vector3(0,1.5f,0))),
                    ("Needle shaded cliffs",RegionId.NeedleSound,C(560,230,3),C(620,60,25)),
                    ("Needle sunny cliffs",RegionId.NeedleSound,C(420,840,3),C(375,960,28)),
                    ("Needle island",RegionId.NeedleSound,C(760,470,5),C(985,600,24)),
                };
                trial.inlet.scrub=true;                 // Lets the test set the time of day.
                foreach(var place in new[]{RegionId.GullInlet,RegionId.NeedleSound})
                {
                    Region.Use(place);
                    foreach(var (light,seconds,weather) in new[]{("day",420f,0),("dusk",1240f,0),("storm",420f,2)}) // Seconds of a 1260 s day.
                    {
                        trial.inlet.seconds=seconds;
                        trial.ocean.Set(0,1,weather);
                        yield return new WaitForSecondsRealtime(15); // The weather fades in, and the sky's light is measured again every 8 s.
                        foreach(var view in views)
                        {
                            if(view.Place!=place)continue;
                            eye.transform.position=view.From;eye.transform.LookAt(view.At);
                            foreach(float lift in Lifts)
                            {
                                shade.indirectDiffuseLightingMultiplier.Override(lift);
                                for(int i=0;i<40;i++)yield return null; // Smoothing over frames settles.
                                yield return new WaitForEndOfFrame();
                                Assert.That(Region.Now.Id,Is.EqualTo(place));
                                Assert.That(trial.ocean.Weather,Is.EqualTo(weather),"the game kept the test's weather");
                                Save(view.Name+" "+light,lift);
                            }
                        }
                    }
                }
                Assert.That(GameObject.Find("Needle Sound"),Is.Not.Null,"her coast was on show");
                Debug.Log("Shade pictures in "+folder+". Sky light follows the sky: "+VolumeManager.instance.stack.GetComponent<VisualEnvironment>().skyAmbientMode.value);
            }
            finally
            {
                Region.Use(RegionId.GullInlet);
                trial.inlet.scrub=false;
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }

        [UnityTest,Explicit,Timeout(180000)]
        public IEnumerator BellBankNight()
        {
            const string scene="Assets/MinnowGenerated/BellBank.unity";
            if(!File.Exists(scene))Assert.Ignore("Build Bell Bank first.");
            foreach(float lift in Lifts)
            {
                yield return EditorSceneManager.LoadSceneAsyncInPlayMode(scene,new LoadSceneParameters(LoadSceneMode.Single)); // Again each time, so the beam and the boat match.
                yield return null;
                AddShade();shade.indirectDiffuseLightingMultiplier.Override(lift);
                var bell=Object.FindFirstObjectByType<BellPractice>();
                bell.StartNightReturn();
                yield return null;
                typeof(BellPractice).GetField("external",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(bell,true); // The camera behind the boat.
                bell.eyes.targetTexture=target;
                yield return new WaitForSeconds(5);
                yield return new WaitForEndOfFrame();
                Assert.That(bell.NightReturn,Is.True);
                Save("Bell Bank night",lift);
                bell.eyes.targetTexture=null;
            }
            Debug.Log("Shade pictures in "+folder);
        }
    }
}
#endif
