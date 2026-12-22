using System.Globalization;
using System.Text;

namespace Minnow.Icing
{
    // The shared WS-01 record. The live tank trial writes the same columns, so the two can be laid side by side.
    public sealed class IceTrace
    {
        public const string Header = "runId,hostTick,eventId,crewCount,zoneOrLot,attachedKg,looseKg,removedKg,sumKgS,sumKgU," +
            "filteredListDeg,rollDeg,trimDeg,brakeLagSeconds,auxGranted,flowSource,noFlowTicks,lotGradePercent,result";
        public readonly string RunId;
        readonly StringBuilder text = new StringBuilder(Header + "\n");
        public IceTrace(string runId) { RunId = runId; }

        // zone limits the three kg columns. The two moments, tilt, brake and power always describe the whole boat.
        // Cracked ice still in the air counts as attached until it lands. Tank columns stay blank here.
        public void Row(IceTrial t, string happened, string zone, string result)
        {
            string z = zone == "ALL" || zone == "" ? null : zone;
            var m = t.Ice.Weigh();
            const double deg = 57.29577951308232; // degrees per radian
            string N(double v) => v.ToString("0.###", CultureInfo.InvariantCulture);
            text.Append(string.Join(",", RunId, t.Tick.ToString(CultureInfo.InvariantCulture), happened,
                t.People.ToString(CultureInfo.InvariantCulture), zone,
                N(t.Ice.FixedGrams(z) * .001), N(t.Ice.LooseGrams(z) * .001), N(t.Ice.RemovedGrams(z) * .001), N(m.S), N(m.U),
                N(t.Hull.Needle), N(t.Hull.Roll * deg), N(t.Hull.Pitch * deg),
                N(t.Pot.Need(t.Ice.Attached[IceField.Brake] * .001)), t.Board.Used.ToString(CultureInfo.InvariantCulture),
                "", "", "", result)).Append('\n');
        }
        public override string ToString() => text.ToString();
    }
}
