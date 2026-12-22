#if UNITY_EDITOR
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEditor.SceneManagement;
using Minnow.Processing;
namespace Minnow
{
    public sealed class ProcessingSmoke
    {
        [UnityTest]
        public IEnumerator BothPracticeDecks()
        {
            foreach(string deck in new[]{"Minnow","Heron"}){
                string path="Assets/MinnowGenerated/Processing/"+deck+".unity";
                if(!System.IO.File.Exists(path))Assert.Ignore("Generate both processing practice scenes first.");
                yield return EditorSceneManager.LoadSceneAsyncInPlayMode(path,new LoadSceneParameters(LoadSceneMode.Single));
                var all=Object.FindObjectsByType<ProcessingDeck>(FindObjectsSortMode.None);
                Assert.AreEqual(1,all.Length);
                var test=all[0];
                Assert.AreEqual(deck=="Heron",test.heron);
                Assert.AreEqual(test.heron ? 1212 : 1211, (int)test.net.NetworkConfig.ProtocolVersion);
                // Both catch templates must carry the detailed fish and its simple far version.
                foreach(string fish in new[]{"silver","cod"}){
                    var levels=test.templates.Find(fish).GetComponentsInChildren<MeshFilter>(true);
                    Assert.AreEqual(2,levels.Length,"Regenerate the processing decks");
                    Assert.Greater(levels[0].sharedMesh.vertexCount,5000);
                    Assert.Less(levels[1].sharedMesh.vertexCount,1000);
                }
                // The detailed models must be in the templates they replace.
                foreach(string piece in new[]{"stop/StopPost","basket/LiftBasket","board/SortingTable","bin/SortingTable","guide/SortingTable","sleeve/OilskinSleeve"})
                    Assert.IsNotNull(test.templates.Find(piece),piece);
                test.Practice();
                float until=Time.realtimeSinceStartup+25;
                while(test.Latest.Tick<255&&Time.realtimeSinceStartup<until)yield return null;
                Assert.IsTrue(test.Latest.High);
                Assert.AreEqual(4,test.Latest.Count(Station.A));Assert.AreEqual(4,test.Latest.Count(Station.B));
                Assert.AreEqual(0,test.Latest.Slots);
                test.net.Shutdown();yield return null;
                while(test.net&&test.net.ShutdownInProgress)yield return null;
            }
        }
    }
}
#endif
