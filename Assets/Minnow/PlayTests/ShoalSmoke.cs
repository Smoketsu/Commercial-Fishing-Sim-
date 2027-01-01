using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // Runs the real boat onto the beach at Kettle and backs her off again, or has the launch tow her off.
    public sealed class ShoalSmoke
    {
        // Runs after a failure too, so an open host cannot make the next tests fail.
        [UnityTearDown]
        public IEnumerator CloseHost()
        {
            if(SeaTrial.Active)SeaTrial.Active.net.Shutdown();
            yield return new WaitForSeconds(.5f);
        }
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
            // Drift onto the beach slowly.
            body.position=new Vector3(112,trial.vessel.FloatHeight,-16);body.linearVelocity=Vector3.left*2.5f;
            bool touched=false;
            for(float t=0;t<12 && !touched;t+=Time.fixedDeltaTime)
            {
                yield return new WaitForFixedUpdate();
                touched=Shoals.Touches(trial.vessel.Pose,Soundings.Depth,out _);
            }
            Assert.That(touched,Is.True,"Touches the beach");
            Assert.That(trial.HardAground,Is.False,"A gentle touch does not hold her");
            float x=body.position.x; // Metres east when she touched.
            for(float t=0;t<25;t+=Time.fixedDeltaTime)
            {
                body.AddForce(Vector3.right*body.mass*.8f); // A little less than her own reverse.
                yield return new WaitForFixedUpdate();
            }
            Assert.That(body.position.x,Is.GreaterThan(x+5),"Backs off");
            Assert.That(Shoals.Touches(trial.vessel.Pose,Soundings.Depth,out _),Is.False,"Afloat again");
            // The test menu's button digs her in, and she stays.
            body.position=new Vector3(135,trial.vessel.FloatHeight,-16);body.rotation=Quaternion.Euler(0,270,0);
            body.linearVelocity=body.angularVelocity=Vector3.zero;
            yield return new WaitForSeconds(.5f);
            Assert.That(trial.Strand(),Is.True,"Beach ahead");
            var set=body.position;   // Where the button put her down, world metres.
            int down=0,looks=0;      // Physics steps with her keel on the bottom, and all steps looked at.
            yield return new WaitForSeconds(5);
            // A swell lifts her bow off the sand for a moment now and then, so one look is not enough. Look for ten seconds.
            for(float t=0;t<10;t+=Time.fixedDeltaTime)
            {
                yield return new WaitForFixedUpdate();
                looks++;if(Shoals.Touches(trial.vessel.Pose,Soundings.Depth,out _))down++;
                Assert.That(trial.HardAground,Is.True,"Hard aground");
                Assert.That(Vector2.Distance(new Vector2(body.position.x,body.position.z),new Vector2(set.x,set.z)),Is.LessThan(1),"Stays where she was put");
            }
            float under=Soundings.Depth(trial.vessel.Pose.World(Hydro.Sample(9))); // Depth under her bow, metres.
            Debug.Log($"Aground at {body.position}, {under:F2} m of water under the bow, keel on the bottom in {down} of {looks} steps");
            Assert.That(down,Is.GreaterThan(looks/2),"Lies on the bottom");
            Assert.That(body.linearVelocity.magnitude,Is.LessThan(.6f),"Lies still");
            Assert.That(Vector3.Dot(body.rotation*Vector3.up,Vector3.up),Is.GreaterThan(.85f),"Upright");
        }
        // Drives her ashore too fast to back off, calls the launch and rides the tow to deep water.
        [UnityTest,Timeout(240000)]
        public IEnumerator LaunchTowsHerOff()=>Rescue(Boat.TinMinnow,120);
        // A pull at her high bow rolled the Northbound over.
        [UnityTest,Timeout(240000)]
        public IEnumerator LaunchTowsNorthboundUpright()=>Rescue(Boat.Northbound,142);
        // east: metres east where she starts her run at the beach.
        static IEnumerator Rescue(Boat boat,float east)
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            if(boat==Boat.Northbound)trial.HostNorthboundTrial();else trial.HostTrial();
            yield return new WaitForSeconds(2);
            Assert.That(Deck.Boat,Is.EqualTo(boat));
            var body=trial.vessel.body; // The host's hull.
            Assert.That(trial.CallTow(),Is.False,"No tow while afloat");
            body.position=new Vector3(east,trial.vessel.FloatHeight,-16);body.rotation=Quaternion.Euler(0,270,0);
            body.linearVelocity=Vector3.left*6;body.angularVelocity=Vector3.zero;
            const float least=Shoals.Hard+.5f; // Her speed at the beach, m/s. Left to coast she came in at 2.9 to 3.2, by the swell, and did not always dig in.
            bool struck=false;                 // Her keel has met the bottom, which does the rest.
            for(float t=0;t<10 && !trial.HardAground;t+=Time.fixedDeltaTime)
            {
                yield return new WaitForFixedUpdate();
                struck|=Shoals.Touches(trial.vessel.Pose,Soundings.Depth,out _);
                var v=body.linearVelocity;    // Her velocity now, m/s. West is the beach.
                if(!struck && v.x>-least)body.linearVelocity=new Vector3(-least,v.y,v.z);
            }
            Assert.That(trial.HardAground,Is.True,"Dug in");
            Assert.That(trial.CallTow(),Is.True,"Launch called");
            var seen=TowStage.None;  // Furthest stage so far.
            bool drawn=false;        // The launch and the line were both on screen during the tow.
            float upright=1;         // The least her mast pointed up, 1 when level.
            for(float t=0;t<120;t+=Time.deltaTime)
            {
                yield return null;
                if(trial.TowNow==TowStage.None && seen==TowStage.Leaving)break;
                Assert.That(trial.TowNow,Is.GreaterThanOrEqualTo(seen),"Stages in order");
                seen=trial.TowNow;upright=Mathf.Min(upright,(body.rotation*Vector3.up).y);
                if(seen==TowStage.Towing)drawn|=trial.tug.gameObject.activeSelf && trial.hawser[0].gameObject.activeSelf;
                if(seen==TowStage.Leaving)Assert.That(Shoals.Touches(trial.vessel.Pose,Soundings.Depth,out _),Is.False,"Afloat again");
            }
            Assert.That(seen,Is.EqualTo(TowStage.Leaving),"Tow finished");
            Assert.That(drawn,Is.True,"Launch and line drawn");
            Assert.That(trial.HardAground,Is.False,"Free");
            Debug.Log($"{boat} leaned {Mathf.Acos(Mathf.Min(1,upright))*Mathf.Rad2Deg:F0} degrees at most");
            Assert.That(upright,Is.GreaterThan(.8f),"Stays upright");
        }
    }
}
