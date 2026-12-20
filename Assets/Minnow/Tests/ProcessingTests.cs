using System.IO;
using NUnit.Framework;
using Minnow.Processing;
using V = System.Numerics.Vector3;

namespace Minnow
{
    public sealed class ProcessingTests
    {
        [TestCase(false, 4)]
        [TestCase(true, 16)]
        public void FullHopperCanWait(bool big, int remaining)
        {
            var d = new Drill(big, 11);
            d.Join(1);
            d.Join(2);
            for (int tick = 0; tick < 300; tick++)
                d.Step();
            Assert.AreEqual(remaining, d.View.Wet);
            Assert.AreEqual(8, d.Line.Aboard);
            Assert.IsTrue(d.View.Age[0] > d.View.Age[1]);
            Assert.AreEqual(0, d.Line.Lost);
            using var bytes = new MemoryStream();
            using var writer = new BinaryWriter(bytes);
            d.View.Write(writer);
            Assert.AreEqual(610, bytes.Length);
            bytes.Position = 0;
            using var reader = new BinaryReader(bytes);
            var guest = new Picture();
            Assert.IsTrue(guest.Read(reader));
            bytes.Position = 0;
            Assert.IsFalse(guest.Read(reader));
            Assert.AreEqual(remaining, guest.Wet);
        }

        [Test]
        public void OneTrayOnDisconnect()
        {
            var d = new Drill(false, 1);
            d.Join(1);
            d.Join(2);
            for (int tick = 0; tick < 300; tick++)
                d.Step();
            d.Watch.Crew[0].Board(new V(-.86f, 0, -3.49f));
            d.Project();
            Assert.AreEqual(Cause.OK, d.Apply(1, 1, 1, d.Line.Rev, 0, Work.Draw, Station.A, 0, -100, 38));
            d.Leave(1);
            d.Leave(1);
            d.Project();
            Assert.AreEqual(4, d.View.Count(Station.Tray0));
            Assert.AreEqual(-1, d.View.Owner[0]);
            Assert.AreEqual(8, d.Line.Aboard);
        }
    }
}
