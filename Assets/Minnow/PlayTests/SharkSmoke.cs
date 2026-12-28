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
    // Sharks at Tin Minnow's net in the real scene, hosted alone. Also saves three pictures when there is a screen.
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
            // Far from the world's origin, where the fins must still start round the net.
            trial.vessel.body.linearVelocity=trial.vessel.body.angularVelocity=Vector3.zero;
            trial.vessel.body.position=new Vector3(150,trial.vessel.FloatHeight,-20);
            Physics.SyncTransforms();Field("previous").SetValue(trial,trial.vessel.Pose);
            yield return new WaitForSecondsRealtime(4);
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
            Assert.That(trial.SharkDrill(),Is.False,"no second pack while one is here");
            var pack=trial.view.hull.Find("Sharks");
            Assert.That(pack && pack.gameObject.activeSelf,Is.True,"fins shown");
            for(int i=1;i<=3;i++)
            {
                Assert.That(pack.Find("Shark "+i+"/Porbeagle/Tail"),Is.Not.Null,"the detailed model and its tail");
                var parts=pack.Find("Shark "+i).GetComponentsInChildren<Renderer>(true); // Body and tail.
                Assert.That(parts.Length>=2 && System.Array.TrueForAll(parts,r=>r.gameObject.activeInHierarchy && r.enabled && !r.forceRenderingOff),
                    Is.True,"every part of shark "+i+" is drawn");
            }
            Vector3 Tip(Transform shark)=>shark.TransformPoint(new Vector3(0,.62f,.26f)); // Top of its fin, world metres.
            Assert.That(pack.GetComponentsInChildren<Collider>(true),Is.Empty);
            var view=Field("sharks").GetValue(trial);
            var middle=(Vector3)view.GetType().GetField("centre",Private).GetValue(view); // Middle of their circle.
            var netAt=(V)typeof(SeaTrial).GetMethod("NetMiddle",Private).Invoke(trial,null);
            Assert.That(netAt.Length(),Is.GreaterThan(100),"a net far from the origin");
            Assert.That(Vector3.Distance(middle,new Vector3(netAt.X,netAt.Y,netAt.Z)),Is.LessThan(5),"circling the net from the start");

            // A fin stands out of the water in view, clear of the edges and the notice.
            bool InView()
            {
                for(int i=1;i<=3;i++)
                {
                    var tip=Tip(pack.Find("Shark "+i));
                    var at=trial.eyes.WorldToViewportPoint(tip);
                    bool above=tip.y>trial.ocean.DisplayHeight(tip.N())+.1f;
                    if(above && at.z>0 && at.x>.1f && at.x<.9f && at.y>.1f && at.y<.8f)return true;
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
            // The same shark from 4 m away, because the boat's gear hides part of the player's view.
            var close=Object.Instantiate(trial.eyes);
            Object.Destroy(close.GetComponent<AudioListener>());
            foreach(Transform child in close.transform)Object.Destroy(child.gameObject); // Hands and other things held in view.
            close.depth=trial.eyes.depth+1;
            Transform nearest=null; // Shark whose fin stands highest over the water.
            float best=0;           // How high that is, metres.
            for(int i=1;i<=3;i++)
            {
                var shark=pack.Find("Shark "+i);
                var tip=Tip(shark);
                float over=tip.y-trial.ocean.DisplayHeight(tip.N());
                if(over>best){best=over;nearest=shark;}
            }
            for(int i=0;i<20;i++) // Let the picture settle, keeping beside it.
            {
                var from=nearest.position+nearest.right*3.6f-nearest.forward*1.5f+Vector3.up*2; // Outside the circle, behind it.
                close.transform.SetPositionAndRotation(from,Quaternion.LookRotation(nearest.position+Vector3.up*.4f-from));
                yield return null;
            }
            yield return Picture("Close");
            Object.Destroy(close.gameObject);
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
        // Takes the harpoon from its rack, drives all three off and hangs it up again.
        [UnityTest]
        public IEnumerator HarpoonDrivesTheSharksOff()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostNetFishing();
            yield return new WaitForSecondsRealtime(4);
            var watch=(Watch)Field("sim").GetValue(trial);
            void Stand(V feet,float yaw,float pitch) // Puts the player there, looking that way.
            {
                var s=watch.Crew[0];s.Board(feet);s.Yaw=yaw;s.Pitch=pitch;watch.Crew[0]=s;
                Field("yaw").SetValue(trial,yaw);Field("pitch").SetValue(trial,pitch);
            }
            void Order(NetOrder order)=>trial.HandleNet(1,order,watch.NetRig.Revision,trial.Latest.Epoch);
            void Ask(HarpoonAct act,int shark=-1)=>trial.HandleHarpoon(1,act,shark,trial.Latest.Epoch);
            Assert.That(trial.SharkDrill(),Is.True);
            Stand(new V(-.78f,0,-4.12f),239,41);
            yield return new WaitForSecondsRealtime(.3f);
            Order(NetOrder.Claim);typeof(NetGear).GetProperty("Length").SetValue(watch.NetRig,12f);
            yield return new WaitForSecondsRealtime(.7f);
            Order(NetOrder.Release);
            Assert.That(watch.Threat.Stage,Is.EqualTo(ThreatStage.Warning));
            Stand(SharkHarpoon.RackFeet,320,5);
            yield return new WaitForSecondsRealtime(.5f);
            var harpoon=trial.view.hull.Find("Shark harpoon/Harpoon");
            Assert.That(harpoon,Is.Not.Null,"on its rack");
            yield return Picture("HarpoonRack");
            Ask(HarpoonAct.Take);
            Assert.That(watch.Threat.Harpooner,Is.EqualTo(1));
            watch.Threat.Left=50; // Skip to the end of the warning.
            Stand(new V(-1.2f,0,-2),262,8);
            yield return new WaitForSecondsRealtime(8);
            yield return Picture("HarpoonHeld");
            var hung=trial.view.hull.TransformPoint(SharkHarpoon.Rack.U()); // Its rack, world metres.
            Assert.That(Vector3.Distance(harpoon.position,hung),Is.GreaterThan(1),"in the hands");
            for(int i=0;i<3;i++)
            {
                Ask(HarpoonAct.Throw,i);
                Assert.That(watch.Threat.Sharks,Is.EqualTo(2-i),"one fewer");
                yield return new WaitForSecondsRealtime(.35f);
                if(i==0)yield return Picture("HarpoonThrown");
                yield return new WaitForSecondsRealtime(2);
                if(i==0)yield return Picture("HarpoonLine");
                yield return new WaitForSecondsRealtime(2.5f);
            }
            Assert.That(watch.Threat.Stage,Is.EqualTo(ThreatStage.Over));
            Assert.That(watch.Threat.Harpooner,Is.EqualTo(0),"back on its rack");
            yield return new WaitForSecondsRealtime(6);
            Assert.That(trial.view.hull.Find("Sharks").gameObject.activeSelf,Is.False,"fins gone");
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
