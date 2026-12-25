using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // The tuna practice in the real scene, hosted alone: gear, a bait, and a throw from the tub.
    public sealed class TunaSmoke
    {
        [UnityTest]
        public IEnumerator HostSetsABait()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTunaTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That((int)trial.net.NetworkConfig.ProtocolVersion,Is.EqualTo(SeaTrial.TunaPracticeProtocol));
            var watch=(Watch)Field("sim").GetValue(trial);
            Assert.That(watch.Fitted,Is.EqualTo(RailKit.Tuna));
            Assert.That(trial.LatestTuna.Near,Is.True,"starts over tuna");
            var root=trial.view.hull.Find("Tuna gear");
            Assert.That(root,Is.Not.Null);
            Assert.That(root.GetComponentsInChildren<Collider>(true),Is.Empty);
            Assert.That(trial.view.gear.Find("LooseTuna"),Is.Not.Null,"Generate Sea Trial again");
            Assert.That(trial.view.gear.Find("TunaRod"),Is.Not.Null,"Generate Sea Trial again");
            foreach(var rod in trial.view.fish.rods)Assert.That(rod.grip.gameObject.activeSelf,Is.False,"the ordinary rods are ashore");
            foreach(string name in new[]{"Gaff","TailRope","TunaHarpoon"})Assert.That(trial.view.gear.Find(name),Is.Not.Null,"Generate Sea Trial again");
            var bending=root.GetComponentsInChildren<SkinnedMeshRenderer>(); // The blanks of both tuna rods and the gaff. None when a model cannot be read.
            Assert.That(bending.Length,Is.EqualTo(3));
            foreach(var skin in bending)Assert.That(skin.sharedMesh.boneWeights.Length,Is.EqualTo(skin.sharedMesh.vertexCount));

            Put(watch,Deck.Casting(TunaRig.Second));
            trial.HandleTuna(1,TunaAct.Bait,TunaRig.Second,trial.Latest.Epoch);
            Put(watch,TunaRig.TubFeet);
            trial.HandleTuna(1,TunaAct.Chunk,-1,trial.Latest.Epoch);
            yield return new WaitForSecondsRealtime(.2f);
            Assert.That(trial.LatestTuna.Use[1],Is.EqualTo(RodUse.Soak));
            Assert.That(trial.LatestTuna.Slick,Is.GreaterThan(0));

            trial.net.Shutdown();
            yield return new WaitForSecondsRealtime(1);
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
