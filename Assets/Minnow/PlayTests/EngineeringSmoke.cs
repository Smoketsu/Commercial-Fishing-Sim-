using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    public class EngineeringSmoke
    {
        [UnityTest]
        public IEnumerator UnsavedSupply()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var app=SeaTrial.Active;app.HostTrial();
            for(int i=0;i<200 && app.Latest.Tick==0;i++)yield return null;
            Assert.IsTrue(app.StartPowerPractice());
            Assert.IsFalse(app.StartPowerPractice());
            for(int i=0;i<10;i++)yield return new WaitForFixedUpdate();
            yield return null;
            Assert.AreEqual(4,app.EngineeringState.Power.Used);
            Assert.IsTrue(app.EngineeringState.Brake);
            int count=0;
            foreach(Transform t in app.view.hull)if(t.name.StartsWith("Engineering "))count++;
            Assert.AreEqual(4,count);
            Assert.IsTrue(app.Drill(true));yield return new WaitForSeconds(.2f);
            Assert.Greater(app.Latest.Risk.Water.Total,0);
            Assert.IsTrue(app.ReturnDrill(ReturnKind.Sinking));yield return new WaitForSeconds(.2f);
            Assert.Zero(app.EngineeringState.Tick);
            app.net.Shutdown();yield return null;
        }
    }
}
