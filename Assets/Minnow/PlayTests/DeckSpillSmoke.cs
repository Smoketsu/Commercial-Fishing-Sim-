#if UNITY_EDITOR
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEditor.SceneManagement;
using Minnow.Spill;

namespace Minnow
{
    public sealed class DeckSpillSmoke
    {
        [UnityTest]
        public IEnumerator HostSpillAndReset()
        {
            const string path="Assets/MinnowGenerated/DeckSpill/DeckSpill.unity";
            if(!System.IO.File.Exists(path)) Assert.Ignore("Generate the two-player deck first.");
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(path,new LoadSceneParameters(LoadSceneMode.Single));
            var all=Object.FindObjectsByType<SpillDeck>(FindObjectsSortMode.None);
            Assert.AreEqual(1,all.Length);
            Assert.IsNull(Object.FindFirstObjectByType<SeaTrial>());
            var d=all[0];
            Assert.AreEqual(2816,(int)d.net.NetworkConfig.ProtocolVersion);
            d.StartDrill(true,"127.0.0.1");
            float until=Time.realtimeSinceStartup+30;
            try
            {
                while(d.Latest.Tick<2 && Time.realtimeSinceStartup<until) yield return null;
                Assert.IsTrue(d.net.IsHost);
                Assert.AreNotEqual(0UL,d.Latest.Crew[0].Id);
                d.OpenNet();
                while(d.Latest.Tick<220 && Time.realtimeSinceStartup<until) yield return null;
                Assert.AreEqual(96,d.Latest.Count);
                Assert.Greater(d.Latest.Received,0);
                int epoch=d.Latest.Epoch;
                d.ResetDeck(true);
                Assert.Greater(d.Latest.Epoch,epoch);
                Assert.AreEqual(0,d.Latest.Count);
                d.OpenNet();
                while(d.Latest.Tick<8 && Time.realtimeSinceStartup<until) yield return null;
                Assert.AreEqual(4,d.Latest.Count);
            }
            finally { d.net.Shutdown(); }
            yield return null;
        }
    }
}
#endif
