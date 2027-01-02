using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    public sealed class InletSmoke
    {
        [UnityTest]
        public IEnumerator FixedShoreAndPracticeReturn()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            var inlet=trial.inlet;
            Assert.That(inlet!=null,Is.True,"Regenerate Sea Trial");
            Assert.That(Object.FindObjectsByType<InletView>(FindObjectsSortMode.None).Length,Is.EqualTo(1));
            Assert.That(inlet.GetComponentsInChildren<Collider>(true).Length,Is.EqualTo(InletShore.Land.Length));
            var mainland=inlet.GetComponentInChildren<MeshCollider>(true);
            Assert.That(mainland.sharedMesh.vertexCount,Is.EqualTo(2*(InletMainland.Count+2)));
            var air=inlet.GetComponent<InletAtmosphere>();
            Assert.That(air,Is.Not.Null);
            Assert.That(air.density.width,Is.EqualTo(InletAir.Size));
            Assert.That(air.shader.isSupported,Is.True);
            var trees=inlet.GetComponent<InletForest>();
            Assert.That(trees,Is.Not.Null);
            Assert.That(trees.meshes.Length,Is.EqualTo(16));
            Assert.That(trees.trees.Length,Is.GreaterThan(6502));
            Assert.That(trees.leaves.enableInstancing,Is.True);
            Assert.That(trees.leaves.GetFloat("_AlphaCutoffEnable"),Is.EqualTo(1));
            var tower=inlet.parts[0].pivot;
            Assert.That(tower.position,Is.EqualTo(Inlet.Light.U()));
            trial.HostTrial();
            yield return new WaitForSeconds(2);
            trial.vessel.body.linearVelocity=Vector3.forward*3;
            yield return new WaitForSeconds(1);
            Assert.That(tower.position,Is.EqualTo(Inlet.Light.U()));
            Assert.That(inlet.ActivePieces,Is.Positive);
            Assert.That(trees.Submitted,Is.Positive);
            Assert.That(air.Submitted,Is.True);
            inlet.atmosphere=false;
            yield return null;yield return null;
            Assert.That(air.Submitted,Is.False);
            Assert.That(trees.Submitted,Is.Positive);
            inlet.atmosphere=true;
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            var sun=trial.ocean.sun;
            inlet.scrub=true;
            foreach(float clock in new[]{0f,630f,1259f})
            {
                inlet.seconds=clock;
                yield return new WaitForSeconds(.12f);
                Assert.That(Vector3.Dot(-sun.transform.forward,InletSun.Direction(clock).U()),Is.GreaterThan(.9999f));
            }
            inlet.scrub=false;
#endif
            inlet.scenery=false;
            yield return null;yield return null;
            Assert.That(inlet.Queries,Is.Zero);
            Assert.That(trees.Submitted,Is.Zero);
            Assert.That(air.Submitted,Is.False);
            Assert.That(Quaternion.Angle(trial.ocean.sun.transform.rotation,Quaternion.Euler(37,-29,0)),Is.LessThan(.1f));
            Assert.That(tower.gameObject.activeInHierarchy,Is.False);
            Assert.That(trial.view.fish.schools[0].gameObject.activeInHierarchy,Is.True);
            Assert.That(inlet.GetComponentsInChildren<Collider>().Length,Is.EqualTo(InletShore.Land.Length));
            var cast=new Ray(new Vector3(0,.1f,72.5f),Vector3.left);
            Assert.That(mainland.Raycast(cast,out RaycastHit hit,200),Is.True);
            Assert.That(hit.point.x,Is.EqualTo(InletMainland.East(72.5f)).Within(.01f));
            var ground=System.Array.Find(inlet.parts,p=>p.pivot.name=="Western ranges • mainland").land; // The hills and mountains.
            Assert.That(ground.sharedMaterials[1],Is.EqualTo(inlet.land),"textured land");
            inlet.scenery=true;inlet.lowDetail=true;
            yield return new WaitForSeconds(.1f);
            Assert.That(ground.sharedMaterials[1],Is.EqualTo(inlet.flat),"plain land on Low");
            Assert.That(tower.gameObject.activeInHierarchy,Is.True);
            Assert.That(trial.ReturnDrill(ReturnKind.Wipe),Is.True);
            yield return new WaitForSeconds(.2f);
            foreach(var p in inlet.parts)
                if(p.kind==InletMotion.Buyer || p.kind==InletMotion.Back)
                    Assert.That(p.pivot.gameObject.activeInHierarchy,Is.False);
            trial.SkipRecovery();
            yield return new WaitForSeconds(.4f);
            Assert.That(trial.Latest.RecoveryClock.Active,Is.False);
            Assert.That(tower.position,Is.EqualTo(Inlet.Light.U()));
        }
        [UnityTearDown]
        public IEnumerator Stop()
        {
            if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            yield return null;yield return null;
        }
    }
}
