#if UNITY_EDITOR
using System.Collections;
using Minnow.Icing;
using NUnit.Framework;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // Opens the generated icing scene, hosts it, breaks a piece of ice and restarts.
    public sealed class IcingSmoke
    {
        [UnityTest]
        public IEnumerator HostStrikeAndRestart()
        {
            const string path = "Assets/MinnowGenerated/Icing/Icing.unity";
            if (!System.IO.File.Exists(path)) Assert.Ignore("Generate the White Shelf practice first.");
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(path, new LoadSceneParameters(LoadSceneMode.Single));
            var d = Object.FindFirstObjectByType<IcingDeck>(); // the drill
            Assert.IsNotNull(d);
            Assert.IsNull(Object.FindFirstObjectByType<SeaTrial>());
            Assert.AreEqual(IcingDeck.Protocol, (int)d.net.NetworkConfig.ProtocolVersion);
            d.StartDrill(true, "127.0.0.1");
            float until = Time.realtimeSinceStartup + 40; // s, give up time
            try
            {
                while (d.Latest.Tick < 60 && Time.realtimeSinceStartup < until) yield return null;
                Assert.IsTrue(d.net.IsHost);
                Assert.AreEqual(0, d.Latest.Find(d.net.LocalClientId + 1));
                int patch = IceField.Index("SR4"), before = d.Host.Ice.RemovedGrams(); // rail patch to hit, g gone so far
                var crew = d.Host.Crew; // the host's own array, so writes to crew[0] move the real player
                crew[0].S = 3.4; crew[0].F = 14.6; crew[0].Tool = 0; d.Host.Tools[0].Owner = 0;
                // This test's own yaw replaces the player's, so face the rail straight before the strike.
                crew[0].Yaw = Mathf.PI / 2;
                Assert.AreEqual(Reply.Broke, d.Host.Do(d.net.LocalClientId + 1, d.Host.Epoch, 1000, Icing.Order.Strike, patch, d.Host.Ice.Revision[patch]));
                int tick = d.Latest.Tick;
                while (d.Latest.Tick < tick + 40 && Time.realtimeSinceStartup < until) yield return null;
                Assert.Greater(d.Latest.LooseGrams, 0);
                Assert.AreEqual(before, d.Latest.Removed);
                Assert.AreEqual(0, d.Host.Ice.Imbalance);
                int epoch = d.Latest.Epoch;
                d.Restart(Start.Clean, Sky.Mild, true);
                Assert.Greater(d.Latest.Epoch, epoch);
                Assert.AreEqual(0, d.Latest.FixedGrams);
                Assert.AreEqual(PotState.Secured, d.Latest.Pot);
            }
            finally { d.net.Shutdown(); }
            yield return null;
        }
    }
}
#endif
