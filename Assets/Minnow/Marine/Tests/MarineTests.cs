using NUnit.Framework;
using UnityEditor;
using UnityEngine;
namespace Minnow.Marine
{
    public sealed class MarineTests
    {
        [TestCase(5)]
        [TestCase(10)]
        public void ConcealsSpeciesUntilReveal(int mode){
            var p=new Practice(9,mode,1);p.Join(1);p.Step();
            var view=new Display();var packet=p.View.Write();
            Assert.IsTrue(view.Read(packet));Assert.IsFalse(view.Read(packet));
            Assert.AreEqual(0,view.Count);
            Assert.IsFalse(view.Prompt.Contains("Halibut")||view.Prompt.Contains("Pollock"));
        }
        [TestCase(0,12)]
        [TestCase(1,7)]
        [TestCase(2,7)]
        public void RetainedOnly(int mode,int count){
            var v=new Voyage(1);var s=new SetReplay(v,mode);
            for(int i=0;i<1700&&!s.Done;i++)s.Step();
            Assert.IsTrue(s.Done);Assert.AreEqual(count,v.Sea.Captured);v.Reconcile();
            Assert.IsFalse(v.Resolve(s.Wet,true));
        }
        [Test] public void RegionalPeer(){
            var p=new Practice(1,2,0,area:Waters.GullInlet,season:Season.Winter);
            p.Step();var v=new Display();Assert.IsTrue(v.Read(p.View.Write()));
            Assert.AreEqual(Waters.GullInlet,v.Area);Assert.AreEqual(Season.Winter,v.Season);
            Assert.AreEqual(StockKind.Pollock,v.Fish[0].Kind);
            Assert.IsFalse(Regional.Has(Waters.IceStrait,StockKind.Mackerel));
        }
        [Test] public void AcceptsAnotherHostWithAnOlderCount(){
            var view=new Display();
            Assert.IsTrue(view.Read(new Display{Epoch=12,Tick=900}.Write()));
            var next=new Display{Epoch=3,Tick=2}.Write();
            Assert.IsFalse(view.Read(next),"Late frames of an old run stay refused within one session");
            view.Forget();
            Assert.IsTrue(view.Read(next));
        }
        [Test] public void RigInventory(){
            foreach(StockKind k in System.Enum.GetValues(typeof(StockKind)))
            foreach(string prefix in new[]{"","Atlantic"})
            foreach(string suffix in new[]{"","Shoal"}){
                var g=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/MinnowMarineLab/"+prefix+k+suffix+".prefab");
                Assert.IsNotNull(g,"Run Minnow > Marine 1.8 > Generate catch practice first");
                var rig=g.GetComponent<MarineRig>();Assert.AreEqual(14,rig.Bones.Length);Assert.AreEqual(prefix.Length>0,rig.Atlantic);
                Assert.IsNotNull(rig.ForeSupport);Assert.IsNotNull(rig.AftSupport);
                var mesh=g.GetComponent<SkinnedMeshRenderer>().sharedMesh;
                Assert.AreEqual(mesh.vertexCount,mesh.boneWeights.Length);
                Assert.AreEqual(1,mesh.bounds.size.x,.012f);
            }
        }
    }
}
