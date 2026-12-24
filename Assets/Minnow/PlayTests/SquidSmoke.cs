using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // The squid practice in the real scene, hosted alone: night, gear, lamps and a line.
    public sealed class SquidSmoke
    {
        [UnityTest]
        public IEnumerator HostLightsLampsAndTakesALine()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            float day=trial.ocean.sun.intensity;                     // Light before the trip, lux.
            trial.HostSquidTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That((int)trial.net.NetworkConfig.ProtocolVersion,Is.EqualTo(SeaTrial.SquidPracticeProtocol));
            var watch=(Watch)Field("sim").GetValue(trial);
            Assert.That(watch.Fitted,Is.EqualTo(RailKit.Squid));
            Assert.That(trial.ocean.Night,Is.True);
            Assert.That(trial.ocean.sun.intensity,Is.LessThan(1000).And.LessThan(day),"moonlight");
            var root=trial.view.hull.Find("Squid gear");
            Assert.That(root,Is.Not.Null);
            Assert.That(root.GetComponentsInChildren<Collider>(true),Is.Empty);
            foreach(string name in new[]{"SquidLamp","SquidBasket","SquidJig","JigReel","Drum"}) // Models put aboard when the gear is fitted.
                Assert.That(System.Array.Exists(root.GetComponentsInChildren<Transform>(true),t=>t.name==name),Is.True,name);
            foreach(var rod in trial.view.fish.rods)Assert.That(rod.grip.gameObject.activeSelf,Is.False,"rods ashore");
            Assert.That(trial.LatestSquid.Near,Is.True,"starts over squid");
            Assert.That(trial.view.workLight.enabled,Is.True,"deck light on");
            var floods=trial.view.hull.Find("Deck floods");
            Assert.That(floods && floods.gameObject.activeSelf,Is.True,"floods burn low");
            foreach(var school in trial.view.fish.schools)Assert.That(school.gameObject.activeSelf,Is.False,"no daytime fish");

            Put(watch,SquidRig.BoxFeet);
            trial.HandleSquid(1,SquidAct.Lamps,-1,trial.Latest.Epoch);
            trial.HandleSquid(1,SquidAct.LampUp,-1,trial.Latest.Epoch);
            yield return new WaitForSecondsRealtime(.3f);
            Assert.That(trial.LatestSquid.Shining,Is.EqualTo(1));
            Assert.That(root.GetComponentsInChildren<Light>().Length,Is.EqualTo(2),"one lamp shines, and the one over the box");

            trial.HandleSquid(1,SquidAct.Lamps,-1,trial.Latest.Epoch);
            Put(watch,Deck.Casting(3));
            trial.HandleSquid(1,SquidAct.Line,3,trial.Latest.Epoch);
            yield return new WaitForSecondsRealtime(.2f);
            Assert.That(trial.LatestSquid.LineOf(0),Is.EqualTo(3));

            trial.net.Shutdown();
            yield return new WaitForSecondsRealtime(1);
            Assert.That(trial.ocean.Night,Is.False,"day again at the menu");
            foreach(var rod in trial.view.fish.rods)Assert.That(rod.grip.gameObject.activeSelf,Is.True,"rods back");
        }
        // Stands the host at a place on deck. at: deck metres.
        static void Put(Watch watch,System.Numerics.Vector3 at){var s=watch.Crew[0];s.Board(at);watch.Crew[0]=s;}
        static FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,BindingFlags.Instance|BindingFlags.NonPublic);
        [UnityTearDown]
        public IEnumerator Stop()
        {
            if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            yield return null;
            yield return null;
        }
    }
}
