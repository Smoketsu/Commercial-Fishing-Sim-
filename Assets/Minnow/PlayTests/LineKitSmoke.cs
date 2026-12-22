using System.Collections;
using System.Reflection;
using Minnow.Longline;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Tin Minnow's longline kit in the real scene, hosted alone.
    public sealed class LineKitSmoke
    {
        [UnityTest]
        public IEnumerator HostFitsKitBaitsAndLosesPower()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostLineTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That((int)trial.net.NetworkConfig.ProtocolVersion,Is.EqualTo(SeaTrial.LinePracticeProtocol));
            var root=trial.view.hull.Find("Port longline kit");
            Assert.That(root,Is.Not.Null);
            Assert.That(root.GetComponentsInChildren<Collider>(true),Is.Empty);
            var watch=(Watch)Field("sim").GetValue(trial);
            Assert.That(watch.Fitted,Is.EqualTo(RailKit.Longline));
            Assert.That(watch.FitNet(true),Is.False,"net and longline must not share the rail");

            // Bait hook 1 as the host, one step at a time.
            var s=watch.Crew[0];s.Board(new V(-1.25f,0,-3.4f));watch.Crew[0]=s;
            int seq=0; // Order number, which must rise.
            bool Do(Act act)
            {
                var line=trial.LatestLine.Line;
                trial.HandleLine(1,trial.Latest.Epoch,line.Epoch,line.Revision,line.Crew[1].Lease,++seq,act,0);
                return line.Crew[1].Gesture==act; // Set only when the host accepts the order.
            }
            foreach(var act in new[]{Act.Take,Act.Lift,Act.Pierce,Act.Seat,Act.Park})
            {
                yield return new WaitForSecondsRealtime(.25f);
                Assert.That(Do(act),Is.True,act.ToString());
            }
            Assert.That(trial.LatestLine.Line.Baited,Is.EqualTo(1));
            Assert.That(KitPacket.Write((DeckKit)Field("kit").GetValue(trial),1).Length,Is.LessThanOrEqualTo(1100));

            ((DeckKit)Field("kit").GetValue(trial)).SwitchedOff=true;
            yield return new WaitForSecondsRealtime(.2f);
            Assert.That(trial.LatestLine.Powered,Is.False);
            Assert.That(trial.LatestLine.Line.Drive,Is.EqualTo(Drive.Brake));
        }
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
