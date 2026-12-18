using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    public sealed class SeaTrialSmoke
    {
        [UnityTest]
        public IEnumerator SpawnFloatRecoverAndRestart()
        {
            const string path="Assets/MinnowGenerated/SeaTrial.unity";
            Assert.That(SceneUtility.GetBuildIndexByScenePath(path),Is.GreaterThanOrEqualTo(0),
                "Use Minnow > 1 Generate and open Sea Trial first.");
            yield return SceneManager.LoadSceneAsync(path);
            var trial=SeaTrial.Active;
            Assert.That(trial,Is.Not.Null);
            Assert.That(trial.view.tote,Is.Not.Null,"Regenerate the Sea Trial for 0.4.");
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(4);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That(trial.Latest.A.Id,Is.EqualTo(1UL));
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Deck));
            Assert.That(trial.Latest.Box.Mode,Is.EqualTo(ToteMode.Deck));
            Assert.That(trial.Latest.Box.Owner,Is.EqualTo(0UL));
            var relative=trial.view.hull.InverseTransformPoint(trial.view.tote.position);
            Assert.That(Vector3.Distance(relative,trial.Latest.Box.Point.U()),Is.LessThan(.05f));
            trial.HandleTote(1,ToteAction.Take,trial.Latest.Box.Revision);
            yield return new WaitForSecondsRealtime(.1f);
            Assert.That(trial.Latest.Box.Owner,Is.EqualTo(0UL),"Port spawn must be outside pickup range");
            int samples=trial.ocean.Samples, misses=trial.ocean.Misses;
            yield return new WaitForSecondsRealtime(1);
            int queries=trial.ocean.Samples-samples;
            Assert.That(queries,Is.GreaterThan(0));
            Assert.That(trial.ocean.Misses-misses,Is.LessThan(queries*.05f),"HDRP water projection failures");
            Assert.That(trial.vessel.body.position.y,Is.InRange(-.5f,2f));
            Assert.That(trial.Practice(true),Is.True);
            yield return new WaitForFixedUpdate();
            yield return new WaitForFixedUpdate();
            var state=trial.Latest;
            Assert.That(state.B.Id,Is.EqualTo(SeaTrial.PracticeId));
            Assert.That(state.B.Mode,Is.EqualTo(Mode.Stagger));
            var peer=trial.net.LocalClient.PlayerObject.GetComponent<CrewPeer>();
            peer.CrewRpc(CrewAction.Grab,state.B.Id,state.A.Revision,state.B.Revision,42);
            yield return new WaitForFixedUpdate();
            Assert.That(trial.Latest.B.Mode,Is.EqualTo(Mode.Held));
            Assert.That(trial.Latest.A.Rescue,Is.EqualTo((byte)1));
            peer.CrewRpc(CrewAction.Release,0,0,0,42);
            yield return new WaitForFixedUpdate();
            Assert.That(trial.Latest.B.Mode,Is.EqualTo(Mode.Deck));
            Assert.That(trial.Latest.B.Protected,Is.GreaterThan(0));
            trial.Use(1,ActionKey.Overboard);
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Swim));
            trial.Use(1,ActionKey.Respawn);
            yield return new WaitForSecondsRealtime(.25f);
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Deck));
            trial.net.Shutdown();
            yield return new WaitForSecondsRealtime(1);
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(1);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That(trial.Latest.A.Id,Is.EqualTo(1UL));
            Assert.That(trial.Latest.Pilot,Is.Zero);
        }

        [UnityTearDown]
        public IEnumerator Stop()
        {
            if (SeaTrial.Active && SeaTrial.Active.net.IsListening) SeaTrial.Active.net.Shutdown();
            yield return null;
            yield return null;
        }
    }
}
