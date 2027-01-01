#if !MINNOW_NO_TEST_MENU
using System.Collections;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The pelicans' raid in the real scene, in a test company hosted alone on Tin Minnow: they come when she sells, take fish, one gets a slap,
    // and then the sale goes through. Saves pictures when there is a screen. A person still has to judge how it looks and feels.
    public sealed class PelicanSmoke
    {
        static FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,BindingFlags.Instance|BindingFlags.NonPublic); // Private field of the running game.

        [UnityTest,Timeout(180000)]
        public IEnumerator PelicansComeBeforeTheSale()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string save=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            string folder=Path.Combine(Application.temporaryCachePath,"Pelicans"); // Where the pictures go.
            bool screen=SystemInfo.graphicsDeviceType!=GraphicsDeviceType.Null && !Application.isBatchMode;
            IEnumerator Picture(string name)
            {
                if(!screen)yield break;
                Directory.CreateDirectory(folder);
                ScreenCapture.CaptureScreenshot(Path.Combine(folder,name+".png"));
                yield return new WaitForSecondsRealtime(.3f);
            }
            try
            {
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=company.Book.Revision});
                yield return new WaitForSecondsRealtime(2);
                var watch=(Watch)Field("sim").GetValue(trial);
                Assert.That(watch.TestFill() && trial.PelicanDrill(),Is.True);
                company.Observe(new Frame(Harbor.Berth+V.UnitX*9,System.Numerics.Quaternion.Identity,V.Zero,V.Zero,V.Zero)); // As if she had been out.
                void Ask(PortAction action)=>trial.PortRequest(1,new PortOrder{Action=action,Revision=company.Book.Revision,Trip=company.Book.Generation,Lines=company.Book.Lines});
                Ask(PortAction.Tie);
                Assert.That(company.Book.Tied,Is.True);
                int before=watch.Fishing.Hold.Total;                  // Fish aboard.
                Ask(PortAction.Bell);
                Assert.That(watch.Raid.Here && company.Book.Stage==TripStage.Sailing,Is.True,"the pelicans come first");
                yield return new WaitForSecondsRealtime(2);
                yield return Picture("Coming");
                bool slapped=false,seen=false;int stolen=0;           // One got a slap. That one was drawn on deck. Fish they took.
                for(float end=Time.realtimeSinceStartup+70;watch.Raid.Busy && Time.realtimeSinceStartup<end;)
                {
                    for(int i=0;i<PelicanRaid.Most && !slapped;i++)
                    {
                        if(watch.Raid[i].Act!=PelicanAct.Grab || watch.Raid[i].Left<PelicanRaid.Grabbing*3/4)continue; // One that has just landed. The picture and the walk below take half a second, and it stays for two.
                        // Half a metre from it, on the side toward the open middle of the deck. The places lie over a metre apart, so no other bird is nearer.
                        V spot=watch.Raid[i].Spot,way=V.Normalize(new V(0,0,-2.2f)-spot); // spot: where it stands, deck metres. way: from there toward the middle.
                        float yaw=Mathf.Atan2(-way.X,-way.Z)*Mathf.Rad2Deg; // The way the player faces the bird, degrees.
                        var s=watch.Crew[0];s.Board(spot+way*.5f);s.Yaw=yaw;s.Pitch=55;watch.Crew[0]=s;
                        Field("yaw").SetValue(trial,yaw);Field("pitch").SetValue(trial,55f);
                        yield return new WaitForSecondsRealtime(.2f);
                        seen=false;foreach(var bird in ((BirdView)Field("birdView").GetValue(trial)).Seen)seen|=bird.Kind==BirdKind.BrownPelican && bird.Perched && bird.Id==(1<<30|i); // The raiders' numbers start at 1<<30.
                        yield return Picture("OnDeck");
                        if(watch.Raid.At(watch.Crew[0].Pos)!=i)continue; // It has left, after a long frame.
                        int nerve=watch.Raid[i].Nerve;                // Slaps it still takes. A theft leaves that alone.
                        trial.Use(1,ActionKey.Shoo);
                        slapped=watch.Raid[i].Nerve==nerve-1;
                        yield return new WaitForSecondsRealtime(.2f);
                        yield return Picture("Slap");
                    }
                    stolen=watch.Raid.Stolen;
                    yield return null;
                }
                Assert.That(slapped && seen,Is.True,"one stood on deck and was slapped");
                Assert.That(watch.Raid.Busy,Is.False,"it ends by itself");
                yield return new WaitForSecondsRealtime(1);
                Assert.That(company.Book.Stage,Is.EqualTo(TripStage.Settlement),"the sale goes through");
                Assert.That(stolen>0 && company.Book.Last.Deposited==before-stolen,Is.True,$"{stolen} of {before} stolen, {company.Book.Last.Deposited} paid for");
            }
            finally
            {
                trial.net.Shutdown();
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(save+suffix))File.Delete(save+suffix);
            }
        }
    }
}
#endif
