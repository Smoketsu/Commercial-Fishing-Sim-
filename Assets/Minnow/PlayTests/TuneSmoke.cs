using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // Tuning in the real scene, hosted alone: a tuned engine drives the boat faster, and a backfire makes smoke.
    public sealed class TuneSmoke
    {
        [UnityTest]
        public IEnumerator TunedEngineRunsFaster()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(2);
            var secret=BindingFlags.Instance|BindingFlags.NonPublic;
            var watch=(Watch)typeof(SeaTrial).GetField("sim",secret).GetValue(trial);
            float end=Time.realtimeSinceStartup+20;                  // When the wait below ends, seconds.
            while(Time.realtimeSinceStartup<end){watch.Throttle=.8f;yield return null;}
            float before=Harbor.Speed(trial.Latest.Hull);            // Knots.
            end=Time.realtimeSinceStartup+15;
            var tune=typeof(Watch).GetField("tune",secret);          // Held at a perfect tune. How to get there is checked without Unity.
            while(Time.realtimeSinceStartup<end){watch.Throttle=.8f;tune.SetValue(watch,1f);yield return null;}
            Assert.That(trial.Latest.Tick,Is.GreaterThan(0));
            Assert.That(Harbor.Speed(trial.Latest.Hull),Is.GreaterThan(before*1.02f),"faster than "+before);

            var state=watch.Valves;state.Bangs++;watch.Valves=state;
            yield return new WaitForSecondsRealtime(.4f);
            var smoke=trial.view.hull.Find("Backfire");
            Assert.That(smoke && smoke.gameObject.activeSelf,Is.True,"smoke");
            Assert.That(smoke.GetComponentsInChildren<Collider>(true),Is.Empty,"drawn things must not push the crew");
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
