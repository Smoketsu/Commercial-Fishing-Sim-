using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed class OceanSmoke
    {
        [UnityTest]
        public IEnumerator NativeDisplacementContactAndCut()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTrial();
            yield return new WaitForSeconds(4);
            var o=trial.ocean;
            float day=o.CameraEV;
            Assert.That(day,Is.EqualTo(12.6f).Within(.01f));
            o.Front(1);
            Assert.That(o.CameraEV,Is.EqualTo(day-2.1f).Within(.01f));
            for(int n=0;n<3;n++){o.Front(.85f);o.Front(1);}
            Assert.That(o.CameraEV,Is.EqualTo(day-2.1f).Within(.01f));
            o.Front(-1);
            Assert.That(o.CameraEV,Is.EqualTo(day).Within(.01f));
            // In play a storm that ends, or is skipped, must clear over seconds and never in one frame.
            o.Front(1);
            float dark=o.sun.intensity;
            o.Front(-1,false);
            Assert.That(o.CameraEV,Is.EqualTo(day-2.1f).Within(.05f),"The storm's light snapped off");
            Assert.That(o.sun.intensity,Is.EqualTo(dark).Within(dark*.02f));
            yield return new WaitForSeconds(o.settings.lightSeconds+.3f);
            Assert.That(o.CameraEV,Is.EqualTo(day).Within(.01f),"The storm's light never cleared");
            var fx=o.contact;
            Assert.That(fx && o.settings && trial.vessel.seaSettings==o.settings,Is.True,"Regenerate Sea Trial");
            Assert.That(fx.overlay && fx.overlay.isSupported && fx.deformer && fx.deformer.isSupported,Is.True);
            var overlay=fx.GetComponent<MeshRenderer>().sharedMaterial;
            Assert.That(overlay.GetFloat("_HasFoamMaps"),Is.EqualTo(1f),"Check Resources imports");
            Assert.That(overlay.GetTexture("_Spume").name,Is.EqualTo("MinnowSpume"));
            Assert.That(overlay.GetTexture("_Froth").name,Is.EqualTo("MinnowFoam001"));
            Assert.That(overlay.GetTexture("_Lace").name,Is.EqualTo("MinnowFoam003"));
            Assert.That(fx.windshield && fx.windshield.wetPane && fx.windshield.wetPane.isSupported,Is.True);
            Assert.That(fx.windshield.transform.Find(WetGlass.Rail),Is.Not.Null);
            for(int i=0;i<6;i++)Assert.That(fx.windshield.transform.Find(WetGlass.Link(i)),Is.Not.Null);
            int start=o.Samples,miss=o.Misses,display=o.DisplaySamples,lost=o.DisplayMisses;
            float min=float.MaxValue,max=float.MinValue;
            for(int i=0;i<120;i++)
            {
                int n=o.Samples;
                var point=trial.Latest.Hull.World(new V(0,0,5));
                float y=o.DisplayHeight(point);
                Assert.That(o.Samples,Is.EqualTo(n));
                min=Mathf.Min(y,min);max=Mathf.Max(y,max);
                yield return new WaitForFixedUpdate();
            }
            Debug.Log($"Minnow calm bow range {min:F3}..{max:F3} m, host {o.Samples-start} queries with {o.Misses-miss} misses, display {o.DisplaySamples-display} queries with {o.DisplayMisses-lost} misses");
            Assert.That(o.Samples-start,Is.GreaterThan(1200));
            Assert.That(o.Misses,Is.EqualTo(miss));
            Assert.That(o.DisplayMisses,Is.EqualTo(lost));
            Assert.That(max-min,Is.GreaterThan(.005f),"Flat surface despite successful queries");
            trial.vessel.body.linearVelocity=Vector3.forward*6;
            yield return new WaitForSeconds(1);
            Assert.That(fx.Stations,Is.GreaterThan(1));
            Assert.That(fx.ActiveDecals,Is.Positive);
            Assert.That(fx.GetComponent<MeshFilter>().sharedMesh.vertexCount,Is.Positive);
            Assert.That(fx.GetComponentsInChildren<Collider>(true),Is.Empty);
            o.Set(1,1,1);
            yield return new WaitForFixedUpdate();
            Assert.That(o.Severity,Is.LessThan(.5f));
            yield return new WaitForSeconds(o.settings.blendSeconds+.2f);
            Assert.That(o.Severity,Is.EqualTo(1).Within(.01f));
            Assert.That(trial.ReturnDrill(ReturnKind.Sinking),Is.True);
            yield return new WaitForSeconds(.2f);
            Assert.That(fx.Stations+fx.Drops+fx.ActiveDecals,Is.Zero);
            trial.SkipRecovery();
            yield return new WaitForSeconds(.4f);
            Assert.That(trial.Latest.RecoveryClock.Active,Is.False);
            Assert.That(o.Severity,Is.LessThan(.01f),"The storm's swell was left over after the reset");
            Assert.That(fx.Stations,Is.Zero);
        }

        [UnityTearDown]
        public IEnumerator Stop()
        {
            if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            yield return null;yield return null;
        }
    }
}
