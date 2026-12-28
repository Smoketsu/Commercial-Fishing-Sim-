#if !MINNOW_NO_TEST_MENU
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using Minnow.Heron;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using V=System.Numerics.Vector3;
using Chore=Minnow.Heron.Job;

namespace Minnow
{
    // Pole fishing for skipjack in the real scene, hosted alone in a throwaway test company: signs for it in Noio Bay, throws bait and
    // swings fish aboard. Saves a picture of each step when there is a screen. A person still has to try the keys and the mouse.
    public sealed class PolesSmoke
    {
        const BindingFlags Hidden=BindingFlags.Instance|BindingFlags.NonPublic; // Private members of the running game.

        // The tutorial starts beside the fish in Noio Bay, and Gull Inlet is back behind the menu afterwards. Its steps are played in TutorialPoles, without Unity.
        [UnityTest,Timeout(120000)]
        public IEnumerator TeachesPolesInNoioBay()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            try
            {
                typeof(SeaTrial).GetMethod("HostTutorial",Hidden).Invoke(trial,new object[]{TutorialKind.Poles});
                yield return new WaitForSecondsRealtime(3);
                var lesson=(Tutorial)typeof(SeaTrial).GetField("tutorial",Hidden).GetValue(trial); // The one under way.
                Assert.That(Region.Now.Id==RegionId.NoioBay && Deck.Boat==Boat.BlueHeron,Is.True,"on the Blue Heron in Noio Bay");
                Assert.That(lesson?.Now?.Goal,Is.EqualTo("Turn on the spray"));
                Assert.That(NoioFish.At(trial.vessel.Pose.Origin),Is.EqualTo(PoleRig.Skipjack),"out where the skipjack are");
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(2);
                Assert.That(Region.Now.Id,Is.EqualTo(RegionId.GullInlet),"back in Gull Inlet");
            }
            finally
            {
                if(trial && trial.net.IsListening)trial.net.Shutdown();
                Region.Use(RegionId.GullInlet);
            }
            yield return new WaitForSecondsRealtime(1);
        }

        [UnityTest,Timeout(240000)]
        public IEnumerator SwingsSkipjackAboardInNoioBay()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            string folder=Path.Combine(Application.temporaryCachePath,"Poles");   // Where the pictures go.
            bool screen=SystemInfo.graphicsDeviceType!=GraphicsDeviceType.Null && !Application.isBatchMode;
            var open=System.Array.ConvertAll(Region.All,r=>r.Open); // Which regions were open before.
            var bay=Region.Of(RegionId.NoioBay);int from=bay.From;  // from: first contract that goes there, put back at the end.
            bool outside=false;                 // The camera stands off the starboard side.
            FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,Hidden);
            void Look(float yaw,float pitch)    // Turns the player's head, degrees. Pitch looks down.
            {
                Field("yaw").SetValue(trial,yaw);Field("pitch").SetValue(trial,pitch);
            }
            void Place(V at)                    // Moves the boat to a world point, stopped, level and pointing north.
            {
                trial.vessel.body.linearVelocity=trial.vessel.body.angularVelocity=Vector3.zero;
                trial.vessel.body.position=at.U()+Vector3.up*trial.vessel.FloatHeight;trial.vessel.body.rotation=Quaternion.identity;
            }
            void Frame(ScriptableRenderContext context,List<Camera> cameras) // After the game has placed its camera, before it draws.
            {
                if(!outside || !cameras.Contains(trial.eyes))return;
                Vector3 eye=trial.vessel.Pose.World(new V(12,3.2f,-6)).U(),at=trial.vessel.Pose.World(new V(3,1,-2.5f)).U();
                trial.eyes.transform.SetPositionAndRotation(eye,Quaternion.LookRotation(at-eye));
            }
            IEnumerator Picture(string name)
            {
                yield return new WaitForSecondsRealtime(.4f);
                if(!screen)yield break;
                yield return new WaitForEndOfFrame();
                var shot=ScreenCapture.CaptureScreenshotAsTexture();
                Directory.CreateDirectory(folder);
                File.WriteAllBytes(Path.Combine(folder,name+".png"),shot.EncodeToPNG());
                Object.Destroy(shot);
            }
            RenderPipelineManager.beginContextRendering+=Frame;
            try
            {
                foreach(var r in Region.All)r.Open=r.Id==RegionId.NoioBay || r.Id==RegionId.GullInlet; // So every desk offers it.
                bay.From=1;
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                Assert.That(company.TestGear(Installation.Heron,true) && company.TestDay(6,1),Is.True);
                int offer=System.Array.FindIndex(company.Book.Offers(),c=>c.Fish==MarketFish.Skipjack);
                Assert.That(offer,Is.Not.Negative,"the desk offers skipjack");
                yield return Picture("0 Desk with the job");
                trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=company.Book.Revision,Seat=offer});
                yield return new WaitForSecondsRealtime(3);
                Assert.That(Region.Now.Id==RegionId.NoioBay && Deck.Boat==Boat.BlueHeron,Is.True,"the Blue Heron sails in Noio Bay");
                var watch=(Watch)Field("sim").GetValue(trial);
                var rig=watch.Ship.Plant.Poles;
                Assert.That(rig,Is.Not.Null,"the poles are aboard");
                Assert.That(GameObject.Find("Poles"),Is.Not.Null,"and drawn");
                var schools=watch.Grounds.Groups;
                int school=System.Array.FindIndex(schools,s=>s.Species==PoleRig.Skipjack); // The first one, off the reef edge.
                int click=1000;                 // Number of the latest scripted press. Each needs a new one.
                bool Do(Chore job,bool other=false)=>watch.ShipRequest(1,++click,job,other,trial.vessel.Pose); // other: R instead of E.
                void Stand(System.Numerics.Vector2 spot) // Puts the player on deck. spot: model metres, as in PoleRig.Rail.
                {
                    var feet=new V(spot.X,0,spot.Y-HeronHull.Mid);feet.Y=Deck.Floor(feet);watch.Crew[0].Board(feet);
                }

                Place(schools[school].Center-new V(64,0,64)); // They are to the northeast, clear of the low sun and the wheelhouse.
                Stand(PoleRig.Rail[2]);Look(45,2);
                yield return new WaitForSecondsRealtime(3);
                yield return Picture("1 Birds over skipjack, 90 m off");

                typeof(PoleRig).GetProperty("Bait").SetValue(rig,PoleRig.Tank); // Two hauls of the net, which would take minutes.
                Stand(PoleRig.Well);Look(265,70);
                yield return new WaitForSecondsRealtime(1);
                yield return Picture("2 Bait well");
                if(!rig.Spray)Do(Chore.Spray,true); // A deckhand may have been first.
                Assert.That(rig.Spray,Is.True,"the spray runs");

                var pole=rig.Poles[2]; // Its fish miss the hatch, so they stay on deck for the picture.
                float slowest=0,time=0;int frames=0; // Longest frame, all of them together, seconds, and how many. While fishing only.
                bool bitten=false,flown=false,landed=false;               // Which of the pictures there are already.
                for(int round=0;round<3 && !(landed && pole.Landed>=3);round++)
                {
                    Place(schools[school].Center-V.UnitX*10);             // On her starboard side.
                    Stand(PoleRig.Well);Look(265,58);
                    yield return new WaitForSecondsRealtime(2);
                    for(int scoop=0;scoop<3;scoop++)
                    {
                        Do(Chore.Chum);
                        yield return new WaitForSecondsRealtime(1);
                    }
                    Assert.That(rig.School==school && rig.Frenzy>.5f,Is.True,$"the school feeds. In reach {rig.School}, frenzy {rig.Frenzy:F2}, {watch.Ship.Plant.Knots:F1} knots");
                    Stand(PoleRig.Rail[2]);Look(90,30);
                    Assert.That(Do(Chore.TakePole),Is.True,"takes a pole");
                    if(round==0){outside=true;yield return Picture("5 From the side");outside=false;} // While they feed.
                    float pitch=30,since=0;     // Degrees below level, and seconds since the bite, until the fish is on deck.
                    for(float end=Time.realtimeSinceStartup+20;Time.realtimeSinceStartup<end;)
                    {
                        since=pole.Phase==PolePhase.Bite || pole.Phase==PolePhase.Fly?since+Time.deltaTime:0;
                        pitch=since>.3f?Mathf.Max(-20,pitch-250*Time.deltaTime):Mathf.Min(30,pitch+200*Time.deltaTime);
                        Look(90,pitch);
                        string name=!bitten && since>.1f?"3 Bite":!flown && pole.Phase==PolePhase.Fly && pole.Timer<20?"4 Fish in the air":null;
                        yield return screen?new WaitForEndOfFrame():null; // Without a screen no frame ever ends.
                        if(name==null){frames++;time+=Time.unscaledDeltaTime;slowest=Mathf.Max(slowest,Time.unscaledDeltaTime);continue;}
                        if(name[0]=='3')bitten=true;else flown=true;
                        if(!screen)continue;
                        var shot=ScreenCapture.CaptureScreenshotAsTexture(); // At once, both are over within a second.
                        Directory.CreateDirectory(folder);
                        File.WriteAllBytes(Path.Combine(folder,name+".png"),shot.EncodeToPNG());
                        Object.Destroy(shot);
                    }
                    if(!landed && pole.Landed>0)
                    {
                        landed=true;
                        Look(265,35);yield return Picture("6 Skipjack on deck");
                    }
                    if(rig.Held(0)>=0)Do(Chore.HangPole);
                }
                Debug.Log($"[POLES] {pole.Landed} landed, {pole.Lost} lost, {rig.Bait} scoops left. {frames} frames, {time/Mathf.Max(1,frames)*1000:F1} ms on average, {slowest*1000:F0} ms at most. Pictures: {folder}");
                Assert.That(pole.Landed,Is.GreaterThan(0),"a skipjack swung aboard");
                Assert.That(watch.Ship.Trawl.Loose.Count,Is.GreaterThan(0),"and lies on deck");
            }
            finally
            {
                RenderPipelineManager.beginContextRendering-=Frame;
                if(trial && trial.net.IsListening)trial.net.Shutdown();
                Region.Use(RegionId.GullInlet);bay.From=from;
                for(int i=0;i<open.Length;i++)Region.All[i].Open=open[i];
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
            yield return new WaitForSecondsRealtime(1);
        }
    }
}
#endif
