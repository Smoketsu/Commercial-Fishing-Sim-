using System.Collections;
using System.Reflection;
using Minnow.Icing;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // The Ice Strait practice in the real scene, hosted alone on each boat.
    public sealed class IceStraitSmoke
    {
        [UnityTest]
        public IEnumerator HostBreaksIceAndGoesHome([Values] Boat boat)
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            if(boat==Boat.Northbound && !trial.view.northbound)Assert.Ignore("This scene was generated without the Northbound.");
            trial.HostIceTrial(boat);
            // The first host tick brings the ice. Fitting the boat and building the coast can hold that tick back for seconds in the editor.
            var watch=(Watch)typeof(SeaTrial).GetField("sim",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(trial);
            float until=Time.realtimeSinceStartup+30; // Latest time for the ice, seconds.
            while(watch.Ice==null && Time.realtimeSinceStartup<until)yield return null;
            Assert.That(watch.Ice,Is.Not.Null,$"no ice after 30 s, host tick {trial.Latest.Tick}, recovery scene {trial.Latest.RecoveryClock.Active}");
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That((int)trial.net.NetworkConfig.ProtocolVersion,Is.EqualTo((int)SeaTrial.IcePracticeProtocol));
            Assert.That(Deck.Boat,Is.EqualTo(boat));
            Assert.That(Region.Now.Id,Is.EqualTo(RegionId.IceStrait));
            Assert.That(trial.inlet.gameObject.activeSelf,Is.False);
            var world=GameObject.Find("Ice Strait • world");
            Assert.That(world,Is.Not.Null);
            // Open water at the berth, and shore ice where the chart has land.
            var beside=Harbor.Berth.U()+new Vector3(-8,.2f,0); // Clear of the hull, below the top of the pier.
            Assert.That(Physics.Raycast(beside,Vector3.left,out var hit,20),Is.True);
            Assert.That(hit.collider.name,Is.EqualTo("Shore 3"),"pier west of the berth");

            // Take a mallet at the rack, put ice on the first rail patch and break it.
            void Stand(System.Numerics.Vector3 at,float yaw)
            {
                var s=watch.Crew[0];s.Board(at);s.Yaw=yaw;watch.Crew[0]=s;
                typeof(SeaTrial).GetField("yaw",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(trial,yaw);
            }
            Stand(BoatIce.Rack,0);
            trial.HandleIce(1,trial.Latest.Epoch,IceAct.TakeMallet,0,0);
            Assert.That(watch.IceHands[0].Said,Is.EqualTo(Reply.Done));
            var patch=BoatIce.Plan.Patches[0];
            watch.Ice.Place(0,3*BoatIce.Plan.Bite);
            Stand(new System.Numerics.Vector3((float)patch.S-1,0,(float)patch.F),90);
            yield return new WaitForSecondsRealtime(.2f);
            Assert.That(trial.LatestIce.Hands[0].Has,Is.True);
            int before=watch.Ice.Attached[0];
            trial.HandleIce(1,trial.Latest.Epoch,IceAct.Strike,0,watch.Ice.Revision[0]);
            Assert.That(watch.IceHands[0].Said,Is.EqualTo(Reply.Broke));
            Assert.That(watch.Ice.Attached[0],Is.LessThan(before));
            yield return new WaitForSecondsRealtime(.3f);
            var drawn=trial.view.hull.Find("Boat ice");
            Assert.That(drawn,Is.Not.Null);
            Assert.That(drawn.Find("Ice "+patch.Id).gameObject.activeSelf,Is.True);
            foreach(var solid in drawn.GetComponentsInChildren<Collider>(true))Assert.That(solid.enabled,Is.False,solid.name);

            // Leaving puts Gull Inlet and Tin Minnow back.
            trial.net.Shutdown();
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(Region.Now.Id,Is.EqualTo(RegionId.GullInlet));
            Assert.That(trial.inlet.gameObject.activeSelf,Is.True);
            Assert.That(world.activeSelf,Is.False);
            Assert.That(Deck.Big,Is.False);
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
