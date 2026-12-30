using System.Collections;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The kraken in the real scene, hosted alone on the Blue Heron: it takes hold, one sucker comes off, and then it throws her.
    // Saves pictures when there is a screen. A person still has to judge how it looks and feels.
    public sealed class KrakenSmoke
    {
        const BindingFlags Private=BindingFlags.Instance|BindingFlags.NonPublic;
        static FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,Private); // Private field of the running game.

        [UnityTest,Timeout(120000)]
        public IEnumerator ThrowsTheBlueHeron()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string folder=Path.Combine(Application.temporaryCachePath,"Kraken"); // Where the pictures go.
            bool screen=SystemInfo.graphicsDeviceType!=GraphicsDeviceType.Null && !Application.isBatchMode;
            IEnumerator Picture(string name)
            {
                yield return new WaitForSecondsRealtime(.3f);
                if(!screen)yield break;
                Directory.CreateDirectory(folder);
                ScreenCapture.CaptureScreenshot(Path.Combine(folder,name+".png"));
                yield return new WaitForSecondsRealtime(.3f);
            }
            Assert.That(trial.KrakenDrill(),Is.False,"not before a trip");
            trial.HostHeronTrial();
            yield return new WaitForSecondsRealtime(4);
            var watch=(Watch)Field("sim").GetValue(trial);
            Assert.That(trial.KrakenDrill(),Is.True);
            Assert.That(trial.KrakenDrill(),Is.False,"no second one while it is here");

            var s=watch.Crew[0];s.Board(Kraken.Stand(2)+new V(0,0,1));s.Yaw=200;s.Pitch=-15;watch.Crew[0]=s; // Just forward of the arm, looking up at its suckers.
            Field("yaw").SetValue(trial,200f);Field("pitch").SetValue(trial,-15f);
            watch.Kraken.Left=25;                                 // Skip to the end of the warning.
            yield return new WaitForSecondsRealtime(4);           // The arm needs three seconds to come round her.
            Assert.That(watch.Kraken.Stage,Is.EqualTo(KrakenStage.Grip));
            Assert.That(watch.Blows.Hits.Count,Is.EqualTo(2),"a groove in each side");
            var arm=GameObject.Find("Kraken");
            Assert.That(arm,Is.Not.Null,"arm shown");
            Assert.That(arm.GetComponentsInChildren<Collider>(),Is.Empty);
            yield return Picture("Grip");
            // The button is a real mouse button, so take a sucker off directly.
            watch.Kraken.A=new KrakenPatch{Left=(byte)(watch.Kraken.A.Left-1)};
            yield return new WaitForSecondsRealtime(.5f);
            yield return Picture("OneOff");

            watch.Kraken.Left=5;                                  // Too slow.
            yield return new WaitForSecondsRealtime(3.4f);
            float before=trial.vessel.Pose.Origin.Y;
            Assert.That(before,Is.GreaterThan(Kraken.High),"lifted clear of the sea");
            yield return Picture("Lift");
            yield return new WaitForSecondsRealtime(5);
            Assert.That(watch.Kraken.Stage,Is.EqualTo(KrakenStage.Flight));
            Assert.That(trial.vessel.Pose.Origin.Y,Is.GreaterThan(60),"high in the air");
            Assert.That(trial.eyes.farClipPlane,Is.EqualTo(Kraken.Sight),"the sea reaches the horizon");
            yield return Picture("Flight");
            var from=watch.Kraken.From;float far=watch.Kraken.Far; // Where the lift began, and how far it throws her.
            for(float end=Time.realtimeSinceStartup+15;watch.Kraken.Carries && Time.realtimeSinceStartup<end;)yield return null;
            Assert.That(watch.Kraken.Stage,Is.EqualTo(KrakenStage.Over));
            yield return Picture("Landed");
            yield return new WaitForSecondsRealtime(4);
            var pose=trial.vessel.Pose;
            Assert.That(Inlet.Range(pose.Origin,from),Is.EqualTo(far).Within(60),"thrown as far as it said");
            Assert.That(V.Transform(V.UnitY,pose.Rotation).Y,Is.GreaterThan(.8f),"upright");
            Assert.That(pose.Origin.Y,Is.InRange(-1.5f,4),"afloat");
            Assert.That(trial.vessel.body.useGravity && trial.vessel.body.detectCollisions,Is.True,"weight and collisions are back");
            Assert.That(watch.Risk.Water.Holes,Is.EqualTo((byte)3),"both seams leak");
            Assert.That(trial.eyes.farClipPlane,Is.LessThan(Kraken.Sight),"sees as far as before");
            Assert.That(trial.view.bilgeLevel.GetComponent<Renderer>().sharedMaterial.name,Is.EqualTo("Hold water"),"see-through water in the hold");
            trial.net.Shutdown();
            yield return new WaitForSecondsRealtime(1);
        }
    }
}
