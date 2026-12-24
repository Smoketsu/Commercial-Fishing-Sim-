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
            // Always the seal. A find of the roof cannot be used there while it still lies opened, and the glove knocks them down.
            typeof(Watch).GetField("inside",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(watch,JunkPrize.Seal);
            end=Time.realtimeSinceStartup+15;
            while(watch.Junk.Phase==JunkPhase.Aboard && Time.realtimeSinceStartup<end)
            {
                trial.HandleJunk(1,JunkAct.Pry,j.Number,trial.Latest.Epoch);
                yield return null;
            }
            Assert.That(watch.Junk.Phase,Is.EqualTo(JunkPhase.Opened),"opened");
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(root.Find("Contents/"+watch.Junk.Prize).gameObject.activeSelf,Is.True,"the find shows");

            // The toys on the roof, in front of the real camera and lights: the party, a dance move, and the gnome.
            Assert.That(trial.RoofDrill(),Is.True);
            void LookAt(int prize)                                   // Stands on open deck and looks up at that find.
            {
                V top=SeaJunk.Shelf(prize)+V.UnitY*.45f,feet=new V(top.X,0,top.Z-2.5f),d=top-feet;
                var me=watch.Crew[0];me.Board(feet);
                me.Yaw=Mathf.Atan2(d.X,d.Z)*Mathf.Rad2Deg;me.Pitch=-Mathf.Atan2(d.Y-1.6f,new Vector2(d.X,d.Z).magnitude)*Mathf.Rad2Deg;
                watch.Crew[0]=me;
            }
            ulong id=watch.Crew[0].Id;
            LookAt(Disco.Roof);
            trial.HandleJunk(id,JunkAct.Party,0,trial.Latest.Epoch);Assert.That(watch.Party.On,Is.EqualTo(1),"the party starts");
            Assert.That(watch.Dance(id,(int)DanceMove.Flip),Is.True,"a flip");
            yield return new WaitForSecondsRealtime(1);
            var lamp=trial.view.hull.Find("Disco lights");
            Assert.That(lamp && lamp.gameObject.activeSelf,Is.True,"the lights are on");
            Assert.That(trial.view.hull.Find("Disco").GetComponent<AudioSource>().isPlaying,Is.True,"and so is the music");
            LookAt(Disco.Roof);
            trial.HandleJunk(id,JunkAct.Party,0,trial.Latest.Epoch);Assert.That(watch.Party.On,Is.EqualTo(0),"the party stops");
            yield return new WaitForSecondsRealtime(.3f);
            Assert.That(lamp.gameObject.activeSelf,Is.False,"the lights are off");
            LookAt(GnomeToss.Roof);
            trial.HandleJunk(id,JunkAct.Take,0,trial.Latest.Epoch);
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(watch.Gnome.Body.Mode,Is.EqualTo(ToteMode.Held),"the gnome comes down");
            trial.HandleJunk(id,JunkAct.Toss,0,trial.Latest.Epoch);
            yield return new WaitForSecondsRealtime(.2f);
            Assert.That(watch.Gnome.Body.Mode,Is.Not.EqualTo(ToteMode.Held),"and flies");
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
