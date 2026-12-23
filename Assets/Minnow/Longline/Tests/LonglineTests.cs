using NUnit.Framework;
using UnityEngine;
using V=System.Numerics.Vector3;
namespace Minnow.Longline.Tests
{
    public sealed class LonglineTests
    {
        static bool Send(Set s,Act a,int i=0)
        {
            var c=s.Crew[1];return s.Send(1,s.Epoch,s.Revision,c.Lease,c.Seq+1,a,i);
        }
        [Test] public void CastCannotSkipWeightOrConsumeAnotherPlayersMarker()
        {
            var trial=new Trial(9,Drill.Deployment);
            var s=trial.Gear;
            trial.JoinDeck(1);trial.JoinDeck(2);
            Assert.IsTrue(Send(s,Act.ArmA));
            for(int i=0;i<32;i++)trial.Step();
            var crew=s.Crew[2];
            Assert.IsFalse(s.Send(2,s.Epoch,s.Revision,crew.Lease,1,Act.ReleaseA));
            Assert.IsTrue(Send(s,Act.ReleaseA));
            Assert.IsFalse(Send(s,Act.Run));
            Assert.IsFalse(Send(s,Act.Weight));
            for(int i=0;i<85;i++)trial.Step();
            Assert.AreEqual(EndPhase.FloatA,s.Phase);
            Assert.IsTrue(Send(s,Act.Weight));
            Assert.IsFalse(Send(s,Act.Run));
            for(int i=0;i<85;i++)trial.Step();
            var client=new Packet.View();
            Assert.IsTrue(client.Read(Packet.Write(trial,2)));
            Assert.AreEqual(EndPhase.Paying,client.State.Phase);
            Assert.AreEqual(s.AnchorA,client.State.AnchorA);
            Assert.IsTrue(Send(s,Act.Run));
        }
        [Test] public void SecuredMarkerAllowsReliefButNoInstantHaul()
        {
            var t=new Trial(41,Drill.Deployment);
            var s=t.Gear;
            t.JoinDeck(1);t.JoinDeck(2);
            s.Released=1;s.Hooks[0].Place=Place.Sea;
            s.Phase=EndPhase.Complete;s.Stage=Stage.Soak;
            s.B=s.Hull.World(Set.Guide)-V.UnitX;s.B.Y=0;
            s.AnchorB=new V(s.B.X,-Set.Depth(s.B)+.12f,s.B.Z);
            s.Hooks[0].P=s.AnchorB;
            s.Crew[1].Yaw=-90;
            Assert.IsTrue(Send(s,Act.PickB));
            Assert.IsFalse(Send(s,Act.Run));
            for(int j=0;j<7&&s.Recovery==RecoveryPhase.Hooked;j++)
            {
                for(int i=0;i<25;i++)t.Step();
                if(s.Recovery==RecoveryPhase.Hooked)Assert.IsTrue(Send(s,Act.Draw));
            }
            Assert.AreEqual(RecoveryPhase.AtRail,s.Recovery);
            Assert.IsFalse(Send(s,Act.Thread));
            Assert.IsTrue(Send(s,Act.Belay));
            s.Leave(1);
            Assert.IsTrue(s.Send(2,s.Epoch,s.Revision,s.Crew[2].Lease,1,Act.Thread));
            Assert.AreEqual(RecoveryPhase.Threaded,s.Recovery);
            Assert.AreEqual(Drive.Brake,s.Drive);
        }
        [TestCase(Drill.Deployment,Stage.Rack)]
        [TestCase(Drill.Empty,Stage.Rack)]
        [TestCase(Drill.Soaked,Stage.Soak)]
        [TestCase(Drill.Seabed,Stage.Soak)]
        [TestCase(Drill.Seven,Stage.Haul)]
        [TestCase(Drill.OpenWater,Stage.Rack)]
        [TestCase(Drill.Harbor,Stage.Rack)]
        public void SpawnAndRejoin(Drill drill,Stage stage)
        {
            var t=new Trial(2,drill);Assert.AreEqual(stage,t.Gear.Stage);
            var v=new Packet.View();byte[] bytes=Packet.Write(t,1);
            Assert.Less(bytes.Length,1150);Assert.IsTrue(v.Read(bytes));Assert.IsFalse(v.Read(bytes));
            foreach(var h in v.State.Hooks)if(h.Place==Place.Sea)Assert.AreEqual(Species.None,h.Kind);
        }
        [Test] public void SeabedCrewControlsPickupAndBrake()
        {
            var trial=new Trial(7,Drill.Seabed);
            var s=trial.Gear;
            s.Join(2);
            for(int j=0;j<1200;j++)trial.Step();
            Assert.AreEqual(Stage.Soak,s.Stage);
            Assert.AreEqual(Species.Cod,s.Hooks[1].Kind);
            Assert.AreEqual(Species.Halibut,s.Hooks[5].Kind);
            var guest=new Packet.View();
            Assert.IsTrue(guest.Read(Packet.Write(trial,2)));
            Assert.AreEqual(Species.None,guest.State.Hooks[5].Kind);
            Assert.IsTrue(Send(s,Act.PickA));
            Assert.IsTrue(Send(s,Act.Thread));
            Assert.IsTrue(Send(s,Act.Run));
            for(int j=0;j<40;j++)trial.Step();
            Assert.IsTrue(Send(s,Act.Brake));
            var remaining=s.Left;
            for(int j=0;j<50;j++)trial.Step();
            Assert.AreEqual(remaining,s.Left);
            s.Finish();
            Assert.AreEqual(0,((PracticeBank)s.Stock).Held);
        }
        [Test] public void ReadDrillStartsBlind()
        {
            var a=new Trial(2,Drill.Read,0);var b=new Trial(2,Drill.Read,1);var c=new Trial(2,Drill.Read,2);
            for(int i=0;i<80;i++){a.Step();b.Step();c.Step();}
            CollectionAssert.AreEqual(Packet.Write(a,1),Packet.Write(b,1));
            CollectionAssert.AreEqual(Packet.Write(a,1),Packet.Write(c,1));
            foreach(var t in new[]{a,b,c})
            {
                Assert.IsTrue(Send(t.Gear,Act.Slow));
                for(int j=0;j<100;j++)t.Step();
                var v=new Packet.View();Assert.IsTrue(v.Read(Packet.Write(t,1)));
                Assert.AreEqual(Species.None,v.State.Current.Kind);
                Assert.AreEqual(t.Gear.Meter.LoadN,v.State.Meter.LoadN);
                Assert.AreEqual(t==c,v.State.Snagged);
            }
        }
        [Test] public void RequestDoesNotMoveControls()
        {
            var t=new Trial(3,Drill.Read,1);var s=t.Gear;s.Join(2);
            Assert.IsTrue(Send(s,Act.Run));t.Step();
            Assert.IsTrue(s.Send(2,3,s.Revision,1,1,Act.Ping));t.Step();
            Assert.IsTrue(s.Requesting);Assert.AreEqual(1,s.Driver);
            Assert.IsTrue(Send(s,Act.Brake));Assert.IsFalse(s.Requesting);
            float held=s.Left;
            for(int j=0;j<60;j++)t.Step();
            Assert.AreEqual(held,s.Left);
        }
        [Test] public void UnderwaterSetResolvesOnce()
        {
            var t=new BottomWatch();var s=t.Gear;
            for(int i=0;i<5000&&s.Stage!=Stage.Done;i++)
            {
                t.Step();
                for(int j=0;j<6;j++)
                {
                    var h=s.Hooks[j];
                    if(h.Place!=Place.Sea)continue;
                    Assert.LessOrEqual(V.Distance(h.P,h.Branch.Eye),Gangion.Length+.0001f);
                    Assert.GreaterOrEqual(h.Branch.Eye.Y,-BottomWatch.Depth);
                }
            }
            Assert.AreEqual(Stage.Done,s.Stage);Assert.AreEqual(6,s.Returned);
            Assert.AreEqual(3,s.Count(Cargo.Iced));Assert.AreEqual(0,((PracticeBank)s.Stock).Held);
            Assert.IsTrue(s.Hooks[0].Stripped&&s.Hooks[3].Bait&&s.Hooks[4].Stripped);
        }
        [Test] public void BrakeAndResumeObservation()
        {
            var t=new BottomWatch();
            while(t.Gear.Tick<BottomWatch.HaulTick+45)t.Step();
            t.Auto=false;Assert.IsTrue(t.Send(Act.Brake));
            float held=t.Gear.Left;
            for(int i=0;i<120;i++)t.Step();
            Assert.AreEqual(held,t.Gear.Left);
            Assert.IsTrue(t.Send(Act.Slow));t.Step();Assert.Less(t.Gear.Left,held);
            t.Gear.Finish();Assert.AreEqual(0,((PracticeBank)t.Gear.Stock).Held);
        }
        [Test] public void BroadsideRequiresHelm()
        {
            var t=new Trial(3,Drill.Seven);var s=t.Gear;
            Assert.IsTrue(Send(s,Act.Run));t.Step();Assert.IsTrue(s.Snagged);
            Assert.IsTrue(Send(s,Act.Ease));for(int n=0;n<80;n++)t.Step();
            Assert.IsTrue(Send(s,Act.Brake));Assert.IsFalse(Send(s,Act.Test));
        }
        [Test] public void PowerLossIsLatched()
        {
            var t=new Trial(1,Drill.Soaked);var s=t.Gear;
            Assert.IsTrue(Send(s,Act.PickB));Assert.IsTrue(Send(s,Act.Thread));
            Assert.IsTrue(Send(s,Act.Run));float before=s.Left;
            s.Step(t.Frame,t.Sea,0);t.Step();
            Assert.AreEqual(Drive.Brake,s.Drive);Assert.AreEqual(before,s.Left);
        }
        [Test] public void BaitReservationReturnsOnce()
        {
            var s=new Set(1,1607);s.Join(1);Assert.IsTrue(Send(s,Act.Take));
            Assert.IsTrue(Send(s,Act.Lift));s.Leave(1);s.Leave(1);Assert.AreEqual(12,s.Loose);
        }
        [Test] public void TwoDeckhandsShareOneRack()
        {
            var trial=new Trial(101,Drill.Baiting);
            trial.JoinDeck(1);trial.JoinDeck(2);
            var gear=trial.Gear;
            var views=new[]{new Packet.View(),new Packet.View()};
            var drills=new[]{new BaitDrill(),new BaitDrill()};
            for(int t=0;t<1300&&!System.Array.TrueForAll(drills,d=>d.Complete);t++)
            {
                trial.Step();
                for(int n=0;n<2;n++)
                {
                    if(t%4!=n)continue;
                    int seat=n+1;
                    Assert.IsTrue(views[n].Read(Packet.Write(trial,seat)));
                    var snapshot=views[n].State;
                    var hand=snapshot.Crew[seat];
                    var act=drills[n].Read(snapshot,seat);
                    if(act!=Act.None)Assert.IsTrue(trial.Command(seat,snapshot.Epoch,snapshot.Revision,
                        hand.Lease,hand.Seq+1,act,drills[n].Slot));
                    Assert.AreEqual(12,gear.Baited+gear.Loose+gear.HeldBait);
                }
            }
            foreach(var drill in drills)Assert.IsTrue(drill.Complete&&drill.Passed(gear));
        }
        [Test] public void StarboardWalkAndAccessStayOpen()
        {
            for(float z=.4f;z<12;z+=.1f)Assert.IsTrue(Trial.Clear(new V(2.58f,0,z)));
            var stance=new V(1.71f,0,.62f);
            Assert.IsTrue(Trial.Clear(stance)&&Set.InReach(stance,Set.Ring));Assert.IsTrue(Trial.Clear(new V(1.57f,0,4.9f)));
        }
        [Test] public void FittingsAndRecordingsExist()
        {
            var kit=UnityEditor.AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Minnow/Longline/Kit.csv");
            Assert.IsNotNull(kit);StringAssert.Contains("Rack,rod",kit.text);
            foreach(string name in new[]{"Water","WinchRun","Groan","Clunk","Shift","Latch","Splash","Exhaust","Slap1","Fish0"})
                Assert.IsNotNull(Resources.Load<AudioClip>("DeckAudio/"+name),name);
        }
        // The same engine-free checks that Tools/Longline runs for the Tin Minnow kit.
        [TestCaseSource(nameof(Kit))] public void TinMinnowKit(string name)=>
            System.Array.Find(DeckKitScenarios.All,s=>s.Method.Name==name)();
        static System.Collections.Generic.IEnumerable<string> Kit()
        {
            foreach(var s in DeckKitScenarios.All)yield return s.Method.Name;
        }
    }
}
