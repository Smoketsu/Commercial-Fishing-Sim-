using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // Runs the real boat onto the beach at Kettle and backs her off again.
    public sealed class ShoalSmoke
    {
        [UnityTest]
        public IEnumerator GroundsAndBacksOff()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTrial();
            yield return new WaitForSeconds(2);
            var body=trial.vessel.body; // The host's hull.
            // Off the east side of Kettle with the bow to the beach.
            body.position=new Vector3(135,trial.vessel.FloatHeight,-16);body.rotation=Quaternion.Euler(0,270,0);
            body.linearVelocity=body.angularVelocity=Vector3.zero;
            yield return new WaitForSeconds(.5f);
            Assert.That(Shoals.Touches(trial.vessel.Pose,Soundings.Depth,out _),Is.False,"Afloat 35 m off");
            Assert.That(trial.Strand(),Is.True,"Beach ahead");
            yield return new WaitForSeconds(3);
            Assert.That(Shoals.Touches(trial.vessel.Pose,Soundings.Depth,out _),Is.True,"Aground");
            Assert.That(body.linearVelocity.magnitude,Is.LessThan(.6f),"Lies still");
            Assert.That(Vector3.Dot(body.rotation*Vector3.up,Vector3.up),Is.GreaterThan(.85f),"Upright");
            float x=body.position.x; // Metres east while aground.
            for(float t=0;t<25;t+=Time.fixedDeltaTime)
            {
                body.AddForce(Vector3.right*body.mass*.8f); // A little less than her own reverse.
                yield return new WaitForFixedUpdate();
            }
            Assert.That(body.position.x,Is.GreaterThan(x+5),"Backs off");
            trial.net.Shutdown();
            yield return new WaitForSeconds(.5f);
        }
    }
}
