using NUnit.Framework;
namespace Minnow
{
    public sealed class BellTests
    {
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
