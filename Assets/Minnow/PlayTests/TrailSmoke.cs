using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // A lure behind the boat in the real scene, hosted alone: cast, a bite, everything that can come in, and back on deck.
    public sealed class TrailSmoke
    {
        [UnityTest,Timeout(600000)]
        public IEnumerator HostCatchesEverything()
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
            Assert.That(trial.RoofDrill(),Is.True);                  // The flamingo, for the shark.
            trial.Use(1,ActionKey.Trail);
            Assert.That(watch.Crew[0].Mode,Is.EqualTo(Mode.Trail),"the host refused the line at towing speed");
            end=Time.realtimeSinceStartup+20;                        // The host has it at once. Latest shows it after the next game step, and a frame can come first.
            while(trial.Latest.A.Mode!=Mode.Trail && Time.realtimeSinceStartup<end){watch.Throttle=1;yield return null;}
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Trail),"the line never showed on screen");
            // Turning and lifting the view is the mouse's work. Here it follows the fish, and flicks up to cast and to yank.
            Transform root=null;                                     // What TrailView draws.
            foreach(Haul haul in System.Enum.GetValues(typeof(Haul)))// Everything that can come in, one after the other. An error in the log fails the test.
            {
                end=Time.realtimeSinceStartup+30;
                while(trial.Latest.A.MissingGrip!=Trail.Ready && Time.realtimeSinceStartup<end){watch.Throttle=1;yield return null;}
                s=watch.Crew[0];
                if(Trail.Pink(s)!=(haul==Haul.Shark)){trial.Use(1,ActionKey.Flamingo);s=watch.Crew[0];}
                while(Trail.Prize(s)!=haul)s.Recovery++;              // Which fish comes decides what it is.
                watch.Crew[0]=s;
                bool bit=false,hung=false;                           // A fish took the lure, and the catch was drawn.
                end=Time.realtimeSinceStartup+90;
                while(!hung && Time.realtimeSinceStartup<end)
                {
                    watch.Throttle=1;yield return null;
                    s=trial.Latest.A;Assert.That(s.Mode,Is.EqualTo(Mode.Trail));
                    root=trial.view.hull.Find("Trailed lures");
                    turn.SetValue(trial,Mathf.Atan2(Trail.Fish(s).X-s.Pos.X,Deck.Ladder.Z-Trail.Far-s.Pos.Z)*Mathf.Rad2Deg);
                    bool flick=s.MissingGrip==Trail.Ready && s.SignalTicks>35 || s.MissingGrip==Trail.Dip;
                    float now=(float)nod.GetValue(trial);
                    nod.SetValue(trial,Mathf.Clamp(now+(flick?-300:40)*Time.deltaTime,-60,12));
                    if(s.MissingGrip==Trail.Out && Trail.Prize(s)!=haul) // The fish got away and another one comes.
                    {
                        var crew=watch.Crew[0];while(Trail.Prize(crew)!=haul)crew.Recovery++;
                        watch.Crew[0]=crew;
                    }
                    bit|=s.MissingGrip==Trail.Dip;
                    hung=Trail.Holding(s) && Trail.Prize(s)==haul && root && root.Find("Lure 1/"+haul).gameObject.activeSelf;
                }
                Assert.That(bit,Is.True,"a bite for "+haul);
                Assert.That(hung,Is.True,haul+" came in");
                yield return new WaitForSecondsRealtime(.3f);         // Its sound and words have come by now.
            }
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
