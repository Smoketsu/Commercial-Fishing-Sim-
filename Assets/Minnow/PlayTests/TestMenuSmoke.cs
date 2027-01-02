#if !MINNOW_NO_TEST_MENU
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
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
                Assert.That((string)Field("status").GetValue(trial),Is.EqualTo("Disconnected"),"leaving your own game is not a failed join");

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
        // Contract two is one of three offers. The one the captain picks is signed, and still there after the host reopens the company.
        [UnityTest]
        public IEnumerator CaptainSignsAnOffer()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            try
            {
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                Assert.That(company.TestDay(2,1),Is.True);
                yield return new WaitForSecondsRealtime(.5f);
                var offers=trial.Ledger.Offers(); // Worked out from the report, as a guest does.
                Assert.That(offers,Is.EqualTo(company.Book.Offers()));
                Assert.That(offers.Length,Is.EqualTo(3));
                PortOrder Sign(int offer)=>new PortOrder{Action=PortAction.Depart,Revision=company.Book.Revision,Seat=offer};
                trial.PortRequest(1,Sign(-1));
                Assert.That(company.Book.Stage,Is.EqualTo(TripStage.Cleared),"nothing is signed without a pick");
                Assert.That(company.Book.Equipped(offers[2]),Is.True,"rods are enough with so little money");
                trial.PortRequest(1,Sign(2));
                yield return new WaitForSecondsRealtime(1);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Sailing));
                Assert.That(trial.Ledger.Contract,Is.EqualTo(offers[2]));
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Replay));
                Assert.That(trial.Ledger.Contract,Is.EqualTo(offers[2]));
            }
            finally
            {
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }
        // A contract at Bell Bank takes the boat and its sharks there, and leaving the game puts Gull Inlet back.
        [UnityTest]
        public IEnumerator SailsToBellBank()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            void Place(System.Numerics.Vector3 at,Vector3 speed) // Moves the boat to a world point. speed: metres a second.
            {
                trial.vessel.body.linearVelocity=speed;trial.vessel.body.angularVelocity=Vector3.zero;
                trial.vessel.body.position=at.U()+Vector3.up*.8f;trial.vessel.body.rotation=Quaternion.identity;
            }
            try
            {
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                var company=(Payday)Field("company").GetValue(trial);
                // The desk depends on the company's random id, and about half of the Bell Bank jobs have sharks. Pick an id that has one
                // now, before anything is saved or sent, because the id of a saved company can't change.
                Assert.That(company.Book.Generation==0 && trial.Ledger==null,Is.True,"not saved or sent yet");
                System.Guid Number(int n)=>new System.Guid(n,7,9,1,2,3,4,5,6,7,8);
                var id=Number(0); // The company's id.
                bool Sharks()=>System.Array.Exists(Contracts.Offers(id,2,2,company.Book.Cash,x=>x==Installation.Net || x==Installation.LineKit),
                    c=>c.Region==RegionId.BellBank && c.Threat==ThreatKind.Sharks);
                for(int n=1;n<100 && !Sharks();n++)id=Number(n);
                typeof(Commercial).GetField("Id").SetValue(company.Book.Trade,id);
                yield return new WaitForSecondsRealtime(2);
                Assert.That(company.TestGear(Installation.Net,true) && company.TestGear(Installation.LineKit,true) && company.TestDay(2,1),Is.True);
                int offer=System.Array.FindIndex(company.Book.Offers(),c=>c.Region==RegionId.BellBank && c.Threat==ThreatKind.Sharks);
                Assert.That(offer,Is.Not.Negative,"the desk worked out above");
                Field("railChoice").SetValue(trial,RailKit.Longline); // An old pick, which signing must forget.
                yield return new WaitForSecondsRealtime(2); // The desk shows the job meanwhile, so the coast is being prepared.
                float before=Time.realtimeSinceStartup; // Seconds.
                trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=company.Book.Revision,Seat=offer});
                yield return null;yield return null;
                Debug.Log($"[BELL] departure took {Time.realtimeSinceStartup-before:0.00} s");
                yield return new WaitForSecondsRealtime(2);
                Assert.That(Region.Now.Id,Is.EqualTo(RegionId.BellBank));
                Assert.That(((Watch)Field("sim").GetValue(trial)).Fitted,Is.EqualTo(RailKit.Net),"the kit for herring");
                Assert.That(((Watch)Field("sim").GetValue(trial)).Threat.Kind,Is.EqualTo(ThreatKind.Sharks),"the sharks the crew signed for");
                var coast=GameObject.Find("Bell Bank");
                Assert.That(coast,Is.Not.Null,"her coast is there");
                var kit=Resources.Load<CoastSurfaces>(CoastSurfaces.Folder+RegionId.BellBank); // Her textures.
                int turf=BellFinish.Kinds.Length+System.Array.IndexOf(BellArt.Surfaces,BellArt.Turf); // Place of the grass in them.
                Assert.That(kit && kit.materials.Length==BellFinish.Kinds.Length+BellArt.Surfaces.Length &&
                    System.Array.Exists(coast.GetComponentsInChildren<MeshRenderer>(true),r=>r.sharedMaterial==kit.materials[turf]),Is.True,"painted. If not, generate Sea Trial again");
                Assert.That(trial.inlet.gameObject.activeSelf,Is.False,"Gull Inlet and its shore are gone");
                Assert.That(Vector3.Distance(trial.vessel.body.position,Harbor.Berth.U()),Is.LessThan(8),"afloat at the quay");
                Place(BellWater.P(1478,1020),Vector3.zero); // West lip, where Gull Inlet has nothing.
                yield return new WaitForSecondsRealtime(3);
                Assert.That(trial.vessel.body.position.y,Is.InRange(-1f,3f));
                Place(BellWater.Reef+new System.Numerics.Vector3(124,0,0),new Vector3(-5,0,0));
                yield return new WaitForSecondsRealtime(5);
                Assert.That(BellWater.Map.Clearance(trial.vessel.Pose.Origin),Is.GreaterThan(0),"stopped short of the reef");
                // The day runs out. Back in port the crew walks Gull Inlet's quay, although the contract is still Bell Bank's.
                Assert.That(company.TestTime(50,ref ((Watch)Field("sim").GetValue(trial)).Fishing),Is.True);
                yield return new WaitForSecondsRealtime(3);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Settlement));
                Assert.That(trial.Ledger.Contract.Region,Is.EqualTo(RegionId.BellBank));
                Assert.That(Region.Now.Id,Is.EqualTo(RegionId.GullInlet));
                Assert.That(trial.inlet.gameObject.activeSelf,Is.True);
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);
                Assert.That(Region.Now.Id,Is.EqualTo(RegionId.GullInlet));
                Assert.That(trial.inlet.gameObject.activeSelf,Is.True);
                Assert.That(GameObject.Find("Bell Bank"),Is.Null);
            }
            finally
            {
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }
        // The same for Needle Sound, where the contract also fits the longline to a boat that has both kits.
        [UnityTest]
        public IEnumerator SailsToNeedleSound()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            var bell=Region.Of(RegionId.BellBank); // Closed until the job is signed, so that every desk offers Needle Sound.
            try
            {
                bell.Open=false;
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                Assert.That(company.TestGear(Installation.LineKit,true) && company.TestGear(Installation.Net,true) && company.TestDay(3,1),Is.True);
                int offer=System.Array.FindIndex(company.Book.Offers(),c=>c.Region==RegionId.NeedleSound);
                Assert.That(offer,Is.Not.Negative,"a company with a longline is offered Needle Sound");
                trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=company.Book.Revision,Seat=offer});
                bell.Open=true;
                yield return new WaitForSecondsRealtime(2);
                Assert.That(Region.Now.Id,Is.EqualTo(RegionId.NeedleSound));
                var coast=GameObject.Find("Needle Sound");
                Assert.That(coast,Is.Not.Null,"her coast is there");
                Assert.That(coast.GetComponentsInChildren<MeshCollider>().Length,Is.EqualTo(NeedleSound.Map.Land.Length+NeedleSound.Map.Stacks.Length),"her walls stand");
                var scenery=coast.GetComponent<NeedleView>(); // May still be on its way, because this crew sailed the moment it could.
                for(float end=Time.realtimeSinceStartup+30;!scenery.Built && Time.realtimeSinceStartup<end;)yield return null;
                Assert.That(scenery.Built,Is.True,"her scenery followed");
                Assert.That(coast.GetComponentsInChildren<Light>().Length,Is.GreaterThan(5),"her quay is lit");
                var floods=GameObject.Find("Deck floods"); // Both deck lamps of the boat.
                Assert.That(floods,Is.Not.Null,"deck lights are on from the start");
                Assert.That(floods.GetComponentsInChildren<Light>(true),Has.Length.EqualTo(2).And.All.Matches<Light>(l=>l.isActiveAndEnabled),"and both lamps shine");
                Assert.That(((Watch)Field("sim").GetValue(trial)).Fitted,Is.EqualTo(RailKit.Longline));
                Assert.That(Vector3.Distance(trial.vessel.body.position,Harbor.Berth.U()),Is.LessThan(8),"afloat at the quay");
                var needle=NeedleSound.Map.Stacks[0];
                trial.vessel.body.rotation=Quaternion.identity;
                trial.vessel.body.position=(needle.Point-System.Numerics.Vector3.UnitZ*(needle.Radius+16)).U()+Vector3.up*.8f;
                trial.vessel.body.linearVelocity=new Vector3(0,0,5); // Straight at the first needle, metres a second.
                yield return new WaitForSecondsRealtime(5);
                Assert.That(NeedleSound.Map.Clearance(trial.vessel.Pose.Origin),Is.GreaterThan(0),"stopped short of the needle");
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);
                Assert.That(GameObject.Find("Needle Sound"),Is.Null);
                Region.Use(RegionId.NeedleSound);
                yield return null;yield return null;
                Assert.That(GameObject.Find("Needle Sound"),Is.SameAs(coast),"shown again, not built again");
            }
            finally
            {
                Region.Use(RegionId.GullInlet);
                bell.Open=true;
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }
        // The same for the White Shelf, which only the Northbound sails to. The other regions are closed for one signature, so that every desk offers it.
        [UnityTest]
        public IEnumerator SailsToWhiteShelf()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            if(!trial.view.northbound)Assert.Ignore("Generate the walkable Northbound first, then Sea Trial.");
            var kit=Resources.Load<CoastSurfaces>(CoastSurfaces.Folder+RegionId.WhiteShelf); // Her textures.
            Assert.That(kit && kit.scans && kit.materials.Length==WhiteShelfArt.Surfaces.Length+1,Is.True,"generate Sea Trial again");
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            var open=System.Array.ConvertAll(Region.All,r=>r.Open); // As the game has them.
            void Restore(){for(int i=0;i<open.Length;i++)Region.All[i].Open=open[i];}
            try
            {
                foreach(var r in Region.All)r.Open=r.Id==RegionId.WhiteShelf || r.Id==RegionId.GullInlet; // Few enough that every desk offers it.
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                Assert.That(company.TestGear(Installation.Northbound,true) && company.TestDay(5,1),Is.True);
                yield return new WaitForSecondsRealtime(.5f);
                int offer=System.Array.FindIndex(company.Book.Offers(),c=>c.Region==RegionId.WhiteShelf);
                Assert.That(offer,Is.Not.Negative,"a company with the Northbound is offered the White Shelf");
                trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=company.Book.Revision,Seat=offer});
                Restore();
                yield return new WaitForSecondsRealtime(4);
                Assert.That(Region.Now.Id,Is.EqualTo(RegionId.WhiteShelf));
                Assert.That(Deck.Boat,Is.EqualTo(Boat.Northbound));
                var coast=GameObject.Find("White Shelf");
                Assert.That(coast,Is.Not.Null,"her coast is there");
                Assert.That(coast.GetComponentsInChildren<Light>().Length,Is.EqualTo(4),"one light for each mast");
                var rock=kit.materials[WhiteShelfArt.Surfaces.Length];
                Assert.That(System.Array.Exists(coast.GetComponentsInChildren<MeshRenderer>(),r=>r.sharedMaterial==rock),Is.True,"scanned rock");
                Assert.That(rock.shader.name,Is.EqualTo("HDRP/LayeredLit"));
                foreach(string word in new[]{"_LAYER_MASK_VERTEX_COLOR_ADD","_DENSITY_MODE","_LAYER_MAPPING_PLANAR1","_DETAIL_MAP0"})
                    Assert.That(rock.IsKeywordEnabled(word),Is.True,word); // Snow by corner, its crisp edge, snow from above, and the grain.
                Assert.That(Vector3.Distance(trial.vessel.body.position,Harbor.Berth.U()),Is.LessThan(12),"afloat at the quay");
                var stack=WhiteShelf.Map.Stacks[0];
                trial.vessel.body.rotation=Quaternion.identity;trial.vessel.body.angularVelocity=Vector3.zero;
                trial.vessel.body.position=(stack.Point-System.Numerics.Vector3.UnitZ*(stack.Radius+30)).U()+Vector3.up*trial.vessel.FloatHeight;
                trial.vessel.body.linearVelocity=new Vector3(0,0,5); // Straight at the tallest rock, metres a second.
                yield return new WaitForSecondsRealtime(5);
                Assert.That(WhiteShelf.Map.Clearance(trial.vessel.Pose.Origin),Is.GreaterThan(0),"stopped short of the rock");
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);
                Assert.That(GameObject.Find("White Shelf"),Is.Null);
                Region.Use(RegionId.WhiteShelf);
                yield return null;yield return null;
                Assert.That(GameObject.Find("White Shelf"),Is.SameAs(coast),"shown again, not built again");
            }
            finally
            {
                Region.Use(RegionId.GullInlet);
                Restore();
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }
        // Starts Unity's profiler, or stops it and logs what the slowest recorded frame spent its time on. Editor only.
        static void Record(bool on)
        {
#if UNITY_EDITOR
            if(on)UnityEditorInternal.ProfilerDriver.ClearAllFrames();
            UnityEditorInternal.ProfilerDriver.profileEditor=false;UnityEditorInternal.ProfilerDriver.enabled=on;
            if(on)return;
            const float least=30; // Shorter work is left out, milliseconds.
            const int time=UnityEditor.Profiling.HierarchyFrameDataView.columnTotalTime;
            // thread: 0 is the main one. Null when that frame or thread was not recorded.
            UnityEditor.Profiling.HierarchyFrameDataView View(int frame,int thread)
            {
                var view=UnityEditorInternal.ProfilerDriver.GetHierarchyFrameDataView(frame,thread,
                    UnityEditor.Profiling.HierarchyFrameDataView.ViewModes.MergeSamplesWithTheSameName,time,false);
                if(view!=null && view.valid)return view;
                view?.Dispose();return null;
            }
            int slow=-1;float worst=0; // The slowest frame and its length, milliseconds.
            for(int i=UnityEditorInternal.ProfilerDriver.firstFrameIndex;i>=0 && i<=UnityEditorInternal.ProfilerDriver.lastFrameIndex;i++)
                using(var view=View(i,0))if(view!=null && view.frameTimeMs>worst){worst=view.frameTimeMs;slow=i;}
            var text=new System.Text.StringBuilder($"[SOUNDING] slowest frame {worst:0} ms");
            for(int thread=0;slow>=0;thread++)
                using(var view=View(slow,thread))
                {
                    if(view==null)break;
                    if(view.threadName!="Main Thread" && view.threadName!="Render Thread")continue; // Workers mostly wait.
                    text.Append("\n[SOUNDING] "+view.threadName);
                    // item: one entry of the profiler's tree. depth: how far to indent it.
                    void Walk(int item,int depth)
                    {
                        var inside=new List<int>();view.GetItemChildren(item,inside);
                        foreach(int part in inside)
                        {
                            float ms=view.GetItemColumnDataAsSingle(part,time);
                            if(ms<least)continue;
                            text.Append($"\n[SOUNDING] {new string(' ',2*depth)}{ms:0} ms {view.GetItemName(part)}");
                            Walk(part,depth+1);
                        }
                    }
                    Walk(view.GetRootItemID(),1);
                }
            Debug.Log(text);
#endif
        }
        // The same for The Sounding. The other regions are closed for one signature, so that every desk offers it.
        [UnityTest]
        public IEnumerator SailsToTheSounding()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            var open=System.Array.ConvertAll(Region.All,r=>r.Open); // Which regions were open before.
            float sight=Camera.main.farClipPlane;                    // How far the camera sees at home, metres.
            try
            {
                foreach(var r in Region.All)r.Open=r.Id==RegionId.TheSounding || r.Id==RegionId.GullInlet; // So every desk offers it.
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                Assert.That(company.TestGear(Installation.LineKit,true) && company.TestDay(6,1),Is.True);
                int offer=System.Array.FindIndex(company.Book.Offers(),c=>c.Region==RegionId.TheSounding);
                Assert.That(offer,Is.Not.Negative,"a company in contract six is offered The Sounding");
                float before=Time.realtimeSinceStartup; // Seconds.
                while(!SoundingView.Ready && Time.realtimeSinceStartup-before<30)yield return null; // The coast is built out of sight meanwhile.
                Assert.That(SoundingView.Ready,Is.True,"the coast is built before anybody sails");
                Debug.Log($"[SOUNDING] ready after {Time.realtimeSinceStartup-before:0.00} s");
                Record(true);yield return new WaitForSecondsRealtime(1);
                before=Time.realtimeSinceStartup;
                trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=company.Book.Revision,Seat=offer});
                float ordered=Time.realtimeSinceStartup;yield return null; // When the order was carried out, and after the next frame, seconds.
                float first=Time.realtimeSinceStartup;yield return null;
                Debug.Log($"[SOUNDING] departure took {Time.realtimeSinceStartup-before:0.00} s: order {ordered-before:0.00}, first frame {first-ordered:0.00}, second {Time.realtimeSinceStartup-first:0.00}");
                for(int i=0;i<5;i++)yield return null; // The profiler hands a frame over a little later.
                Record(false);
                yield return new WaitForSecondsRealtime(2);
                Assert.That(Region.Now.Id,Is.EqualTo(RegionId.TheSounding));
                var coast=GameObject.Find("The Sounding");
                Assert.That(coast,Is.Not.Null,"her coast is there");
                var kit=Resources.Load<CoastSurfaces>(CoastSurfaces.Folder+RegionId.TheSounding); // Her textures.
                Assert.That(kit && System.Array.Exists(coast.GetComponentsInChildren<MeshRenderer>(true),r=>r.sharedMaterial==kit.materials[0]),Is.True,"painted. If not, generate Sea Trial again");
                var models=coast.transform.Find("Scenery/Detailed models"); // The copy on show.
                Assert.That(models && models.gameObject.activeInHierarchy && SoundingView.Whole(models.gameObject),Is.True,"her detailed models are there. If not, generate Sea Trial again");
                Assert.That(Camera.main.farClipPlane,Is.EqualTo(SoundingView.Sight),"the mountains are in sight");
                Assert.That(Vector3.Distance(trial.vessel.body.position,Harbor.Berth.U()),Is.LessThan(8),"afloat at the dock");
                var arm=ChartedWater.P(560,420); // Open water beside the outer rock arm.
                trial.vessel.body.rotation=Quaternion.identity;
                trial.vessel.body.position=arm.U()+Vector3.up*.8f;
                trial.vessel.body.linearVelocity=new Vector3(0,0,5); // Straight at the rock, metres a second.
                yield return new WaitForSecondsRealtime(20);
                Assert.That(SoundingMap.Map.Clearance(trial.vessel.Pose.Origin),Is.GreaterThan(0),"stopped short of the rock");
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);
                Assert.That(GameObject.Find("The Sounding"),Is.Null);
                Assert.That(Camera.main.farClipPlane,Is.EqualTo(sight),"sees as far as before");
            }
            finally
            {
                Region.Use(RegionId.GullInlet);
                for(int i=0;i<open.Length;i++)Region.All[i].Open=open[i];
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }
        // Noio Bay is closed, so no crew can sign for it yet. This shows it at the dock instead: her ground, textures and water.
        [UnityTest]
        public IEnumerator ShowsNoioBay()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            try
            {
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                Assert.That(trial.net.IsHost,Is.True,"the test company is running");
                float before=Time.realtimeSinceStartup; // Seconds.
                Region.Use(RegionId.NoioBay);
                yield return null;yield return null;
                Debug.Log($"[NOIO] shown after {Time.realtimeSinceStartup-before:0.00} s");
                yield return new WaitForSecondsRealtime(2);
                var coast=GameObject.Find("Noio Bay");
                Assert.That(coast,Is.Not.Null,"her coast is there");
                var kit=Resources.Load<CoastSurfaces>(CoastSurfaces.Folder+RegionId.NoioBay); // Her textures.
                Assert.That(kit && kit.materials.Length==NoioLand.Surfaces.Length,Is.True,"generate Sea Trial again");
                foreach(var paint in kit.materials)
                    Assert.That(System.Array.Exists(coast.GetComponentsInChildren<MeshRenderer>(),r=>r.sharedMaterial==paint),Is.True,paint.name+" is in sight");
                Assert.That(coast.GetComponentsInChildren<MeshCollider>().Length,Is.EqualTo(NoioBay.Map.Land.Length),"her walls stand");
                float asked=SeaLook.Of(RegionId.NoioBay).Down; // How clear her water should be, metres.
                var water=Object.FindFirstObjectByType<UnityEngine.Rendering.HighDefinition.WaterSurface>();
                Assert.That(water.absorptionDistance,Is.EqualTo(asked).Within(.01f),"her water is clear");
                Region.Use(RegionId.GullInlet);
                yield return null;yield return null;
                Assert.That(GameObject.Find("Noio Bay"),Is.Null,"hidden again");
                Region.Use(RegionId.NoioBay);
                yield return null;yield return null;
                Assert.That(GameObject.Find("Noio Bay"),Is.SameAs(coast),"shown again, not built again");
                Region.Use(RegionId.GullInlet);
                yield return null;yield return null;
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);
            }
            finally
            {
                Region.Use(RegionId.GullInlet);
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }
        // Net fish iced in a test company must reach the books and be sold, in ordinary builds too.
        [UnityTest]
        public IEnumerator NetFishSellInTestCompany()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            void Place(System.Numerics.Vector3 at) // Moves the boat to a world point, stopped and level.
            {
                trial.vessel.body.linearVelocity=trial.vessel.body.angularVelocity=Vector3.zero;
                trial.vessel.body.position=at.U()+Vector3.up*.8f;trial.vessel.body.rotation=Quaternion.identity;
            }
            try
            {
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                PortOrder Order(PortAction action)=>new PortOrder{Action=action,Revision=company.Book.Revision,
                    Trip=company.Book.Generation,Lines=company.Book.Lines};
                Assert.That(company.TestGear(Installation.Net,true),Is.True);
                trial.PortRequest(1,Order(PortAction.Depart));
                yield return new WaitForSecondsRealtime(1);
                var watch=(Watch)Field("sim").GetValue(trial);
                Assert.That(watch.Fitted,Is.EqualTo(RailKit.Net));
                Place(Harbor.Berth+System.Numerics.Vector3.UnitX*100);
                yield return new WaitForSecondsRealtime(.5f);

                // Six herring of the usual size, put straight into the hands because working a real set takes minutes. An armful is four.
                var haul=(NetHaul)Field("haul").GetValue(trial);
                var fish=(List<NetHaul.Fish>)haul.All;
                void Stand(System.Numerics.Vector3 at){var s=watch.Crew[0];s.Board(at);watch.Crew[0]=s;} // Puts the player at a place on deck, metres.
                void Ice(int first,int count) // Puts this many herring from the hands into the tub in the ice chest. first: number of the first one.
                {
                    for(int i=first;i<first+count;i++)
                        fish.Add(new NetHaul.Fish{Group=1,Sample=i,Offset=i,Lot=1,Size=FishMark.Usual,Kind=MarketFish.Herring,At=Berth.Held,Seat=0,Air=watch.Fishing.Hold.Clock});
                    Stand(new System.Numerics.Vector3(-.8f,0,-.35f));watch.IceOpen=true; // Beside the ice chest.
                    trial.HandleHaul(1,HaulAct.Ice,trial.Latest.Epoch);
                    Assert.That(haul.Tub,Is.EqualTo(count),"herring in the tub");
                }
                void Pack(FishAction act)
                {
                    int revision=watch.Fishing.Hold.Revision; // Goes up with every step that the host accepts.
                    trial.HandleFish(1,act,-1,revision);
                    Assert.That(watch.Fishing.Hold.Revision,Is.GreaterThan(revision),act.ToString());
                }
                Ice(0,4);
                yield return new WaitForSecondsRealtime(.3f);
                Assert.That(haul.Boxes,Is.EqualTo(0),"a full box waits for the crew");
                Pack(FishAction.Ice);Pack(FishAction.Seal);Pack(FishAction.Carry);
                Stand(Deck.Pad(watch.Fishing.Hold.Pad));
                Pack(FishAction.Stow);
                yield return new WaitForSecondsRealtime(.3f);
                Assert.That(haul.Boxes,Is.EqualTo(1),"the box stands on its pad");
                Assert.That(company.HoldCount,Is.EqualTo(4),"and is in the company's books");
                Ice(4,2); // Stay in the tub. The sale takes them as they are.

                Place(Harbor.Berth);
                yield return new WaitForSecondsRealtime(4);
                trial.PortRequest(1,Order(PortAction.Tie));
                yield return new WaitForSecondsRealtime(1);
                Assert.That(company.Book.Tied,Is.True);
                Assert.That((haul.Tub,company.HoldCount),Is.EqualTo((2,4)),"the half box waits for the sale");
                trial.PortRequest(1,Order(PortAction.Bell));
                yield return new WaitForSecondsRealtime(.5f);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Settlement));
                Assert.That(trial.Ledger.Last.Deposited,Is.EqualTo(6));
                Assert.That(trial.Ledger.Last.Gross,Is.EqualTo(168)); // $112 for the full box, $56 for the half box.
            }
            finally
            {
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }
        // In the buyer's berth E still picks up a fish and ices, seals and lifts the box, before and after tying up. Presses real keys.
        [UnityTest]
        public IEnumerator BoxIsPackedInTheBerth()
        {
            if(Application.isBatchMode || SystemInfo.graphicsDeviceType==UnityEngine.Rendering.GraphicsDeviceType.Null)
                Assert.Ignore("E does what the prompt shows, and without a window no prompt is drawn.");
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            var board=InputSystem.AddDevice<Keyboard>();      // A pretend keyboard.
            // Lets it work while another window has the focus. Both are put back at the end.
            var settings=InputSystem.settings;
            var away=settings.backgroundBehavior;var editor=settings.editorInputBehaviorInPlayMode;
            settings.backgroundBehavior=InputSettings.BackgroundBehavior.IgnoreFocus;
            settings.editorInputBehaviorInPlayMode=InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            IEnumerator Tap(Key key) // Presses a key for a moment, then gives the host and the prompt time to follow.
            {
                InputSystem.QueueStateEvent(board,new KeyboardState(key));
                yield return new WaitForSecondsRealtime(.1f);
                InputSystem.QueueStateEvent(board,new KeyboardState());
                yield return new WaitForSecondsRealtime(.4f);
            }
            try
            {
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                PortOrder Order(PortAction action)=>new PortOrder{Action=action,Revision=company.Book.Revision,
                    Trip=company.Book.Generation,Lines=company.Book.Lines};
                trial.PortRequest(1,Order(PortAction.Depart));
                yield return new WaitForSecondsRealtime(1);
                var watch=(Watch)Field("sim").GetValue(trial);
                void Place(System.Numerics.Vector3 at) // Moves the boat to a world point, stopped and level.
                {
                    trial.vessel.body.linearVelocity=trial.vessel.body.angularVelocity=Vector3.zero;
                    trial.vessel.body.position=at.U()+Vector3.up*.8f;trial.vessel.body.rotation=Quaternion.identity;
                }
                Place(Harbor.Berth+System.Numerics.Vector3.UnitX*100); // The buyer only deals with a boat that has been out.
                yield return new WaitForSecondsRealtime(.5f);
                Assert.That((int)company.Book.Lines,Is.Not.EqualTo(0),"the company saw her leave");
                Place(Harbor.Berth);
                yield return new WaitForSecondsRealtime(4);
                Assert.That(Harbor.Inside(trial.Latest.Hull) && Harbor.Safe(trial.Latest.Hull,0),Is.True,"lies still in the berth");
                void Stand(System.Numerics.Vector3 at){var s=watch.Crew[0];s.Board(at);watch.Crew[0]=s;} // Puts the player at a place on deck, metres.
                var chest=new System.Numerics.Vector3(-.8f,0,-.35f); // Beside the ice chest.
                foreach(bool tied in new[]{false,true})
                {
                    string when=tied?" while tied up":" before tying up";
                    if(tied){trial.PortRequest(1,Order(PortAction.Tie));yield return new WaitForSecondsRealtime(1);}
                    Assert.That(company.Book.Tied,Is.EqualTo(tied));
                    Stand(chest);watch.IceOpen=true;
                    // A loose fish at their feet. It has no school, so it is taken away again and the tub is filled by hand.
                    watch.Fishing.A=new Rod{Fish=1,Phase=RodPhase.Loose,Point=chest+System.Numerics.Vector3.UnitY*.052f,Revision=watch.Fishing.A.Revision+1};
                    yield return new WaitForSecondsRealtime(.5f);
                    yield return Tap(Key.E);
                    Assert.That((watch.Fishing.A.Phase,watch.Fishing.A.Owner),Is.EqualTo((RodPhase.Held,1ul)),"picks the fish up"+when);
                    watch.Fishing.A=new Rod{Revision=watch.Fishing.A.Revision+1};
                    for(int i=0;i<4;i++)watch.Fishing.Hold.Land();
                    yield return new WaitForSecondsRealtime(.5f);
                    yield return Tap(Key.E);
                    Assert.That(watch.Fishing.Hold.Stage,Is.EqualTo(Pack.Iced),"ices it"+when);
                    yield return Tap(Key.E);
                    Assert.That(watch.Fishing.Hold.Stage,Is.EqualTo(Pack.Closed),"seals it"+when);
                    yield return Tap(Key.E);
                    Assert.That(watch.Fishing.Hold.Carrier,Is.EqualTo(1ul),"lifts it"+when);
                    Assert.That(watch.IceOpen,Is.True,"and never shuts the lid"+when);
                    Stand(Deck.Pad(watch.Fishing.Hold.Pad));
                    yield return new WaitForSecondsRealtime(.5f);
                    yield return Tap(Key.E);
                    Assert.That((int)watch.Fishing.Hold.Slots,Is.EqualTo(tied?2:1),"latches it"+when);
                }
            }
            finally
            {
                InputSystem.RemoveDevice(board);
                settings.backgroundBehavior=away;settings.editorInputBehaviorInPlayMode=editor;
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }
        // The Blue Heron in a company: she changes at the dock, sails, floats, and sells a latched crate.
        [UnityTest]
        public IEnumerator HeronSailsAndSellsInTestCompany()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            void Place(System.Numerics.Vector3 at) // Moves the boat to a world point, stopped and level.
            {
                trial.vessel.body.linearVelocity=trial.vessel.body.angularVelocity=Vector3.zero;
                trial.vessel.body.position=at.U()+Vector3.up*trial.vessel.FloatHeight;trial.vessel.body.rotation=Quaternion.identity;
            }
            try
            {
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                PortOrder Order(PortAction action)=>new PortOrder{Action=action,Revision=company.Book.Revision,
                    Trip=company.Book.Generation,Lines=company.Book.Lines};
                Assert.That(Deck.Big,Is.False);
                Assert.That(company.TestGear(Installation.Net,true) && company.TestGear(Installation.Heron,true),Is.True);
                yield return new WaitForSecondsRealtime(.5f);
                Assert.That(Deck.Big,Is.True,"she lies at the dock as soon as she is owned");
                trial.PortRequest(1,Order(PortAction.Depart));
                yield return new WaitForSecondsRealtime(1);
                var watch=(Watch)Field("sim").GetValue(trial);
                Assert.That(watch.Fitted,Is.EqualTo(RailKit.Drum),"Tin Minnow's net is not fitted to her");
                Place(Harbor.Berth+System.Numerics.Vector3.UnitX*100);
                yield return new WaitForSecondsRealtime(4);
                Assert.That(trial.vessel.body.position.y,Is.EqualTo(HeronHull.Float).Within(.4f),"floats at her own height");

                // One iced crate of four herring behind a shut gate, because working a real catch takes minutes.
                var racks=(List<FishLot>[])typeof(HeronShip).GetField("racks",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(watch.Ship);
                int clock=watch.Fishing.Hold.Clock; // Trip tick when they were caught and iced.
                var plant=watch.Ship.Plant;
                racks[1].Add(new FishLot{Id=1,School=1,Fish=15,Kind=StockKind.Herring,Air=clock,Ice=clock}); // 15 is fish 0 to 3.
                int cents=0; // What the four lots bring while fresh. Each is paid by its size, and those are larger when the day's school starts far out, which makes it a little more than $112 in most trips.
                for(int i=0;i<4;i++)cents+=FishMark.Pay(Prices.Of(MarketFish.Herring,Prices.Now),watch.Grounds.Groups[1].Size(i),0,3);
                plant.Count[1]=1;plant.Shut[1]=true;plant.Gate[1]=0;
                yield return new WaitForSecondsRealtime(.3f);
                Assert.That(company.HoldCount,Is.EqualTo(4),"the crate is in the company's books");

                Place(Harbor.Berth);
                yield return new WaitForSecondsRealtime(4);
                trial.PortRequest(1,Order(PortAction.Tie));
                yield return new WaitForSecondsRealtime(1);
                Assert.That(company.Book.Tied,Is.True);
                trial.PortRequest(1,Order(PortAction.Bell));
                yield return new WaitForSecondsRealtime(.5f);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Settlement));
                Assert.That(trial.Ledger.Last.Deposited,Is.EqualTo(4));
                Assert.That(trial.Ledger.Last.Gross,Is.EqualTo(Harbor.Price(cents,false)));
            }
            finally
            {
                foreach(string suffix in new[]{"",".lock",".new"})if(File.Exists(path+suffix))File.Delete(path+suffix);
            }
        }
        // The Northbound in a company: both big boats at the dock, her float height, and a latched basket of crab sold.
        [UnityTest]
        public IEnumerator NorthboundSailsAndSellsInTestCompany()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            if(!trial.view.northbound)Assert.Ignore("Generate the walkable Northbound first, then Sea Trial.");
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            void Place(System.Numerics.Vector3 at) // Moves the boat to a world point, stopped and level.
            {
                trial.vessel.body.linearVelocity=trial.vessel.body.angularVelocity=Vector3.zero;
                trial.vessel.body.position=at.U()+Vector3.up*trial.vessel.FloatHeight;trial.vessel.body.rotation=Quaternion.identity;
            }
            try
            {
                Field("slotName").SetValue(trial,slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                PortOrder Order(PortAction action,int seat=0)=>new PortOrder{Action=action,Revision=company.Book.Revision,
                    Trip=company.Book.Generation,Lines=company.Book.Lines,Seat=seat};
                Assert.That(company.TestGear(Installation.Heron,true) && company.TestGear(Installation.Northbound,true),Is.True);
                yield return new WaitForSecondsRealtime(.5f);
                Assert.That(Deck.Boat,Is.EqualTo(Boat.Northbound),"the newest boat lies at the dock");
                Assert.That(System.Numerics.Vector3.Distance(Fishery.Flat(trial.Latest.Hull.Origin),Quayside.Moored(Boat.Northbound)),Is.LessThan(.05f),"in her own place at the quay");
                // Loading her model can take longer than the wait above, and the quay is only drawn after the test has looked. Give it time to catch up.
                float asked=Time.realtimeSinceStartup;     // Seconds since the game started, when the wait for the gangway began.
                while(!GameObject.Find("Gangway • Northbound") && Time.realtimeSinceStartup<asked+15)yield return null; // Find skips hidden objects.
                Assert.That(GameObject.Find("Gangway • Northbound"),Is.Not.Null,"her gangway is out");
                trial.PortRequest(1,Order(PortAction.Rail,(int)RailKit.Drum));
                yield return new WaitForSecondsRealtime(.5f);
                Assert.That(Deck.Boat,Is.EqualTo(Boat.BlueHeron),"the captain can take the Blue Heron instead");
                // Closing the game in the middle of a trip forgets that pick, so the captain can make it again before the replay.
                IEnumerator Reopen()
                {
                    trial.PortRequest(1,Order(PortAction.Depart));
                    yield return new WaitForSecondsRealtime(1);
                    Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Sailing));
                    Assert.That(Deck.Boat,Is.EqualTo(Boat.BlueHeron),"the picked boat sails");
                    trial.net.Shutdown();
                    yield return new WaitForSecondsRealtime(1);
                    trial.HostTestSession();
                    yield return new WaitForSecondsRealtime(2);
                    company=(Payday)Field("company").GetValue(trial);
                    Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Replay));
                    Assert.That(Deck.Boat,Is.EqualTo(Boat.Northbound),"the pick is forgotten");
                }
                yield return Reopen();
                trial.PortRequest(1,Order(PortAction.Rail,(int)RailKit.Drum));
                yield return new WaitForSecondsRealtime(.5f);
                Assert.That(Deck.Boat,Is.EqualTo(Boat.BlueHeron),"picked again before the replay");
                yield return Reopen();
                trial.PortRequest(1,Order(PortAction.Depart));
                yield return new WaitForSecondsRealtime(1);
                var watch=(Watch)Field("sim").GetValue(trial);
                Assert.That(watch.Crab,Is.Not.Null);Assert.That(watch.Ship,Is.Null);
                Place(Harbor.Berth+System.Numerics.Vector3.UnitX*100);
                yield return new WaitForSecondsRealtime(5);
                Assert.That(trial.vessel.body.position.y,Is.EqualTo(NorthboundHull.Float).Within(.4f),"floats at her own height");

                // One latched basket, because working a real pot takes minutes.
                watch.Crab.Live[0]=new Basket{Place=BasketPlace.Well,Where=2,Count=80,Id=1,Latched=true,Clock=true,Air=watch.Fishing.Hold.Clock};
                yield return new WaitForSecondsRealtime(.3f);
                Assert.That(company.HoldCount,Is.EqualTo(80),"the basket is in the company's books");
                Place(Harbor.Berth);
                yield return new WaitForSecondsRealtime(4);
                trial.PortRequest(1,Order(PortAction.Tie));
                yield return new WaitForSecondsRealtime(1);
                Assert.That(company.Book.Tied,Is.True);
                trial.PortRequest(1,Order(PortAction.Bell));
                yield return new WaitForSecondsRealtime(.5f);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Settlement));
                Assert.That(trial.Ledger.Last.Gross,Is.EqualTo(2080)); // 1,600 crab at $1.30.

                // A game without her model refuses the company, as host and as guest.
                byte[] report=PortCodec.Report(company.Book); // What the host would send a guest.
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);
                trial.view.northbound=null;
                trial.HostTestSession();
                Assert.That(trial.net.IsListening,Is.False,"the host cannot open it");
                Assert.That((string)Field("status").GetValue(trial),Does.Contain("without her model"));
                Field("status").SetValue(trial,"Connected");
                trial.ReadBoard(report);
                Assert.That((string)Field("status").GetValue(trial),Does.Contain("without her model"));
                Assert.That(Deck.Boat,Is.EqualTo(Boat.TinMinnow));
            }
            finally
            {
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
