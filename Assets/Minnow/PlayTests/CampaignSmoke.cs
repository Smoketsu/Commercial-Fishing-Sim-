#if !MINNOW_NO_TEST_MENU && (DEVELOPMENT_BUILD || UNITY_EDITOR)
using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // The whole campaign in the real scene, by one player in a test company that starts at contract one with $200 and gets nothing for free.
    // It ends after three more contracts once every region, boat and kind of job has been worked, because the campaign itself has no end.
    // The money, offers, shop, boats, coasts, sales, wages and the save are the game's own. Only the fishing is skipped: the day's catch is
    // put straight in the hold, because working it takes real minutes. About ten minutes in all. Look for [CAMPAIGN] in the log.
    public sealed class CampaignSmoke
    {
        const int Wage=25,Most=20,Beyond=3; // Dollars a day. Contracts before the test gives up. Contracts after everything has been worked.
        static readonly System.Numerics.Vector3 Outside=System.Numerics.Vector3.UnitX*100; // From the berth to open water, metres. Clear of the shore in every region.
        // Private field of the running game, by name.
        static T Get<T>(string name)=>(T)typeof(SeaTrial).GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(SeaTrial.Active);
        static Payday Company=>Get<Payday>("company"); // Another object each time the save is opened.
        static Watch Trip=>Get<Watch>("sim");

        // Waits until done, and fails after limit seconds of real time.
        static IEnumerator Until(Func<bool> done,float limit,Func<string> what)
        {
            for(float end=Time.realtimeSinceStartup+limit;!done() && Time.realtimeSinceStartup<end;)yield return null;
            Assert.That(done(),Is.True,what());
        }
        // Sends an order from the captain, as the desk does.
        static void Order(PortAction action,int seat=0,int a=0)
        {
            var book=Company.Book;
            SeaTrial.Active.PortRequest(1,new PortOrder{Action=action,Revision=book.Revision,Trip=book.Generation,Lines=book.Lines,Seat=seat,A=a});
        }
        // Moves the boat to a world point, stopped and level.
        static void Place(System.Numerics.Vector3 at)
        {
            var vessel=SeaTrial.Active.vessel;
            vessel.body.linearVelocity=vessel.body.angularVelocity=Vector3.zero;
            vessel.body.position=at.U()+Vector3.up*vessel.FloatHeight;vessel.body.rotation=Quaternion.identity;
        }
        // Closes the company and opens its save again. Nothing it owns or was offered may change.
        static IEnumerator Reopen()
        {
            var trial=SeaTrial.Active;var was=Company.Book; // As it was before.
            var stage=was.Stage==TripStage.Sailing?TripStage.Replay:was.Stage;
            trial.net.Shutdown();
            yield return new WaitForSecondsRealtime(1);
            Assert.That(Region.Now.Id,Is.EqualTo(RegionId.GullInlet),"the main menu lies in Gull Inlet");
            trial.HostTestSession();
            yield return Until(()=>trial.Ledger!=null && Company!=null && Company.Book.Crewed,20,()=>"company did not open again");
            var now=Company.Book;
            Assert.That((now.Stage,now.Cash,now.Period,now.Banked),Is.EqualTo((stage,was.Cash,was.Period,was.Banked)));
            Assert.That(now.Contract,Is.EqualTo(was.Contract));
            Assert.That(now.Offers(),Is.EqualTo(was.Offers()));
            foreach(Installation item in Enum.GetValues(typeof(Installation)))Assert.That(now.Trade.Owns(item),Is.EqualTo(was.Trade.Owns(item)),item.ToString());
        }
        // Leaves the pier. offer: the contract to sign, ignored on the later days of one. plan: how it will be fished.
        static IEnumerator Sail(int offer,CatchPlan plan)
        {
            var book=Company.Book;var trial=SeaTrial.Active;
            if(book.Trade.Owns(Installation.Heron) && book.Trade.Owns(Installation.Northbound))
            {
                Order(PortAction.Rail,(int)(plan.Heron?RailKit.None:RailKit.Drum)); // The wrong boat of the two. The game must still send the one that the job needs.
                yield return null;
            }
            float before=Time.realtimeSinceStartup; // Seconds.
            Order(PortAction.Depart,offer);
            yield return null;yield return null;
            float took=Time.realtimeSinceStartup-before; // How long the game stood still, seconds.
            Assert.That(Company.Book.Stage,Is.EqualTo(TripStage.Sailing),"cannot depart "+Company.Error);
            yield return new WaitForSecondsRealtime(1);
            var c=Company.Book.Contract;var place=Region.Of(c.Region);string where=c.Fish+" in "+place.Name;
            Debug.Log($"[CAMPAIGN] contract {Company.Book.Period} day {Company.Book.Last.Day} of {c.Days}: {where}, {plan.Gear}, {CampaignCaptain.BoatOf(plan)}, "+
                $"${c.Target}, cash ${Company.Book.Cash}, departure {took:0.00} s");
            Assert.That(Region.Now.Id,Is.EqualTo(c.Region),where);
            Assert.That(Deck.Boat,Is.EqualTo(CampaignCaptain.BoatOf(plan)),where);
            var kit=Company.Book.Trade.KitFor(c.Fish,RailKit.None); // The gear this fish needs. None for rods, which leave the rail as it was.
            if(Deck.Boat==Boat.TinMinnow && kit!=RailKit.None)Assert.That(Trip.Fitted,Is.EqualTo(kit),where);
            Assert.That(trial.inlet.gameObject.activeSelf,Is.EqualTo(c.Region==RegionId.GullInlet),"Gull Inlet's own shore, "+where);
            Assert.That(trial.harbor.gameObject.activeSelf,Is.EqualTo(c.Region is RegionId.GullInlet or RegionId.BellBank or RegionId.NeedleSound),"Gull Inlet's quay, "+where);
            if(c.Region!=RegionId.GullInlet)
                Assert.That(GameObject.Find(c.Region==RegionId.IceStrait?"Ice Strait • world":place.Name),Is.Not.Null,"no coast, "+where);
            Assert.That(Vector3.Distance(trial.vessel.body.position,Harbor.Berth.U()),Is.LessThan(12),"at the berth, "+where);
        }
        // One day: out, a full hold, back, sold and paid.
        static IEnumerator Day(CatchPlan plan)
        {
            var trial=SeaTrial.Active;var c=Company.Book.Contract;
            Place(Harbor.Berth+Outside);
            yield return new WaitForSecondsRealtime(1);
            float gap=trial.vessel.body.position.y-trial.vessel.FloatHeight; // Metres above her usual height in still water.
            Assert.That(gap,Is.InRange(-3f,3f),"afloat in "+Region.Now.Name);
            Assert.That(trial.vessel.body.position.x,Is.GreaterThan(Harbor.Berth.X+80),"in open water in "+Region.Now.Name);
            if(plan.Gear=="Rods")Assert.That(Trip.TestFill(c.Fish==MarketFish.Pollock,CampaignCaptain.RodSize(c,plan)),Is.True,"rod boxes");
            else
                foreach(var box in CampaignCaptain.Catch(c,plan,Trip.Fishing.Hold.Clock,Company.Book.Trade.Capacity))
                    Assert.That(trial.CommitLanding(Company.Book.Generation,trial.LandingRevision,box),Is.True,$"box {box[0].Slot} of {c.Fish}");
            Place(Harbor.Berth);
            for(float end=Time.realtimeSinceStartup+30;!Company.Book.Tied && Time.realtimeSinceStartup<end;) // She rolls a little first, and ties up once she lies still.
            {
                yield return new WaitForSecondsRealtime(.5f);
                Order(PortAction.Tie);
            }
            Assert.That(Company.Book.Tied,Is.True,"cannot tie up in "+Region.Now.Name);
            Trip.Raid=new PelicanRaid{Stage=RaidStage.Over}; // No pelicans: they would hold up the sale and take some of the day's money.
            int cash=Company.Book.Cash; // Dollars before the sale.
            for(float end=Time.realtimeSinceStartup+15;Company.Book.Stage==TripStage.Sailing && Time.realtimeSinceStartup<end;)
            {
                Order(PortAction.Bell);
                yield return new WaitForSecondsRealtime(.25f);
            }
            var book=Company.Book;
            Assert.That(book.Stage,Is.EqualTo(TripStage.Settlement),"nothing sold in "+Region.Now.Name);
            Assert.That(book.Last.Gross,Is.GreaterThanOrEqualTo(plan.Day*Region.Of(c.Region).Share/100*7/8),"a good day's money");
            Assert.That(Region.Now.Id,Is.EqualTo(RegionId.GullInlet),"back at the shops");
            Order(PortAction.Payroll,0,Wage);
            yield return Until(()=>Company.Book.Stage!=TripStage.Settlement,5,()=>"wages "+Company.Error);
            Assert.That(Company.Book.Cash,Is.EqualTo(cash+book.Last.Gross-Wage));
            Assert.That(Company.Book.Stage,Is.Not.EqualTo(TripStage.Failed),$"${Company.Book.Banked} of ${c.Target} for {c.Fish} in {c.Region}");
            yield return null;
            Assert.That(trial.inlet.gameObject.activeSelf,Is.True,"Gull Inlet is back");
        }

        [UnityTest,Timeout(1800000)] // Thirty minutes, in milliseconds.
        public IEnumerator PlaysTheWholeCampaign()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            if(!trial.view.northbound)Assert.Ignore("Generate the walkable Northbound first, then Sea Trial.");
            string slot="qa"+Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            var captain=new CampaignCaptain();
            float start=Time.realtimeSinceStartup; // Seconds.
            try
            {
                typeof(SeaTrial).GetField("slotName",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(trial,slot);
                trial.HostTestSession();
                Assert.That(Company.Book.Generation==0 && trial.Ledger==null,Is.True,"not saved or sent yet");
                // The desk depends on the company's random id. This one is offered every kind of job within seventeen contracts.
                // If the offers change and it takes longer than Most, try other first numbers here. "Tools/CampaignTrial captain" names good ones.
                typeof(Commercial).GetField("Id").SetValue(Company.Book.Trade,new Guid(15,7,9,1,2,3,4,5,6,7,8));
                yield return Until(()=>trial.Ledger!=null && Company.Book.Crewed,20,()=>"company did not open");
                Assert.That((Company.Book.Cash,Company.Book.Period),Is.EqualTo((200,1)));

                for(int left=Beyond;;) // left: contracts still to do once everything has been worked.
                {
                    if(captain.Everything && left--==0)break;
                    Assert.That(Company.Book.Period,Is.LessThan(Most),"done "+string.Join(", ",captain.Gear)+" in "+string.Join(", ",captain.Places));
                    while(captain.Buy(Company.Book) is Installation item)
                    {
                        Order(PortAction.Install,(int)item,Commercial.Cost(item));
                        Assert.That(Company.Book.Trade.Owns(item),Is.True,"cannot buy "+item);
                        Debug.Log($"[CAMPAIGN] bought {item} for ${Commercial.Cost(item)}, cash ${Company.Book.Cash}");
                        yield return null;
                    }
                    bool signing=Company.Book.Continue; // False only for contract one, which is not a choice.
                    int offer=signing?captain.Sign(Company.Book):0;
                    var c=signing?Company.Book.Offers()[offer]:Company.Book.Contract; // The job of the next days.
                    var plan=CampaignCaptain.Plan(Company.Book,c);
                    if(c.Region==RegionId.TheSounding)
                        yield return Until(()=>SoundingView.Ready || GameObject.Find("The Sounding"),30,()=>"The Sounding was not built while the crew was at the desk");
                    yield return new WaitForSecondsRealtime(1); // The desk shows the offers meanwhile.
                    for(int day=1;day<=c.Days;day++)
                    {
                        yield return Sail(offer,plan);
                        if(!signing && day==1) // Contract one gets its target when she first leaves the pier.
                        {
                            c=Company.Book.Contract;
                            Assert.That(Company.Book.Target,Is.EqualTo(Harbor.Target(2)),"contract one's quota for the smallest crew"); // $560.
                        }
                        Assert.That(Company.Book.Contract,Is.EqualTo(c),"the signed offer");
                        if(day==2 && !captain.Places.Contains(c.Region)) // The game closes at sea, once in every region. The day starts again.
                        {
                            yield return Reopen();
                            yield return Sail(offer,plan);
                        }
                        yield return Day(plan);
                    }
                    Assert.That(Company.Book.Stage,Is.EqualTo(TripStage.Cleared));
                    captain.Cleared(c,plan);
                    yield return Reopen();
                }
                Debug.Log($"[CAMPAIGN] done: {Company.Book.Period} contracts, ${Company.Book.Cash}, {(Time.realtimeSinceStartup-start)/60:0.0} minutes");
            }
            finally
            {
                Region.Use(RegionId.GullInlet);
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
