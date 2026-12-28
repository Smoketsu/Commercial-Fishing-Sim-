using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // The gillnet practice in the real scene, hosted alone: set the net, get a bite, hook it, and see the fish in the net and in the pen.
    public sealed class GillSmoke
    {
        [UnityTest,Timeout(120000)]
        public IEnumerator HostSetsAndHauls()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostGillTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That((int)trial.net.NetworkConfig.ProtocolVersion,Is.EqualTo(SeaTrial.GillPracticeProtocol));
            var watch=(Watch)Field("sim").GetValue(trial);
            Assert.That(watch.Fitted,Is.EqualTo(RailKit.Gill));
            var root=trial.view.hull.Find("Port gillnet kit");
            Assert.That(root,Is.Not.Null);
            Assert.That(root.GetComponentsInChildren<Collider>(true),Is.Empty);
            for(int n=0;n<6;n++)Assert.That(trial.view.fish.rods[n].grip.gameObject.activeSelf,Is.EqualTo(!LineRig.Masked(n)),"rod "+n);

            Put(watch,Deckhand.NetFeet);
            trial.HandleGill(1,GillAct.Throw,trial.Latest.Epoch);
            // Pushed ahead at 2 m/s until all of the net is out.
            var body=trial.vessel.body;
            for(float end=Time.realtimeSinceStartup+60;trial.LatestGill.Stage!=GillStage.Fishing && Time.realtimeSinceStartup<end;)
            {
                body.linearVelocity=body.rotation*Vector3.forward*2;
                yield return new WaitForFixedUpdate();
            }
            Assert.That(trial.LatestGill.Stage,Is.EqualTo(GillStage.Fishing),"the net is set");
            Assert.That(trial.LatestGill.Nodes.Length,Is.EqualTo(GillRig.Panels+1));

            // Hook the near marker, and put known fish in the net, over the pen and in it.
            for(float end=Time.realtimeSinceStartup+5;Time.realtimeSinceStartup<end;){body.linearVelocity=Vector3.zero;yield return new WaitForFixedUpdate();}
            trial.HandleGill(1,GillAct.Hook,trial.Latest.Epoch);
            yield return new WaitForSecondsRealtime(.3f);
            Assert.That(trial.LatestGill.Stage,Is.EqualTo(GillStage.Hauling),"hooked");
            var rig=(GillRig)Field("gill").GetValue(trial);
            var fish=(List<GillRig.Fish>)typeof(GillRig).GetField("fish",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(rig);
            fish.Clear();
            void Add(Berth at,MarketFish kind,int n)=>fish.Add(new GillRig.Fish{Group=1,Sample=n,Kind=kind,At=at,Seat=at==Berth.Scoop?0:n,Arc=1.5f,Tugs=1});
            Add(Berth.Pocket,MarketFish.Cod,1);Add(Berth.Scoop,MarketFish.Cod,2);Add(Berth.Well,MarketFish.Pollock,3);
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(Drawn(root,"Cod")+Drawn(root,"Pollock"),Is.GreaterThanOrEqualTo(2),"the fish over the pen and the one in it");
            trial.HandleGill(1,GillAct.Pull,trial.Latest.Epoch);
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.LatestGill.Count(Berth.Well),Is.EqualTo(2),"it came free");
            foreach(Transform t in root)
                if(t.gameObject.activeSelf && (t.name=="Cod" || t.name=="Pollock"))Assert.That(t.localPosition.y,Is.LessThan(GillGear.Pen.Size.Y),t.name+" lies in the pen");

            trial.net.Shutdown();
            yield return new WaitForSecondsRealtime(1);
            foreach(var rod in trial.view.fish.rods)Assert.That(rod.grip.gameObject.activeSelf,Is.True,"rods back");
        }
        // Fish models of one kind that show now. root: the kit.
        static int Drawn(Transform root,string kind){int n=0;foreach(Transform t in root)if(t.name==kind && t.gameObject.activeSelf)n++;return n;}
        // Stands the host at a place on deck. at: deck metres.
        static void Put(Watch watch,System.Numerics.Vector3 at){var s=watch.Crew[0];s.Board(at);watch.Crew[0]=s;}
        static FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public);
        [UnityTearDown]
        public IEnumerator Stop()
        {
            if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            yield return null;
            yield return null;
        }
    }
}
