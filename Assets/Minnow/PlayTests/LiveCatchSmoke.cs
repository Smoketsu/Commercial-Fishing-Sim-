#if UNITY_EDITOR
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEditor.SceneManagement;
using Minnow.LiveCatch;

namespace Minnow
{
    public sealed class LiveCatchSmoke
    {
        [UnityTest]
        public IEnumerator HostFaultAndReset()
        {
            const string path = "Assets/MinnowGenerated/LiveCatch/LiveCatch.unity";
            if (!System.IO.File.Exists(path)) Assert.Ignore("Generate the live crab practice deck first.");
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(path, new LoadSceneParameters(LoadSceneMode.Single));
            var d = Object.FindFirstObjectByType<TankDeck>();
            Assert.IsNotNull(d);
            Assert.IsNull(Object.FindFirstObjectByType<SeaTrial>());
            Assert.AreEqual(2323, (int)d.net.NetworkConfig.ProtocolVersion);
            d.StartDrill(true, "127.0.0.1");
            float until = Time.realtimeSinceStartup + 30; // Give up after 30 real seconds.
            try
            {
                while (d.Latest.Tick < 5 && Time.realtimeSinceStartup < until) yield return null;
                Assert.IsTrue(d.net.IsHost);
                Assert.AreEqual(0, d.Latest.Find(1));
                Assert.AreEqual(FlowSource.Main, d.Latest.Flow);
                d.Host.BlockReturn();
                Assert.IsTrue(d.Latest.Powered);
                Assert.AreEqual(FlowSource.None, d.Latest.Flow);
                int from = d.Latest.Tick; // Tick of the fault.
                while (d.Latest.Tick < from + 50 && Time.realtimeSinceStartup < until) yield return null;
                Assert.AreEqual(d.Latest.Tick - from, d.Latest.Lots[0].NoFlow);
                d.ResetDeck(true);
                Assert.AreEqual(4, d.Latest.Aboard);
                Assert.AreEqual(0, d.Latest.Find(1));
                Assert.AreEqual(FlowSource.Main, d.Latest.Flow);
                yield return null;
            }
            finally { d.net.Shutdown(); }
            yield return null;
        }
    }
}
#endif
