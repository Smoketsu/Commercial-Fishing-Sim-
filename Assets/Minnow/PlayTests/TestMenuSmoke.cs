#if !MINNOW_NO_TEST_MENU
using System.Collections;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // The test menu in the real scene, hosted alone. Presses no buttons: a person still has to try those.
    public sealed class TestMenuSmoke
    {
        // Private field of the running game, by name.
        static FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,BindingFlags.Instance|BindingFlags.NonPublic);

        [UnityTest]
        public IEnumerator HostTestsAloneWithoutTouchingRealSaves()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name, used by both kinds.
            string Save(string folder)=>Path.Combine(Application.persistentDataPath,folder,"company-"+slot+".bin");
#if MINNOW_COMMERCIAL
            string real=Save("Payday-Commercial");
#else
            string real=Save("Payday");
#endif
            string test=Save("Payday-Test");
            var menu=trial.GetComponent<SeaTrial.TestMenu>();
            Assert.That(menu,Is.Not.Null);
            try
            {
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                Assert.That(trial.net.IsHost && menu.Allowed && menu.Marked,Is.True);
                Assert.That((int)trial.net.NetworkConfig.ProtocolVersion,Is.EqualTo(SeaTrial.TestProtocol));
                var company=(Payday)Field("company").GetValue(trial);
                Assert.That(company.TestMoney(1000,0) && company.TestGear(Installation.LineKit,true) && company.TestDay(2,3),Is.True);
                trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=company.Book.Revision});
                yield return new WaitForSecondsRealtime(1);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Sailing),"one player may depart");
                Assert.That(trial.Ledger.Last.Day,Is.EqualTo(3));
                var watch=(Watch)Field("sim").GetValue(trial);
                Assert.That(watch.Fitted,Is.EqualTo(RailKit.Longline));
                Assert.That(trial.view.hull.Find("Port longline kit"),Is.Not.Null);
                Assert.That(watch.TestFill() && company.TestTime(3000,ref watch.Fishing),Is.True);
                Assert.That(trial.Drill(true),Is.True,"leaks work in a test company");
                yield return new WaitForSecondsRealtime(1);
                Assert.That(trial.Latest.DayClock,Is.InRange(1,3000));
                Assert.That(trial.Latest.Fishing.Hold.Slots,Is.EqualTo(6));
                Assert.That(trial.Latest.Risk.Water.Total,Is.GreaterThan(0));
                Assert.That(File.Exists(test),Is.True);
                Assert.That(File.Exists(real),Is.False);
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);

                // The same slot name in an ordinary company is a different, untouched company.
                trial.HostCompany(slot);
                yield return new WaitForSecondsRealtime(2);
                Assert.That(trial.net.IsHost,Is.True);
                Assert.That(menu.Allowed || menu.Marked || trial.Ledger.Testing,Is.False);
                Assert.That(trial.Ledger.Cash,Is.EqualTo(200));
                Assert.That((int)trial.net.NetworkConfig.ProtocolVersion,Is.EqualTo(SeaTrial.Protocol));
                Assert.That(trial.Drill(true),Is.False,"no drills in an ordinary company");
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);

                // A test save copied over an ordinary slot must be refused and left alone.
                Directory.CreateDirectory(Path.GetDirectoryName(real));
                File.Copy(test,real,true);
                var before=File.ReadAllBytes(real);
                trial.HostCompany(slot);
                yield return new WaitForSecondsRealtime(1);
                Assert.That(trial.net.IsListening,Is.False);
                Assert.That(File.ReadAllBytes(real),Is.EqualTo(before));
            }
            finally
            {
                foreach(string path in new[]{real,test})
                    foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }
        [UnityTearDown]
        public IEnumerator Stop()
        {
            if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            yield return null;
            yield return null;
        }
    }
}
#endif
