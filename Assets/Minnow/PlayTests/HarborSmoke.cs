#if !MINNOW_NO_TEST_MENU
using System.Collections;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The harbor between trips in the real scene, hosted alone in a throwaway test company.
    // Saves a picture from each stop when there is a screen. A person still has to try the keys.
    public sealed class HarborSmoke
    {
        const BindingFlags Hidden=BindingFlags.Instance|BindingFlags.NonPublic; // Private members of the running game.

        [UnityTest,Timeout(120000)]
        public IEnumerator WalkLookAndChangeBoats()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            string folder=Path.Combine(Application.temporaryCachePath,"Harbor");  // Where the pictures go.
            bool screen=SystemInfo.graphicsDeviceType!=UnityEngine.Rendering.GraphicsDeviceType.Null && !Application.isBatchMode;
            object Read(string name)=>typeof(SeaTrial).GetField(name,Hidden).GetValue(trial);
            void Look(float yaw,float pitch) // Turns the player's head, degrees.
            {
                typeof(SeaTrial).GetField("yaw",Hidden).SetValue(trial,yaw);
                typeof(SeaTrial).GetField("pitch",Hidden).SetValue(trial,pitch);
            }
            void Open(Stop stop)=>typeof(SeaTrial).GetMethod("OpenDesk",Hidden).Invoke(trial,new object[]{stop});
            IEnumerator Picture(string name)
            {
                yield return new WaitForSecondsRealtime(.6f);
                if(!screen)yield break;
                yield return new WaitForEndOfFrame();
                var shot=ScreenCapture.CaptureScreenshotAsTexture();
                Directory.CreateDirectory(folder);
                File.WriteAllBytes(Path.Combine(folder,name+".png"),shot.EncodeToPNG());
                Object.Destroy(shot);
            }
            bool Shown(string name) // Whether a part of the harbor model is on screen.
            {
                foreach(var t in Object.FindObjectsByType<Transform>(FindObjectsInactive.Include,FindObjectsSortMode.None))
                    if(t.name==name)return t.gameObject.activeInHierarchy;
                Assert.Fail("No "+name+". Generate the scene again.");return false;
            }
            try
            {
                typeof(SeaTrial).GetField("slotName",Hidden).SetValue(trial,slot);
                float hosted=Time.realtimeSinceStartup;    // Seconds since the game started, when hosting began.
                int drawn=Time.frameCount;                 // Frames drawn by then.
                trial.HostTestSession();
                // The first frames after loading can take a second or more each, and the quay is drawn only at the end of a frame.
                while((trial.Latest.A.Mode!=Mode.Ashore || !Shown("Gangway • Tin Minnow") || Shown("Gangway • Blue Heron")) && Time.realtimeSinceStartup<hosted+10)yield return null;
                Debug.Log($"Harbor ready {Time.realtimeSinceStartup-hosted:F2} s and {Time.frameCount-drawn} frames after hosting"); // Shows a slower start, which the wait would hide.
                var company=(Payday)Read("company");var watch=(Watch)Read("sim");
                Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Ashore));
                Assert.That(trial.Latest.A.Pos.Y,Is.EqualTo(.8f).Within(.02f),"stands on Tin Minnow's deck");
                Assert.That(Shown("Gangway • Tin Minnow") && Shown("Gangway • Display") && !Shown("Gangway • Blue Heron"),Is.True);
                Assert.That(Deck.Big,Is.False,"a Heron on display is not the crew's boat");
                var model=GameObject.Find("Heron motion"); // Her drawn model. Find skips hidden objects.
                Assert.That(model && Vector3.Distance(model.transform.position,Quayside.Display.Origin.U())<.01f,Is.True,"drawn where people walk, not on Tin Minnow");
                Assert.That(Quaternion.Angle(model.transform.rotation,Quayside.Display.Rotation.U()),Is.LessThan(.1f),"points south");
                yield return Picture("0 Desk on arrival");
                Open(Stop.None);
                Look(180,5);yield return Picture("1 Gangway from the deck");
                foreach(var stop in Quayside.Stops)
                {
                    Quayside.Place(ref watch.Crew[0],stop.point);
                    Look(stop.kind==Stop.Gear?0:270,5);
                    yield return Picture("2 "+stop.name);
                    Assert.That(V.Distance(trial.Latest.A.Pos,stop.point),Is.LessThan(.01f),"stands still at "+stop.name);
                    Open(stop.kind);yield return Picture("3 "+stop.name+" open");Open(Stop.None);
                }
                // Each kit on Tin Minnow's rail, only for looking.
                foreach(var kit in new[]{RailKit.Net,RailKit.Longline,RailKit.None})
                {
                    typeof(SeaTrial).GetField("tryKit",Hidden).SetValue(trial,kit);
                    Quayside.Place(ref watch.Crew[0],Harbor.Berth+new V(-9.5f,Quayside.Landing,-9.5f));
                    Look(0,15);yield return Picture("3 Rail with "+kit);
                    Transform net=trial.view.hull.Find("Port net station"),line=trial.view.hull.Find("Port longline kit");
                    Assert.That(net && net.gameObject.activeSelf,Is.EqualTo(kit==RailKit.Net));
                    Assert.That(line && line.gameObject.activeSelf,Is.EqualTo(kit==RailKit.Longline));
                }
                Assert.That(company.Book.Trade.Orders.Count,Is.Zero,"looking buys nothing");
                // Aboard the Blue Heron on display, and down into her hold.
                Quayside.Place(ref watch.Crew[0],Harbor.Berth+new V(-14,Quayside.Top,-15));
                Look(180,0);yield return Picture("3 Blue Heron on display");
                Quayside.Place(ref watch.Crew[0],Quayside.Display.World(new V(1.7f,0,-5.5f)));
                Look(180,10);yield return Picture("3 Aboard her");
                trial.Use(1,ActionKey.Use);
                yield return Picture("3 In her hold");
                Assert.That(Quayside.Below(trial.Latest.A.Pos,trial.Latest.Hull,true),Is.True);
                Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Ashore));

                // Swim, then ask to be put back.
                Quayside.Place(ref watch.Crew[0],Harbor.Berth+new V(2,.5f,-6));
                yield return new WaitForSecondsRealtime(1.5f);
                Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Swim));
                yield return Picture("4 In the water");
                trial.Use(1,ActionKey.Respawn);
                yield return new WaitForSecondsRealtime(.2f);
                Assert.That(V.Distance(trial.Latest.A.Pos,Quayside.Head),Is.LessThan(.01f));

                // The Blue Heron takes the berth. Someone on the old deck is put on the quay.
                Quayside.Place(ref watch.Crew[0],Quayside.Moored(Boat.TinMinnow)+V.UnitY*.8f);
                yield return new WaitForSecondsRealtime(.2f);
                Assert.That(Quayside.Ashore(trial.Latest.A.Pos),Is.False,"seen on Tin Minnow's deck before the change");
                Assert.That(company.TestGear(Installation.Heron,true),Is.True);
                // Loading her model can hold up a busy PC for a while, so give the view time to catch up.
                float start=Time.realtimeSinceStartup;
                while(Time.realtimeSinceStartup<start+1 || !Shown("Gangway • Blue Heron") && Time.realtimeSinceStartup<start+15)
                {
                    // Nobody may ever see the crew already moved while the old boat is still at the quay.
                    if(Quayside.Ashore(trial.Latest.A.Pos))
                        Assert.That(V.Distance(Fishery.Flat(trial.Latest.Hull.Origin),Quayside.Moored(Boat.BlueHeron)),Is.LessThan(.05f),"boat and crew move together");
                    yield return null;
                }
                Assert.That(Deck.Big,Is.True);
                Assert.That(V.Distance(Fishery.Flat(trial.Latest.Hull.Origin),Quayside.Moored(Boat.BlueHeron)),Is.LessThan(.05f));
                Assert.That(Quayside.Ashore(trial.Latest.A.Pos),Is.True);
                Assert.That(Shown("Gangway • Blue Heron") && !Shown("Gangway • Tin Minnow") && !Shown("Gangway • Display"),Is.True);
                Quayside.Place(ref watch.Crew[0],Harbor.Berth+new V(-12.4f,Quayside.Top,-12));
                Look(45,0);yield return Picture("5 Blue Heron at the quay");
                Quayside.Place(ref watch.Crew[0],Harbor.Berth+new V(-5.12f,Quayside.Landing,-10.1f));
                Look(0,5);yield return Picture("6 Steps over her stern");
                Quayside.Place(ref watch.Crew[0],trial.Latest.Hull.World(new V(2.57f,0,-1.35f)));
                Look(180,5);yield return Picture("7 Her deck");
                Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Ashore));

                // Leaving brings everyone aboard in the open berth, as before.
                trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=company.Book.Revision});
                yield return new WaitForSecondsRealtime(1);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Sailing));
                Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Deck));
                Assert.That(Harbor.Inside(trial.Latest.Hull),Is.True);
                Assert.That(Shown("Gangway • Blue Heron"),Is.False);
                yield return Picture("8 At sea");
                if(screen)Debug.Log("Harbor pictures in "+folder);
            }
            finally
            {
                trial.net.Shutdown();
                foreach(string suffix in new[]{"",".lock",".new"})File.Delete(path+suffix);
            }
        }
    }
}
#endif
