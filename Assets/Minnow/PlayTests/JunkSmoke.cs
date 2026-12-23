using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // One piece of sea junk in the real scene, hosted alone: it floats by, comes aboard on the rope and is opened.
    public sealed class JunkSmoke
    {
        [UnityTest]
        public IEnumerator HostHaulsAndOpensJunk()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(2);
            var watch=(Watch)typeof(SeaTrial).GetField("sim",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(trial);
            Assert.That(trial.JunkDrill(),Is.True);
            float end=Time.realtimeSinceStartup+40;                  // When a wait below fails the test, seconds.
            while(watch.Junk.Phase!=JunkPhase.Adrift && Time.realtimeSinceStartup<end){watch.Throttle=1;yield return null;}
            Assert.That(watch.Junk.Phase,Is.EqualTo(JunkPhase.Adrift),"nothing came by");
            yield return new WaitForSecondsRealtime(.3f);
            var root=trial.view.hull.Find("Sea junk");
            Assert.That(root,Is.Not.Null);
            Assert.That(root.GetComponentsInChildren<Collider>(true),Is.Empty,"drawn things must not push the crew");

            // The throw itself is checked without Unity. Start here with the piece on the rope beside the rail.
            watch.Throttle=0;
            var j=watch.Junk;
            j.Phase=JunkPhase.Hooked;j.Rail=new V(2.2f,0,-1);j.Point=new V(6,-.8f,-1);j.Rope=4;j.Left=1000;j.Diving=0;
            watch.Junk=j;
            var s=watch.Crew[0];s.Board(new V(1.6f,0,-1));watch.Crew[0]=s; // The host's own place, at the rail.
            end=Time.realtimeSinceStartup+15;
            while(watch.Junk.Phase==JunkPhase.Hooked && Time.realtimeSinceStartup<end)
            {
                trial.HandleJunk(1,JunkAct.Tug,j.Number,trial.Latest.Epoch);
                yield return null;
            }
            Assert.That(watch.Junk.Phase,Is.EqualTo(JunkPhase.Aboard),"pulled aboard");
            s=watch.Crew[0];s.Board(watch.Junk.Point);watch.Crew[0]=s;
            end=Time.realtimeSinceStartup+15;
            while(watch.Junk.Phase==JunkPhase.Aboard && Time.realtimeSinceStartup<end)
            {
                trial.HandleJunk(1,JunkAct.Pry,j.Number,trial.Latest.Epoch);
                yield return null;
            }
            Assert.That(watch.Junk.Phase,Is.EqualTo(JunkPhase.Opened),"opened");
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(root.Find("Contents/"+watch.Junk.Prize).gameObject.activeSelf,Is.True,"the find shows");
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
