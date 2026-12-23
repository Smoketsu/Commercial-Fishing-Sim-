using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // The bird lookout in the real scene, hosted alone: up on the roof, a flock found, and down again.
    public sealed class LookoutSmoke
    {
        [UnityTest]
        public IEnumerator HostSpotsBirdsFromTheRoof()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(2);
            var watch=(Watch)typeof(SeaTrial).GetField("sim",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(trial);
            var s=watch.Crew[0];s.Board(Lookout.Foot);watch.Crew[0]=s; // The host's own place.
            watch.Act(0,ActionKey.Use,trial.Latest.Hull);
            yield return new WaitForSecondsRealtime(2);
            Assert.That(Lookout.Up(trial.Latest.A),Is.True,"on the roof");
            Assert.That(trial.eyes.transform.position.y-trial.view.hull.position.y,Is.GreaterThan(Lookout.Top+1),"the view is up there too");
            var root=trial.view.hull.Find("Lookout");
            Assert.That(root,Is.Not.Null);
            Assert.That(root.GetComponentsInChildren<Collider>(true),Is.Empty,"drawn things must not push the crew");

            // Turning the head is the mouse's work. Here the view is put on the first flock.
            Assert.That(trial.Latest.Fishing.SchoolCount,Is.GreaterThan(0),"birds about");
            float end=Time.realtimeSinceStartup+10;                  // When the wait below fails the test, seconds.
            var turn=typeof(SeaTrial).GetField("yaw",BindingFlags.Instance|BindingFlags.NonPublic); // Their view, degrees from the bow.
            while(watch.Birds.A.Tick==0 && Time.realtimeSinceStartup<end)
            {
                var now=trial.Latest;
                var to=Fishery.Flat(now.Fishing.Centre(0)-now.Hull.World(now.A.Pos));
                turn.SetValue(trial,Danger.Delta(Soundings.Bearing(to),now.Hull.Heading));
                trial.HandleSpot(1,0,now.Epoch);
                yield return null;
            }
            Assert.That(watch.Birds.A.Found,Is.EqualTo(1),"on the chart");
            watch.Act(0,ActionKey.Use,trial.Latest.Hull);
            yield return new WaitForSecondsRealtime(.3f);
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Deck),"down again");
        }
        // The bigger boats have no rods, but their lookouts need the birds too.
        [UnityTest]
        public IEnumerator HeronDrawsTheBirds()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostHeronTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.Latest.Fishing.SchoolCount,Is.GreaterThan(0),"birds about");
            Assert.That(trial.view.fish.groups[0].leaders[0].gull.gameObject.activeInHierarchy,Is.True,"gulls drawn");
            foreach(var rod in trial.view.fish.rods)Assert.That(rod.grip.gameObject.activeInHierarchy,Is.False,"no rods");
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
