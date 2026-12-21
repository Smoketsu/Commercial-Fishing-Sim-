using NUnit.Framework;
namespace Minnow
{
    public sealed class BellTests
    {
        [Test] public void BellPointScreensTheKilnAndKeepsTheApproachLit()
        {
            Assert.AreEqual(0f,BellNight.Transmission(180));
            Assert.AreEqual(0f,BellNight.Transmission(0));
            Assert.AreEqual(1f,BellNight.Transmission(70));
            Assert.AreEqual(.5f,BellNight.Transmission(25.5f));
            Assert.AreEqual(.5f,BellNight.Transmission(101.5f));
            for(int i=0;i<=1200;i++)
            {
                float t=i*.01f;
                Assert.AreEqual(BellNight.Transmission(BellNight.Bearing(t)),
                    BellNight.Transmission(BellNight.Bearing(t+12)),.0001f);
            }
        }
        [Test] public void LoadedWatchKeepsTheApproachOnRetrace()
        {
            var trip=BellNight.Prepare();
            Assert.AreEqual(410*50,trip.Left);
            Assert.AreEqual(6,trip.Boxes);
            Assert.AreEqual(24,trip.Fish);
            Assert.AreEqual(0,trip.Loose);
            Assert.IsFalse(trip.Tied);
            Assert.IsTrue(trip.Route(1,true,BellNight.Home[0]));
            var course=trip.Nav.Display.Route;
            Assert.AreEqual(4,course.Count);
            Assert.AreEqual(BellWater.P(285,300),course.At(2));
            Assert.AreEqual(Harbor.Berth,course.At(3));
            Assert.AreEqual(BellNight.Bearing(0),BellNight.Bearing(12));
            Assert.AreEqual(140,BellNight.Bearing(3));
        }
        [Test] public void MateReportExpiresAtTenSecondsOrOnRouteChange()
        {
            var mate=new BellReport();
            var voyage=new BellTrip(83);
            var start=Harbor.Berth;
            Assert.IsTrue(voyage.Route(1,false,start));
            var state=voyage.Nav.Display;
            Assert.IsTrue(mate.Send(state,start));
            Assert.IsTrue(mate.ReadBack(state,start));
            Assert.IsFalse(mate.ReadBack(state,start));
            state.Tick+=500;
            Assert.IsFalse(mate.Valid(state,start));
            Assert.IsTrue(mate.Send(state,start));
            state.Revision++;
            Assert.IsFalse(mate.Valid(state,start));
        }
        [Test] public void BanksLeaveThePierClear()
        {
            Assert.AreEqual(0,BellFog.Density(Harbor.Berth));
            Assert.Less(BellFog.Contrast(250,BellFog.Density(BellWater.P(760,630))),.002f);
        }
        [Test] public void OuterRibPassageStaysInsideChartedReef()
        {
            var vertices=BellPassage.Columns();
            Assert.Greater(vertices.Length,0);
            Assert.Less(vertices.Length,65536);
            Assert.AreEqual(0,vertices.Length%3);
            float radius=0;
            foreach(var p in vertices)radius=System.Math.Max(radius,Fishery.Flat(p).Length());
            Assert.Less(radius,BellWater.ReefRadius);
            Assert.AreEqual(0f,BellPassage.Exposure(Harbor.Berth));
            Assert.AreEqual(1f,BellPassage.Exposure(BellWater.Pair));
        }
        [Test] public void OriginalInletAndPracticeCanCoexist()
        {
            var watch=new Watch();watch.EnableGrounds(83);
            var t=new BellTrip(83);
            Assert.AreEqual(StockKind.Mackerel,watch.Grounds.Groups[2].Species);
            Assert.AreEqual(BellWater.Ribbon,t.Sea.Groups[2].Species);
            Assert.AreEqual(17,watch.Grounds.Groups.Length);
            Assert.AreEqual(0,watch.Grounds.Tick);
            Assert.IsFalse(BellWater.Map.Leg(BellWater.P(650,800),BellWater.P(1675,1000)));
        }
        [TestCase(0,415)]
        [TestCase(1,-26)]
        [TestCase(2,-284)]
        [TestCase(3,-189)]
        public void Return(int index,int expected)
        {
            Assert.AreEqual(expected,BellTrip.Margin(index,8,4),.51);
            var trip=new BellTrip(83);
            var r=BellWater.Routes[index];
            Assert.IsTrue(trip.Route(index,true,r[r.Length-1]));
        }
    }
}
