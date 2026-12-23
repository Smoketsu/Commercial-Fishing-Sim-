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
    // Backs the Northbound into a wall in the real scene and looks for the dent. Hosted alone.
    public sealed class HullDamageSmoke
    {
        const BindingFlags Hidden=BindingFlags.Instance|BindingFlags.NonPublic; // For private members of SeaTrial.
        GameObject wall;     // What she hits. Gone after the test.

        [UnityTest,Timeout(120000)]
        public IEnumerator WallDentsTheStern()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            if(!trial.view.northbound)Assert.Ignore("Generate the walkable Northbound first, then Sea Trial.");
            trial.HostNorthboundTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(Deck.Boat,Is.EqualTo(Boat.Northbound));
            var watch=(Watch)typeof(SeaTrial).GetField("sim",Hidden).GetValue(trial); // The host's simulation.
            // Meshes drawn with a dent, and layers of scraped paint.
            int Bent()=>trial.view.hull.GetComponentsInChildren<MeshFilter>(true).Count(f=>f.sharedMesh && f.sharedMesh.name.EndsWith(" dented"));
            int Scars()=>trial.view.hull.GetComponentsInChildren<MeshRenderer>(true).Count(r=>r.name.StartsWith("Hull scar "));
            float worst=0;   // Longest frame while a dent was made and swapped in, seconds.
            IEnumerator Until(int scars)
            {
                float end=Time.realtimeSinceStartup+30,start=Time.realtimeSinceStartup; // Give up then.
                worst=0;
                while(Scars()!=scars && Time.realtimeSinceStartup<end){yield return null;worst=Mathf.Max(worst,Time.unscaledDeltaTime);}
                yield return null;worst=Mathf.Max(worst,Time.unscaledDeltaTime);
                Assert.That(Scars(),Is.EqualTo(scars),"dents on screen");
                Debug.Log("Hull damage: "+scars+" dents on screen after "+(Time.realtimeSinceStartup-start).ToString("0.0")+" s");
            }
            Assert.That(watch.Blows.Hits.Count,Is.Zero);
            Assert.That(Bent(),Is.Zero);

            var body=trial.vessel.body;
            wall=GameObject.CreatePrimitive(PrimitiveType.Cube);
            wall.transform.localScale=new Vector3(30,12,3);
            wall.transform.SetPositionAndRotation(body.position+body.rotation*new Vector3(0,0,-NorthboundHull.Mid-3.5f),body.rotation); // Two metres behind her.
            body.linearVelocity=body.rotation*Vector3.back*4; // About 8 knots astern.
            yield return Until(1);
            Debug.Log("Hull damage: longest frame with one dent "+(worst*1000).ToString("0")+" ms");
            Assert.That(watch.Blows.Hits.Count,Is.EqualTo(1),"one bump is one hit");
            var hit=watch.Blows.Hits[0];
            Assert.That(hit.Point.Z,Is.LessThan(-15),"struck the stern");
            Assert.That(hit.Push.Z,Is.GreaterThan(.7f),"the wall came from astern");
            Assert.That(Bent(),Is.GreaterThan(0));
            Object.Destroy(wall);
            body.linearVelocity=Vector3.zero;

            // Any other threat uses this one call.
            Assert.That(watch.Strike(new HullHit(new V(4.6f,-.4f,3),-V.UnitX,1.5e6f)),Is.True);
            yield return Until(2);
            Debug.Log("Hull damage: longest frame with two dents "+(worst*1000).ToString("0")+" ms");

            // As many as she keeps, all rebuilt and placed together.
            for(int i=0;i<10;i++)Assert.That(watch.Strike(new HullHit(new V(i%2==0?4.6f:-4.6f,-.4f,-10.5f+i*2.6f),i%2==0?-V.UnitX:V.UnitX,1.5e6f)),Is.True);
            Assert.That(watch.Blows.Hits.Count,Is.EqualTo(HullBlows.Most));
            yield return Until(HullBlows.Most);
            Debug.Log("Hull damage: longest frame with "+HullBlows.Most+" dents "+(worst*1000).ToString("0")+" ms");

            // A new trial starts with a whole ship at once, and a dent still being worked on never appears.
            Assert.That(watch.Strike(new HullHit(new V(4.6f,-.4f,3),-V.UnitX,1.5e6f)),Is.True);
            yield return null;
            yield return null;
            typeof(SeaTrial).GetMethod("ResetTrial",Hidden).Invoke(trial,null);
            yield return null;
            yield return null;
            Assert.That(Scars(),Is.Zero,"old dents after a reset");
            Assert.That(Bent(),Is.Zero);
            yield return new WaitForSecondsRealtime(3);
            Assert.That(Scars(),Is.Zero,"a late dent after a reset");
            Assert.That(Bent(),Is.Zero);
        }
        [UnityTearDown]
        public IEnumerator Stop()
        {
            if(wall)Object.Destroy(wall);
            if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            yield return null;
            yield return null;
        }
    }
}
