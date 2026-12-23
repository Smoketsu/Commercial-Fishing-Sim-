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
                    var lod=test.templates.Find(fish).GetComponent<LODGroup>();
                    Assert.IsNotEmpty(lod.GetLODs()[0].renderers,fish);
                    Assert.Greater(lod.size,.2f,fish);           // metres, or it would switch to the far version too close
                    Assert.Less(lod.size,.8f,fish);
                }
                // The detailed models must take the place of the simple shapes, except the guide table's cutting marks, the basket's wire and the scoop's ice.
                foreach(string piece in new[]{"well/LandingWell","stop/StopPost","basket/LiftBasket","scoop/IceScoop","glove/WorkGlove","knife/FilletKnife","board/SortingTable","bin/SortingTable","guide/SortingTable","tote/FishTote","cap/ToteLid","sleeve/OilskinSleeve"})
                {
                    var model=test.templates.Find(piece);
                    Assert.IsNotNull(model,piece);
                    foreach(var part in model.parent.GetComponentsInChildren<MeshFilter>(true))
                        if(!part.transform.IsChildOf(model) && System.Array.IndexOf(new[]{"guide/FFBB37","basket/779094","scoop/B1DFEA"},model.parent.name+"/"+part.name)<0)
                            Assert.IsTrue(part.sharedMesh==null,piece+" still shows "+part.name);
                }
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
