using System.Collections;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed class NetDeploymentSmoke
    {
        [Test]
        public void NetStatusKeepsMotorAndClutchVisible()
        {
            Assert.That(System.Runtime.InteropServices.Marshal.SizeOf<NetImage>(),Is.EqualTo(1000));
            Assert.That(System.Runtime.InteropServices.Marshal.OffsetOf<NetImage>(nameof(NetImage.Length)).ToInt32(),Is.EqualTo(988));
            var image=new NetImage{Drive=NetDrive.Stopped,Relief=1};
            StringAssert.Contains("STOPPED",image.MotorLabel(false));
            StringAssert.Contains("SLIP",image.MotorLabel(false));
            StringAssert.Contains("LINK LOST",image.MotorLabel(true));
            StringAssert.Contains("STOPPED",image.MotorLabel(true));
        }

        // One world update must fit one unreliable packet. Netcode allows 1,296 bytes and can add 56 of its own.
        // If a new field fails this, shrink something else or send it separately, and raise SeaTrial.Protocol.
        [Test]
        public void SnapshotFitsOnePacket() =>
            Assert.That(Unity.Collections.LowLevel.Unsafe.UnsafeUtility.SizeOf<Snapshot>(),Is.LessThanOrEqualTo(1216));

        [UnityTest]
        public IEnumerator HostRigFeedsRealWaterAndStops()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostNetTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That((int)trial.net.NetworkConfig.ProtocolVersion,Is.EqualTo(SeaTrial.NetPracticeProtocol));
            var root=trial.view.hull.Find("Port net station");
            Assert.That(root,Is.Not.Null);
            Assert.That(root.GetComponentsInChildren<Collider>(true),Is.Empty);
            Assert.That(trial.view.fish.rods[1].grip.gameObject.activeSelf,Is.False);
            Assert.That(trial.view.fish.rods[2].grip.gameObject.activeSelf,Is.False);
            var watch=(Watch)typeof(SeaTrial).GetField("sim",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(trial);
            int slot=watch.Find(1);
            var s=watch.Crew[slot];
            s.Board(new V(-.78f,0,-4.12f));s.Yaw=239;s.Pitch=44;
            watch.Crew[slot]=s;
            var rig=watch.NetRig;
            trial.HandleNet(1,NetOrder.Claim,rig.Revision,trial.Latest.Epoch);
            Assert.That(rig.Owner,Is.EqualTo(1UL));
            trial.HandleNet(1,NetOrder.Pay,rig.Revision,trial.Latest.Epoch);
            // Controlled pre-roll through the production solver and the scene water.
            // The next real fixed update must brake when no button is held.
            var cmd=new Command{Seq=1,Keys=Buttons.Reel};
            for(int i=0;i<150;i++)rig.Step(trial.vessel.Pose,trial.ocean,s,true,cmd);
            yield return new WaitForSecondsRealtime(.35f);
            var image=trial.LatestNet;
            Assert.That(image.Length,Is.GreaterThan(5f));
            Assert.That(image.Drive,Is.EqualTo(NetDrive.Brake));
            Assert.That(image.At(0).Top.Y,Is.GreaterThan(image.At(0).Lead.Y));
            Assert.That(root.Find("Wet net").GetComponent<MeshFilter>().sharedMesh.vertexCount,Is.Positive);
            trial.HandleNet(1,NetOrder.Stop,image.Revision,trial.Latest.Epoch);
            yield return new WaitForSecondsRealtime(.15f);
            Assert.That(trial.LatestNet.Drive,Is.EqualTo(NetDrive.Stopped));
            Assert.That(trial.LatestNet.Owner,Is.Zero);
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
