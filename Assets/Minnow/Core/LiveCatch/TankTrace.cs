using System.Collections.Generic;

namespace Minnow.LiveCatch
{
    // Turns state changes into the shared White Shelf CSV. Feed it every state a host or guest sees.
    // Ice and roll columns stay blank here. The icing trial fills those in its own file.
    public sealed class TankTrace
    {
        public const string Columns = "runId,hostTick,eventId,crewCount,zoneOrLot,attachedKg,looseKg,removedKg,sumKgS," +
            "sumKgU,filteredListDeg,rollDeg,trimDeg,brakeLagSeconds,auxGranted,flowSource,noFlowTicks,lotGradePercent,result";
        public readonly List<string> Rows = new List<string> { Columns };
        string power;                     // Last seen supply and flow, to notice a change.
        readonly List<string> lots = new List<string>(); // Last seen place and grade of each lot.
        readonly int[] requests = new int[TankState.Seats]; // Last request number seen for each seat.
        int epoch;                        // Run the remembered values belong to.

        public void Note(TankState s)
        {
            if (s.Epoch != epoch)
            {
                epoch = s.Epoch; power = null; lots.Clear();
                System.Array.Clear(requests, 0, requests.Length);
            }
            string now = $"on={(int)s.On} want={(int)s.Want} blocked={(s.Blocked ? 1 : 0)} heat={(s.HeatToBrake ? "brake" : "cabin")}";
            string supply = now + s.Flow; // Reserve running dry changes the flow without a switch.
            if (supply != power) Row(s, "supply", "", "", "", now);
            power = supply;
            for (int i = 0; i < s.Lots.Length; i++)
            {
                var l = s.Lots[i];
                string place = l.Place + (l.Place == Place.Seated ? $" {l.Where + 1}{(l.Latched ? " latched" : " open")}" : "");
                string seen = place + l.Grade;
                if (lots.Count <= i) lots.Add(null);
                if (lots[i] != seen)
                    Row(s, l.Halved && l.HalvedAt == s.Tick ? "grade" : "lot", "lot " + (l.Operation & 255),
                        l.NoFlow.ToString(), l.Grade.ToString(), place);
                lots[i] = seen;
            }
            for (int i = 0; i < TankState.Seats; i++)
            {
                var c = s.Crew[i];
                if (c.LastSeq != requests[i] && c.Last > Answer.Done) Row(s, "reply", "", "", "", c.Last.ToString());
                requests[i] = c.LastSeq;
            }
        }
        void Row(TankState s, string what, string lot, string dry, string grade, string result)
        {
            int crew = 0; // Seats in use.
            foreach (var c in s.Crew) if (c.Id != 0) crew++;
            Rows.Add($"LC-{s.Epoch},{s.Tick},{what},{crew},{lot},,,,,,,,,,{s.Used},{s.Flow},{dry},{grade},{result}");
        }
    }
}
