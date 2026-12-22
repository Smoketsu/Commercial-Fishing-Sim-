using System.Collections;
using System.Linq;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Tin Minnow's fishing net in the real scene, hosted alone.
    public sealed class NetHaulSmoke
    {
        [UnityTest]
        public IEnumerator HostFitsNetPaysOutAndLosesPower()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostNetFishing();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That((int)trial.net.NetworkConfig.ProtocolVersion,Is.EqualTo(SeaTrial.NetFishingProtocol));
            var watch=(Watch)Field("sim").GetValue(trial);
            Assert.That(watch.Fitted,Is.EqualTo(RailKit.Net));
            Assert.That(watch.Grounds.Groups.Any(g=>g.Species==StockKind.Herring),Is.True,"herring stocked");
            foreach(var name in new[]{"Port net station","Net catch"})
            {
                var root=trial.view.hull.Find(name);
                Assert.That(root,Is.Not.Null,name);
                Assert.That(root.GetComponentsInChildren<Collider>(true),Is.Empty,name);
            }
            Assert.That(trial.LatestHaul.Phase,Is.EqualTo(HaulPhase.Ready));

            // Take the lever as the host. Nothing can be hooked or scooped yet.
            var s=watch.Crew[0];s.Board(new V(-.78f,0,-4.12f));s.Yaw=239;s.Pitch=41;watch.Crew[0]=s;
            typeof(SeaTrial).GetField("yaw",Private).SetValue(trial,239f);typeof(SeaTrial).GetField("pitch",Private).SetValue(trial,41f);
            yield return new WaitForSecondsRealtime(.3f);
            trial.HandleNet(1,NetOrder.Claim,watch.NetRig.Revision,trial.Latest.Epoch);
            Assert.That(watch.NetRig.Owner,Is.EqualTo(1ul));
            int revision=watch.NetRig.Revision;
            trial.HandleNet(1,NetOrder.Hook,revision,trial.Latest.Epoch);
            Assert.That(watch.NetRig.Pinned,Is.False);

            var haul=(NetHaul)Field("haul").GetValue(trial);
            haul.SwitchedOff=true;
            yield return new WaitForSecondsRealtime(.2f);
            Assert.That(trial.LatestHaul.Powered,Is.False);
            trial.HandleNet(1,NetOrder.Pay,watch.NetRig.Revision,trial.Latest.Epoch);
            Assert.That(watch.NetRig.Drive,Is.EqualTo(NetDrive.Brake),"no power, no winch");
            haul.SwitchedOff=false;
            yield return new WaitForSecondsRealtime(.2f);
            trial.HandleNet(1,NetOrder.Pay,watch.NetRig.Revision,trial.Latest.Epoch);
            Assert.That(watch.NetRig.Drive,Is.EqualTo(NetDrive.Paying));
        }
        const BindingFlags Private=BindingFlags.Instance|BindingFlags.NonPublic;
        static FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,Private);
        [UnityTearDown]
        public IEnumerator Stop()
        {
            if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            yield return null;
            yield return null;
        }
    }
}
