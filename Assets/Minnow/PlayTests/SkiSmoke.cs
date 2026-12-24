using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // One ride behind the boat in the real scene, hosted alone: start, board and rope, and home on the rope.
    public sealed class SkiSmoke
    {
        [UnityTest]
        public IEnumerator HostRidesAndIsReeledIn()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(2);
            var watch=(Watch)typeof(SeaTrial).GetField("sim",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(trial);
            float end=Time.realtimeSinceStartup+40;                  // When a boat that never gets going fails the test, seconds.
            while(!Ski.Ready(trial.Latest.Hull) && Time.realtimeSinceStartup<end){watch.Throttle=1;yield return null;}
            Assert.That(Ski.Ready(trial.Latest.Hull),Is.True,"the boat never reached towing speed");

            var s=watch.Crew[0];                                     // The host's own place.
            s.Board(System.Array.Find(Deck.Stations,x=>x.Kind==Fixture.Board).Point);watch.Crew[0]=s;
            trial.Use(1,ActionKey.Use);
            for(float t=0;t<8;t+=Time.deltaTime){watch.Throttle=1;yield return null;}
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Ski));
            Assert.That(Ski.Down(trial.Latest.A),Is.False,"rides upright behind a boat at speed");
            var root=trial.view.hull.Find("Water skiing");
            Assert.That(root,Is.Not.Null);
            Assert.That(root.GetComponentsInChildren<Collider>(true),Is.Empty,"drawn things must not push the crew");
            var board=root.Find("Skier 1/Hatch cover").position;     // Where this screen draws the cover.
            Assert.That(Mathf.Abs(board.y-trial.ocean.DisplayHeight(trial.Latest.A.World(trial.Latest.Hull))),Is.LessThan(3),"the board is on the water");

            trial.Use(1,ActionKey.Use);                              // Reel in.
            end=Time.realtimeSinceStartup+15;
            while(trial.Latest.A.Mode!=Mode.Deck && Time.realtimeSinceStartup<end)yield return null;
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Deck),"back aboard");
            yield return null;
            Assert.That(root.gameObject.activeSelf,Is.False,"board and rope are put away");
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
