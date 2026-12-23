using NUnit.Framework;
namespace Minnow
{
    public sealed class BellTests
    {
        [Test] public void LighthouseReachesTheActualFirstSurface()
        {
            var map=BellNight.BeamDepth(new BellPort());
            Assert.AreEqual(BellNight.Rows*BellNight.Columns,map.Length);
            float Range(int bearing)=>map[12*BellNight.Columns+4*bearing];
            Assert.AreEqual(510f,Range(90));
            Assert.That(Range(180),Is.InRange(47f,50f));
            Assert.That(Range(270),Is.InRange(280f,300f));
            Assert.Greater(Range(171),100f);
            Assert.Greater(Range(189),100f);
        }
        [Test] public void KilnShadowsSolidsWithoutBlinkingOutTheFog()
        {
            var depth=BellNight.BeamDepth(new BellPort());
            var fog=BellNight.BeamScatter(depth);
            byte Sample(int bearing,int slice)=>fog[(slice*BellNight.Rows+12)*BellNight.FogColumns+bearing*2];
            Assert.Less(depth[12*BellNight.Columns+720],50);
            Assert.That((int)Sample(180,14),Is.InRange(205,248));
            Assert.AreEqual(255,Sample(90,14));
            Assert.AreEqual(0,Sample(270,56));
            Assert.AreEqual(255,Sample(180,4));
        }
        [Test] public void NightAndFogStayBrightEnoughToSee()
        {
            // Rough picture brightness, where 0 is black and 1 is white. It leaves out the lamps, Unity's tone curve and bounced light.
            float White(float stops)=>1.2f*(float)System.Math.Pow(2,12.6-stops); // Light that the camera shows as white, in nits.
            float Glow(float ev,float stops)=>.75f*(float)System.Math.Pow(2,ev)/White(stops); // Sky at the horizon, and fog. .75: its paint.
            for(float mist=0;mist<=1;mist+=.25f)
            {
                float sky=Glow(BellNight.SkyEV(mist),BellNight.Stops(mist));
                Assert.That(sky,Is.InRange(.08f,.13f),"Night sky and fog, mist "+mist);
                Assert.Greater(.5f*.67f*sky,.025f,"Shaded deck");          // Mid-grey paint under the whole sky, which averages 0.67 of the horizon.
                Assert.Greater(.2f*sky*.7f,.01f,"Water 11 m from the eye"); // Mirrors a fifth of the sky above the horizon.
                float day=Glow(StormLight.Overcast(9.2f-.8f*mist),StormLight.Stops(mist));
                Assert.Greater(day,.06f,"Day fog, mist "+mist);
            }
            float clear=Glow(BellNight.SkyEV(0),BellNight.Stops(0)),full=Glow(BellNight.SkyEV(1),BellNight.Stops(1));
            Assert.AreEqual(clear,full,.001f,"Fog must not darken the night");
            Assert.Less(full,.5f*Glow(StormLight.Overcast(8.4f),StormLight.Stops(1)),"Night still darker than day fog");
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
            Assert.AreEqual(33,watch.Grounds.Groups.Length);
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
