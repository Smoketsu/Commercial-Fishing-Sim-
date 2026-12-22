using System.Collections;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Sharks at Tin Minnow's net in the real scene, hosted alone. Also saves two pictures when there is a screen.
    public sealed class SharkSmoke
    {
        const BindingFlags Private=BindingFlags.Instance|BindingFlags.NonPublic;
        static FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,Private); // Private field of the running game.

        [UnityTest]
        public IEnumerator SharksTrailTheNetUntilItIsCut()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            Assert.That(trial.SharkDrill(),Is.False,"not before a trip");
            trial.HostNetFishing();
            yield return new WaitForSecondsRealtime(2);
            var watch=(Watch)Field("sim").GetValue(trial);
            Threat Seen()=>((ThreatImage)Field("threatSeen").GetValue(trial)).State; // What the screen was told.
            Assert.That(watch.Threat.Kind,Is.EqualTo(ThreatKind.None),"no sharks unless asked for");
            Assert.That(trial.SharkDrill(),Is.True);
            yield return new WaitForSecondsRealtime(1.5f);
            Assert.That(watch.Threat.Stage,Is.EqualTo(ThreatStage.Quiet),"no net in the water yet");

            // Take the lever, put some net out and look at it.
            void Look(float yaw,float pitch){Field("yaw").SetValue(trial,yaw);Field("pitch").SetValue(trial,pitch);}
            var s=watch.Crew[0];s.Board(new V(-.78f,0,-4.12f));s.Yaw=239;s.Pitch=41;watch.Crew[0]=s;Look(239,41);
            yield return new WaitForSecondsRealtime(.3f);
            void Order(NetOrder order)=>trial.HandleNet(1,order,watch.NetRig.Revision,trial.Latest.Epoch);
            Order(NetOrder.Claim);
            // The drum only turns while a real button is held, so put 12 m of net out directly.
            typeof(NetGear).GetProperty("Length").SetValue(watch.NetRig,12f);
            yield return new WaitForSecondsRealtime(.2f);
            Assert.That(watch.NetRig.Count,Is.GreaterThan(0),"net in the water");
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(Seen().Stage,Is.EqualTo(ThreatStage.Warning));
            var pack=trial.view.hull.Find("Sharks");
            Assert.That(pack && pack.gameObject.activeSelf,Is.True,"fins shown");
            Assert.That(pack.GetComponentsInChildren<Collider>(true),Is.Empty);

            // A fin stands out of the water in view, clear of the edges and the notice.
            bool InView()
            {
                for(int i=1;i<=3;i++)
                {
                    var foam=pack.Find("Foam "+i); // Lies on the water where the fin comes through.
                    var at=trial.eyes.WorldToViewportPoint(foam.position);
                    bool above=pack.Find("Shark "+i).position.y+.9f>foam.position.y+.3f; // .9: fin tip over the body.
                    if(foam.gameObject.activeInHierarchy && above && at.z>0 && at.x>.1f && at.x<.9f && at.y>.1f && at.y<.8f)return true;
                }
                return false;
            }
            IEnumerator Await() // One lap takes about 12 seconds.
            {
                for(float end=Time.realtimeSinceStartup+13;!InView() && Time.realtimeSinceStartup<end;)yield return null;
                Assert.That(InView(),Is.True,"a fin in view");
            }

            watch.Threat.Left=50; // Skip to the end of the warning.
            Look(262,8);
            yield return new WaitForSecondsRealtime(8);
            Assert.That(Seen().Stage,Is.EqualTo(ThreatStage.Warning),"an empty net is only followed");
            yield return Await();
            yield return Picture("Trailing");
            watch.Threat.Stage=ThreatStage.Attack;watch.Threat.Left=Threat.Longest;watch.Threat.Next=Threat.SharkBite;
            yield return new WaitForSecondsRealtime(3);
            Assert.That(Seen().Stage,Is.EqualTo(ThreatStage.Attack));
            yield return Await();
            yield return Picture("Attack");

            Look(239,41);
            yield return new WaitForSecondsRealtime(.3f);
            Order(NetOrder.Stop);Order(NetOrder.Cut);
            yield return new WaitForSecondsRealtime(.3f);
            Assert.That(Seen().Stage,Is.EqualTo(ThreatStage.Over),"cutting the net ends it");
            yield return new WaitForSecondsRealtime(9);
            Assert.That(pack.gameObject.activeSelf,Is.False,"fins gone");
        }
        // Saves what the player sees. name: file name without its ending.
        static IEnumerator Picture(string name)
        {
            if(SystemInfo.graphicsDeviceType==UnityEngine.Rendering.GraphicsDeviceType.Null || Application.isBatchMode)yield break;
            string folder=Path.Combine(Application.temporaryCachePath,"Sharks");
            Directory.CreateDirectory(folder);
            yield return new WaitForEndOfFrame();
            var shot=ScreenCapture.CaptureScreenshotAsTexture();
            File.WriteAllBytes(Path.Combine(folder,name+".png"),shot.EncodeToPNG());
            Object.Destroy(shot);
            Debug.Log("Shark picture in "+folder);
        }
        [UnityTearDown]
        public IEnumerator Stop()
        {
            if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            yield return null;
            yield return null;
        }
    }
}
