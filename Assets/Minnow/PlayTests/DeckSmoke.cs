using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    public sealed class DeckSmoke
    {
        [UnityTest]
        public IEnumerator AudioImportAndRecovery()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            var clips=Resources.LoadAll<AudioClip>("DeckAudio");
            Assert.That(clips.Length,Is.EqualTo(25));
            foreach(var c in clips)
            {
                Assert.That(c.channels,Is.EqualTo(1),c.name);
                Assert.That(c.frequency,Is.EqualTo(24000),c.name);
            }
            trial.HostTrial();
            yield return new WaitForSeconds(4);
            Assert.That(trial.Latest.Tick,Is.Positive);
            int listeners=0;
            foreach(var l in Object.FindObjectsByType<AudioListener>(FindObjectsSortMode.None))
                if(l.isActiveAndEnabled)listeners++;
            Assert.That(listeners,Is.EqualTo(1));
            var hull=trial.view.hull;
            AudioSource Loop(string name)
            {
                var child=hull.Find(name);
                Assert.That(child,Is.Not.Null,name);
                var a=child.GetComponent<AudioSource>();
                Assert.That(a.loop && a.clip && !a.playOnAwake,Is.True,name);
                Assert.That(a.clip.name,Is.EqualTo(name));
                Assert.That(a.dopplerLevel,Is.Zero);
                return a;
            }
            var diesel=Loop("Block");
            var pump=Loop("Bilge");
            Assert.That(pump.clip,Is.Not.SameAs(diesel.clip));
            Assert.That(pump.isPlaying,Is.False);
            var exhaust=Loop("Exhaust");
            Assert.That(exhaust.clip.samples,Is.EqualTo(diesel.clip.samples));
            Assert.That(exhaust.pitch,Is.EqualTo(diesel.pitch));
            var side=hull.Find("Plating wash").GetComponent<AudioSource>();
            Assert.That(side.loop,Is.False);
            Assert.That(side.GetComponent<AudioLowPassFilter>(),Is.Not.Null);
            var air=Loop("Air");
            var wind=Loop("Rigging");
            var roof=Loop("RoofRain");
            var pane=Loop("PaneRain");
            var blade=hull.Find("Wet sweep").GetComponent<AudioSource>();
            Assert.That(blade.loop || blade.playOnAwake,Is.False);
            int count=hull.GetComponentsInChildren<AudioSource>(true).Length;
            Assert.That(trial.ReturnDrill(ReturnKind.Sinking),Is.True);
            yield return new WaitForSeconds(.3f);
            Assert.That(diesel.isPlaying || pump.isPlaying || side.isPlaying || exhaust.isPlaying || air.isPlaying,Is.False);
            Assert.That(wind.isPlaying || roof.isPlaying || pane.isPlaying || blade.isPlaying,Is.False);
            trial.SkipRecovery();
            yield return new WaitForSeconds(.5f);
            Assert.That(trial.Latest.RecoveryClock.Active,Is.False);
            Assert.That(hull.GetComponentsInChildren<AudioSource>(true).Length,Is.EqualTo(count));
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
