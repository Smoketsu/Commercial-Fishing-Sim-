#if DEVELOPMENT_BUILD
using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    // Two scripted players for a company trip, one per game window, over a real connection on this PC.
    // Tools/CrewTrial/pair.py starts both windows and compares what they report. Docs/CrewTests.md explains it.
    // It exists only in development builds, and does nothing unless the game was started with -crewSeat.
    // Going overboard, fishing and every order go through the same input and requests as a real player. The one shortcut
    // is TestPlace, which moves the boat. It runs in the host's own window, and nothing a guest sends can call it.
    public sealed partial class SeaTrial
    {
        TestCrew testCrew;              // This window's script. Null in normal play.
        bool testHost;                  // This window is the host. The others are guests.
        string testSeat;                // Host, Guest, or Guest2 to Guest5 for the extra players of a larger crew.
        int testSize=2;                 // Players in the crew, 2 to 6. Only the campaign case takes more than two.
        string testCase,testDir;        // Which case to play, and the folder for this window's report.
        float testNextOrder;            // Earliest time to press a pier button again.

        // Measured by the host, once per physics step (50 a second). Ticks are the host's step numbers, 0 = not yet.
        bool testFishing;               // Keep the boat beside the school until the guest has cast.
        bool testAboard;                // The guest was aboard at the previous step.
        bool testHeld;                  // The guest was holding a fish at the last step it was aboard.
        int testLeftAt,testBackAt;      // When the guest dropped out at sea, and when it was back.
        int testEndAt;                  // When the day ended.

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void OpenCrewTest()
        {
            if(!Application.isEditor && Active && TakeOption(Environment.GetCommandLineArgs(),"-crewSeat")!=null)
                Active.StartCoroutine(Active.RunCrewTest());
        }

        // Replaces the keyboard, once per physics step. seq: input number.
        Command TestInput(int seq)
        {
            if(testHost)TestWatch();
            if(testHelm!=null && testHost)
            {
                testHelm.Step(vessel.Pose,sim.Bottom,ref sim.Throttle,ref sim.Rudder);
                return new Command{Seq=seq,Yaw=yaw=0,Pitch=pitch=5}; // Look ahead.
            }
            var self=latest.Get(Me); // This player, as last received.
            if(testCase=="harbor" && latest.DayClock<0)return TestStroll(seq);
            if(self.Id==0 || latest.DayClock<=0)return new Command{Seq=seq,Yaw=yaw,Pitch=pitch};
            var cmd=testCrew.Step(seq,self,latest.Fishing,latest.Hull,latest.Cargo,latest.Ice!=0);
            yaw=cmd.Yaw;pitch=cmd.Pitch;
            if(testCrew.OpenIce)local.UseRpc(ActionKey.OpenIce);
            if(testCrew.Act is FishAction act)local.FishRpc(act,testCrew.ActRail,testCrew.ActRevision);
            return cmd;
        }
        void TestWatch()
        {
            if(company.Book.Stage!=TripStage.Sailing)
            {
                if(testAboard || testLeftAt!=0){if(testEndAt==0)testEndAt=tick;}
                return;
            }
            var guest=sim.Crew[1]; // The guest's seat. Empty while it is away.
            bool aboard=guest.Id!=0;
            if(testAboard && !aboard)testLeftAt=tick;
            if(!testAboard && aboard && testLeftAt!=0)testBackAt=tick;
            testAboard=aboard;
            if(aboard){testHeld=TestCrew.Holding(guest.Id,sim.Fishing);}
            var rod=sim.Fishing.At(TestCrew.Rail); // The rod the guest fishes with.
            if(testFishing && aboard && rod.Owner==guest.Id && !rod.Fishing && !rod.Handling &&
                Fishery.Outward(guest,TestCrew.Rail) &&
                Inlet.Range(Fishery.CastPoint(guest,TestCrew.Rail,vessel.Pose),sim.Grounds.Groups[1].Center)>2)
                TestPlace(TestCrew.Beside(sim.Grounds));
        }
        // Moves the boat to a point on the water, stopped and pointing north. Host window only.
        void TestPlace(System.Numerics.Vector3 at)
        {
            vessel.body.linearVelocity=vessel.body.angularVelocity=Vector3.zero;
            vessel.body.position=at.U()+Vector3.up*.8f;
            vessel.body.rotation=Quaternion.identity;
            sim.Throttle=sim.Rudder=0;
            Physics.SyncTransforms();previous=vessel.Pose;
        }

        // The seats of every guest in this crew, which are also the names of their report folders.
        string[] TestGuests=>Enumerable.Range(1,testSize-1).Select(n=>n==1?"Guest":"Guest"+n).ToArray();
        void TestNote(string name,object value)
        {
            Debug.Log($"[CrewTest] {name}={value}");
            File.AppendAllText(Path.Combine(testDir,"report.txt"),$"{name}={value}\n");
        }
        void EndTest(string result)
        {
            TestNote("result",result);
            // The save was made for this run only. Keep it with the report, not among the player's companies.
            if(testHost && Directory.Exists(Application.persistentDataPath))
                foreach(string file in Directory.GetFiles(Application.persistentDataPath,"company-"+slotName+".bin*",SearchOption.AllDirectories))
                    File.Move(file,Path.Combine(testDir,Path.GetFileName(file)));
            Application.Quit(result=="complete"?0:2);
        }
        // Waits for something. If it takes too long the test ends there. what: words for the report.
        IEnumerator Until(Func<bool> done,string what,float seconds=120)
        {
            float limit=Time.realtimeSinceStartup+seconds;
            while(!done())
            {
                if(!running || Time.realtimeSinceStartup>limit)
                {
                    EndTest($"failed: {what} ({status})");
                    while(true)yield return null; // Nothing more happens while the game closes.
                }
                yield return null;
            }
        }
        // Presses a pier or mooring button once a second until it has worked, as a person would.
        IEnumerator TestOrder(PortAction action,Func<bool> done)
        {
            return Until(()=>{
                if(done())return true;
                if(Time.realtimeSinceStartup>=testNextOrder){testNextOrder=Time.realtimeSinceStartup+1;Request(action);}
                return false;
            },"no answer to "+action,30);
        }
        IEnumerator TestConnect()
        {
            // Connecting stores the callsign as the one to offer next time. Put the player's own back.
            string own=PlayerPrefs.GetString("minnow.name",""); // The callsign before the test, empty if none.
            skipper="Test"+testSeat; // Each one is a person of its own in the books.
#if !MINNOW_NO_TEST_MENU
            if(testCase=="harbor")TestConnect(testHost); // A test company, so the host can be given a boat.
            else
#endif
            if(testHost)HostCompany(slotName);else Connect(false);
            if(own=="")PlayerPrefs.DeleteKey("minnow.name");else PlayerPrefs.SetString("minnow.name",own);
            PlayerPrefs.Save();
            return Until(()=>local!=null && local.IsSpawned && latest.Tick>0 && board!=null,"no connection",60);
        }
        // The guest leaves, stays away for some seconds, and joins again as the same person.
        IEnumerator TestDrop(float seconds)
        {
            testCrew.Job=TestJob.Wait;
            net.Shutdown();
            while(running || net.ShutdownInProgress)yield return null;
            yield return new WaitForSecondsRealtime(seconds);
            yield return TestConnect();
            TestNote("rejoined",board.Stage);
        }

        IEnumerator RunCrewTest()
        {
            string[] args=Environment.GetCommandLineArgs();
            testSeat=TakeOption(args,"-crewSeat");string root=TakeOption(args,"-crewTake"); // root: folder of this run.
            testCase=TakeOption(args,"-crewCase");
            string size=TakeOption(args,"-crewSize");
            if(size!=null && !int.TryParse(size,out testSize) || testSize<2 || testSize>6 || testSize>2 && testCase!="campaign" ||
               testSeat!="Host" && Array.IndexOf(TestGuests,testSeat)<0 || string.IsNullOrEmpty(root) || !Directory.Exists(root) ||
               !ushort.TryParse(TakeOption(args,"-crewPort"),out var udp) || udp<1024 ||
               Array.IndexOf(new[]{"overboard","hold","sale","harbor","campaign"},testCase)<0)
            {Debug.LogError("Invalid crew test options");Application.Quit(2);yield break;}
            testDir=Path.Combine(root,testSeat);
            if(Directory.Exists(testDir)){Debug.LogError("Use a fresh folder for each crew test");Application.Quit(2);yield break;}
            Directory.CreateDirectory(testDir);
            testHost=testSeat=="Host";
            testCrew=new TestCrew();
            QualitySettings.vSyncCount=0;Application.targetFrameRate=60;AudioListener.volume=0;
            yield return null;
            port=joinPort=udp.ToString();address="127.0.0.1";
            slotName="test-"+DateTime.Now.ToString("HHmmssfff"); // A new company save for every run.

            yield return TestConnect();
            TestNote("protocol",net.NetworkConfig.ProtocolVersion);
            File.WriteAllText(Path.Combine(testDir,"ready"),port);
            if(testCase=="campaign")yield return testHost?CampaignHost():CampaignGuest();
            else if(testCase=="harbor")yield return TestHarbor();
            else if(testHost)
            {
                yield return Until(()=>sim.Crew[1].Id!=0,"guest never joined",150);
                yield return new WaitForSecondsRealtime(3); // Let the second window finish loading.
                yield return TestOrder(PortAction.Depart,()=>company.Book.Stage==TripStage.Sailing);
            }
            if(testCase!="campaign")yield return Until(()=>board.Stage==TripStage.Sailing && latest.DayClock>0,"never sailed");

            if(testCase=="hold" || testCase=="sale")yield return testHost?TestFishHost():TestFishGuest();
            else if(testCase=="overboard")yield return TestOverboard();

            // Both windows write down what they see at the end. The launcher checks that they match.
            yield return new WaitForSecondsRealtime(2);
            TestNote("stage",board.Stage);
            TestNote("loss",board.Last.Disaster);
            TestNote("living",Enumerable.Range(0,6).Count(i=>latest.At(i).Id!=0 && latest.At(i).Mode!=Mode.Ghost));
            TestNote("iced",latest.Fishing.Hold.Total);
            TestNote("deposited",board.Last.Deposited);TestNote("gross",board.Last.Gross);
            TestNote("cash",board.Cash);
            TestNote("wallets",string.Join("/",board.Members.Select(m=>m.Wallet)));
            ScreenCapture.CaptureScreenshot(Path.Combine(testDir,"End.png"));
            if(testHost)
            {
                TestNote("left",testLeftAt);TestNote("back",testBackAt);TestNote("ended",testEndAt);
            }
            yield return new WaitForSecondsRealtime(1);
            // The host closes last and no guest closes before it has written its figures.
            File.WriteAllText(Path.Combine(testDir,"done"),"");
            yield return Until(()=>(testHost?TestGuests:new[]{"Host"}).All(other=>File.Exists(Path.Combine(root,other,"done"))),"another window never finished",60);
            EndTest("complete");
        }

        // overboard: the guest walks off the stern and floats until the game puts it back on deck. Both windows watch it.
        IEnumerator TestOverboard()
        {
            if(!testHost)testCrew.Job=TestJob.Swim;
            yield return Until(()=>latest.B.Mode==Mode.Swim,"guest never fell in",90);
            float from=Time.realtimeSinceStartup; // When this window saw the guest in the water.
            testCrew.Job=TestJob.Wait;
            yield return Until(()=>latest.B.Mode==Mode.Deck,"guest never got back",60);
            TestNote("swam",Mathf.RoundToInt(Time.realtimeSinceStartup-from));
        }

        // hold: the guest drops out holding a fish, and the host ices it. sale: the guest ices it, the crew sells
        // it, and the guest is away while payday is signed.
        IEnumerator TestFishHost()
        {
            testFishing=true;
            if(testCase=="hold")
            {
                yield return Until(()=>testLeftAt!=0,"guest never dropped",180);
                TestNote("held-when-lost",testHeld);
                TestNote("fish-aboard",sim.Fishing.Pending); // Fish on the deck or in hands, right after the drop.
                testCrew.Job=TestJob.Stow;
            }
            yield return Until(()=>latest.Fishing.Hold.Total!=0,"no fish iced",180);
            testFishing=false;
            TestNote("caught",sim.Grounds.Captured); // Fish taken out of the sea for good.
            if(testCase=="hold")
            {
                yield return Until(()=>testBackAt!=0,"guest never returned",60);
                yield return new WaitForSecondsRealtime(3);
                TestNote("fish-aboard-after",sim.Fishing.Pending);
                yield break;
            }
            yield return new WaitForSecondsRealtime(1);
            TestPlace(Harbor.Berth);
            yield return TestOrder(PortAction.Tie,()=>board.Tied);
            // What the sale is based on. Sending it again later copies a double press that arrives late.
            var sell=new PortOrder{Action=PortAction.Bell,Revision=board.Revision,Trip=board.Generation,Lines=board.Lines};
            yield return TestOrder(PortAction.Bell,()=>board.Stage==TripStage.Settlement);
            local.PortRpc(sell);
            yield return Until(()=>board.Online==1,"guest never dropped",60);
            // Wages in dollars: A is the host's, B the guest's. Sent twice, but must be paid once.
            var pay=new PortOrder{Action=PortAction.Payroll,Revision=board.Revision,A=10,B=15};
            local.PortRpc(pay);local.PortRpc(pay);
            yield return Until(()=>board.Stage==TripStage.Paid,"wages not paid",30);
            yield return Until(()=>board.Online==2,"guest never returned",60);
        }
        IEnumerator TestFishGuest()
        {
            testCrew.Job=TestJob.Catch;
            yield return Until(()=>TestCrew.Holding(Me,latest.Fishing),"no fish caught",180);
            if(testCase=="hold")
            {
                yield return new WaitForSecondsRealtime(.3f);
                yield return TestDrop(20);
                TestNote("hands-on-return",latest.Fishing.Owned(Me)); // -1 is empty-handed.
                yield return Until(()=>latest.Fishing.Hold.Total!=0,"never saw the fish iced",30);
                yield break;
            }
            testCrew.Job=TestJob.Stow;
            yield return Until(()=>board.Stage==TripStage.Settlement,"never sold",120);
            TestNote("sold-for",board.Last.Gross);
            yield return new WaitForSecondsRealtime(1);
            yield return TestDrop(10);
            yield return Until(()=>board.Stage==TripStage.Paid,"never saw payday",30);
        }
    }
}
#endif
