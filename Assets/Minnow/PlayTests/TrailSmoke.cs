using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // A lure behind the boat in the real scene, hosted alone: cast, a bite, a catch and back on deck.
    public sealed class TrailSmoke
    {
        [UnityTest,Timeout(180000)]
        public IEnumerator HostCatchesSomething()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(2);
            const BindingFlags inside=BindingFlags.Instance|BindingFlags.NonPublic;
            var watch=(Watch)typeof(SeaTrial).GetField("sim",inside).GetValue(trial);
            var turn=typeof(SeaTrial).GetField("yaw",inside);        // Their view, degrees from the bow.
            var nod=typeof(SeaTrial).GetField("pitch",inside);       // And below level.
            float end=Time.realtimeSinceStartup+40;                  // When the wait below fails the test, seconds.
            while(!Ski.Ready(trial.Latest.Hull) && Time.realtimeSinceStartup<end){watch.Throttle=1;yield return null;}
            Assert.That(Ski.Ready(trial.Latest.Hull),Is.True,"the boat never reached towing speed");

            var s=watch.Crew[0];                                     // The host's own place.
            s.Board(System.Array.Find(Deck.Stations,x=>x.Kind==Fixture.Board).Point);watch.Crew[0]=s;
            trial.Use(1,ActionKey.Trail);
            // Turning and lifting the view is the mouse's work. Here it follows the fish, and flicks up to cast and to yank.
            bool bit=false,hung=false;                               // A fish took the lure, and the catch was drawn.
            end=Time.realtimeSinceStartup+90;
            Transform root=null;                                     // What TrailView draws.
            while(!hung && Time.realtimeSinceStartup<end)
            {
                watch.Throttle=1;yield return null;
                s=trial.Latest.A;Assert.That(s.Mode,Is.EqualTo(Mode.Trail));
                root=trial.view.hull.Find("Trailed lures");
                turn.SetValue(trial,Mathf.Atan2(Trail.Fish(s).X-s.Pos.X,Deck.Ladder.Z-Trail.Far-s.Pos.Z)*Mathf.Rad2Deg);
                bool flick=s.MissingGrip==Trail.Ready && s.SignalTicks>35 || s.MissingGrip==Trail.Dip;
                float now=(float)nod.GetValue(trial);
                nod.SetValue(trial,Mathf.Clamp(now+(flick?-300:40)*Time.deltaTime,-60,12));
                bit|=s.MissingGrip==Trail.Dip;
                hung=Trail.Holding(s) && root && root.Find("Lure 1/"+Trail.Prize(s)).gameObject.activeSelf;
            }
            Assert.That(bit,Is.True,"a bite");
            Assert.That(hung,Is.True,"something came in");
            Assert.That(root.GetComponentsInChildren<Collider>(true),Is.Empty,"drawn things must not push the crew");
            trial.Use(1,ActionKey.Use);
            yield return new WaitForSecondsRealtime(.3f);
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Deck),"back on deck");
            Assert.That(root.gameObject.activeSelf,Is.False,"all put away");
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
