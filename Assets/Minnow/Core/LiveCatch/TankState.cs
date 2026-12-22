using System;
using System.IO;
using V = System.Numerics.Vector2; // X = metres to starboard, Y = metres forward of the transom

namespace Minnow.LiveCatch
{
    // Where the moving water in the tank is coming from right now.
    public enum FlowSource : byte { None, Main, Reserve }
    // The one place a basket of crab can be. A single field, so it can never be in two places.
    public enum Place : byte { Pot, Carried, Deck, Seated, Landed }
    // Electrical circuits of the White Shelf drill. Stand-in for the engineering power service.
    // When several wait for units, the highest value is served first.
    [Flags] public enum Load : byte { None = 0, Sorter = 1, Icer = 2, Cutter = 4, Winch = 8, Heat = 16, Tank = 32, Bilge = 64 }
    // What a crew member asks the host to do. Each names the wanted result, so a repeat is harmless.
    public enum Verb : byte
    {
        None, Take, Seat, Latch, Unlatch, Lift, SetDown, PickUp, Land,
        ClearReturn, SwitchOn, SwitchOff, HeatCabin, HeatBrake, CallHold, CallOpen
    }
    // The host's reply to the last request. Waiting means a circuit is switched on but has no
    // free units yet. Everything else after Done is a refusal that changed nothing.
    public enum Answer : byte
    { None, Done, TankFull, SlotTaken, LatchShut, HandsFull, HandsEmpty, TooFar, NothingThere, Waiting }

    public struct Hand
    {
        public ulong Id;      // Player number. 0 means the seat is empty.
        public V Position;    // Feet on the deck, metres.
        public float Yaw;     // Facing, radians. 0 looks forward, positive turns to starboard.
        public int LastSeq;   // Number of the last request the host handled for this player.
        public Answer Last;   // The host's reply to that request.
        public V Forward => new V(MathF.Sin(Yaw), MathF.Cos(Yaw)); // Unit vector the player faces.
    }

    // One basket of keepers from one pot. It is accepted, moved and sold whole.
    public struct Lot
    {
        public long Operation; // Permanent id given by the sender. Never reused in a run.
        public int BaseCents;  // Full value in cents. Never changes after the pot is sorted.
        public int Grams;      // Weight of the crab in grams, without the basket.
        public byte Count;     // Number of crab.
        public Place Place;    // Where the basket is.
        public byte Where;     // Slot 0-3 when seated, crew seat 0-5 when carried, otherwise 0.
        public bool Latched;   // Locked down onto its water port. Only a latched basket gets flow.
        public bool Accepted;  // Has been in the tank at least once, so its water clock is running.
        public V Position;     // Resting place in metres when set down on deck.
        public int NoFlow;     // Water debt in ticks. Rises without water and falls as fast with it, never below 0.
                               // Stops changing when value is lost.
        public int HalvedAt;   // Host tick when it fell to half value. 0 means full value.
        public int LandedAt;   // Host tick when it was handed ashore. Kept by the host only.
        public bool Halved => HalvedAt != 0;
        public int Grade => Halved ? 50 : 100; // Percent of base value left.
        public int Cents => Halved ? (BaseCents + 1) / 2 : BaseCents; // Value now, a half cent rounds up.
        public bool Aboard => Place != Place.Pot && Place != Place.Landed; // Uses one of the four places.
    }

    // Everything the host decides and every guest sees. The host sends it whole.
    public sealed class TankState
    {
        public const int Hz = 50;               // Host ticks per simulated second.
        public const int Limit = CrabWater.Limit; // Water debt in ticks at which value halves.
        public const int ReservePerRank = 15 * Hz; // Backup ticks for each Reserve Air rank.
        public const int Slots = 4;             // Basket positions in the tank.
        public const int Seats = 6;             // Largest crew.
        public const int MaxLots = 16;          // Largest number of lots a packet may carry.
        public const int Capacity = 10;         // Northbound power units.
        public const int CutTicks = 8 * Hz;     // Cutter time for one box.
        public const double BasketKg = 8;       // Test weight of one empty basket.
        public const double WaterKg = 2000;     // Fixed test weight of tank and water. Never changes with flow.

        // Shared NB-01 B test layout, metres. The tank block is centred just behind the hatch at (1.7, 20).
        public static readonly V Pot = new V(3.4f, 11), Hatch = new V(1.7f, 20);
        public static readonly V Panel = new V(-2.7f, 22.5f);   // Power panel, port wall of the tank room.
        public static readonly V Valve = new V(3.45f, 22.5f);   // Return valve, starboard wall.
        public static readonly V Landing = new V(-1, 10.5f);    // Table where baskets go ashore.
        public static V Slot(int i) => Hatch + new V(i % 2 == 0 ? -.4f : .4f, i < 2 ? -.4f : .4f);

        public int Epoch;        // Run number. A reset adds one, and old messages stop counting.
        public int Tick;         // Host voyage clock, 50 per second.
        public byte Rank;        // Reserve Air talent rank for this run, 0-4.
        public int Reserve;      // Backup ticks left. Never refilled during a run.
        public Load Want = Load.Winch | Load.Sorter | Load.Cutter | Load.Icer | Load.Tank | Load.Heat; // Switched on by the crew.
        public Load On;          // Actually supplied. Always part of Want and never over Capacity.
        public bool Tripped;     // The tank breaker was thrown by a fault, not by a player.
        public bool Blocked;     // The return pipe is blocked. The pump may still turn.
        public bool HeatToBrake; // The single heat circuit warms the hauler brake instead of the cabin.
        public int Cut;          // Cutter ticks worked. A pause keeps them, so no batch is lost.
        public Verb Call;        // Last crew call, CallHold or CallOpen.
        public byte CallBy;      // Crew seat that made the call.
        public int CallAt;       // Host tick of the call. 0 means none yet.
        public Hand[] Crew = new Hand[Seats];
        public Lot[] Lots = new Lot[0];

        public static int Units(Load mask) // Power units drawn by a set of circuits.
        {
            int units = 0;
            for (int bit = 1; bit <= (int)Load.Bilge; bit <<= 1)
                if (((int)mask & bit) != 0)
                    units += (Load)bit == Load.Sorter || (Load)bit == Load.Icer ? 1 : 2;
            return units;
        }
        public int Used => Units(On);
        public bool Powered => (On & Load.Tank) != 0;           // The pump has main power.
        public bool Turning => Powered || Reserve > 0;          // The motor turns. This is not proof of flow.
        public FlowSource Flow => Blocked || !Turning ? FlowSource.None : Powered ? FlowSource.Main : FlowSource.Reserve;
        public bool Wet(in Lot lot) => lot.Place == Place.Seated && lot.Latched && Flow != FlowSource.None;

        public int Find(ulong id) // Crew seat of a player, or -1.
        {
            if (id != 0) for (int i = 0; i < Seats; i++) if (Crew[i].Id == id) return i;
            return -1;
        }
        public int InSlot(int slot) => At(Place.Seated, slot);   // Lot in a slot, or -1.
        public int CarriedBy(int seat) => At(Place.Carried, seat); // Lot a player holds, or -1.
        int At(Place place, int where)
        {
            for (int i = 0; i < Lots.Length; i++) if (Lots[i].Place == place && Lots[i].Where == where) return i;
            return -1;
        }
        public int Aboard // Baskets holding one of the four places, wherever they stand.
        { get { int n = 0; foreach (var lot in Lots) if (lot.Aboard) n++; return n; } }
        // Ticks until the next basket loses value, or -1 when none is at risk.
        public int Remaining
        {
            get
            {
                int least = -1;
                foreach (var lot in Lots)
                    if (lot.Accepted && lot.Aboard && !lot.Halved && !Wet(lot) && (least < 0 || Limit - lot.NoFlow < least))
                        least = Limit - lot.NoFlow;
                return least;
            }
        }
        public V PositionOf(in Lot lot) => lot.Place switch
        {
            Place.Carried => Crew[lot.Where].Position,
            Place.Deck => lot.Position,
            Place.Seated => Slot(lot.Where),
            _ => Pot
        };
        // Weight still on the vessel and its leverage about the centreline and the transom.
        // This is the only place it is added up, so nothing is counted twice.
        public (double Kg, double KgS, double KgF) Weight()
        {
            double kg = WaterKg, s = WaterKg * Hatch.X, f = WaterKg * Hatch.Y;
            foreach (var lot in Lots)
            {
                if (lot.Place == Place.Landed) continue;
                double each = BasketKg + lot.Grams / 1000.0;
                V at = PositionOf(lot);
                kg += each; s += each * at.X; f += each * at.Y;
            }
            return (kg, s, f);
        }

        // Suggest what the use key (alt = false) or the lift key (alt = true) should do here.
        // ahead = metres from the feet to the point looked at, so the far slots can be aimed at.
        // It is only a prompt. The host checks the request again.
        public (Verb Verb, int Arg) Suggest(int seat, bool alt, float ahead)
        {
            V at = Crew[seat].Position, aim = at + Crew[seat].Forward * ahead;
            int held = CarriedBy(seat);
            if (held >= 0)
            {
                int free = -1; // Nearest empty slot to where the player looks.
                for (int i = 0; i < Slots; i++)
                    if (InSlot(i) < 0 && Near(at, Slot(i)) &&
                        (free < 0 || V.DistanceSquared(aim, Slot(i)) < V.DistanceSquared(aim, Slot(free)))) free = i;
                if (alt) return (Verb.SetDown, 0);
                if (free >= 0) return (Verb.Seat, free);
                return Near(at, Landing) ? (Verb.Land, 0) : (Verb.SetDown, 0);
            }
            var best = (Verb.None, 0);
            float closest = float.MaxValue; // Squared distance from the aim point to the best choice so far.
            void Offer(V target, Verb verb, int arg)
            {
                float d = V.DistanceSquared(aim, target);
                if (!Near(at, target) || d >= closest) return;
                closest = d; best = (verb, arg);
            }
            if (!alt) for (int i = 0; i < Lots.Length; i++) if (Lots[i].Place == Place.Pot) { Offer(Pot, Verb.Take, i); break; }
            for (int i = 0; i < Lots.Length; i++)
            {
                if (Lots[i].Place == Place.Deck) Offer(Lots[i].Position, Verb.PickUp, i);
                if (Lots[i].Place != Place.Seated) continue;
                Offer(Slot(Lots[i].Where), alt ? Verb.Lift : Lots[i].Latched ? Verb.Unlatch : Verb.Latch, Lots[i].Where);
            }
            if (!alt && Blocked) Offer(Valve, Verb.ClearReturn, 0);
            return best;
        }
        public static bool Indoors(V p) => p.X > -2.95f && p.X < 3.7f && p.Y > 19 && p.Y < 25.4f;
        // Within arm's reach and on the same side of the tank room wall. Uses the packet's whole millimetres,
        // so the host and a guest always agree.
        public static bool Near(V a, V b)
        {
            a = Millimetres(a); b = Millimetres(b);
            return V.DistanceSquared(a, b) <= 1.9f * 1.9f && Indoors(a) == Indoors(b);
        }
        static V Millimetres(V p) => new V(MathF.Round(p.X * 1000) * .001f, MathF.Round(p.Y * 1000) * .001f); // What a guest reads after Put and Get.

        static void Put(BinaryWriter w, V p)
        { w.Write((short)MathF.Round(p.X * 1000)); w.Write((short)MathF.Round(p.Y * 1000)); }
        static V Get(BinaryReader r) => new V(r.ReadInt16() * .001f, r.ReadInt16() * .001f);

        // 33 byte header, 19 bytes for each crew seat, 32 bytes for each lot. Six lots make 339 bytes.
        public const int Header = 33, HandBytes = 19, LotBytes = 32;
        public byte[] Encode()
        {
            var data = new byte[Header + HandBytes * Seats + LotBytes * Lots.Length];
            using var w = new BinaryWriter(new MemoryStream(data));
            w.Write(Epoch); w.Write(Tick); w.Write((byte)Lots.Length); w.Write(Rank); w.Write(Reserve);
            w.Write((byte)Want); w.Write((byte)On); w.Write(Tripped); w.Write(Blocked); w.Write(HeatToBrake);
            w.Write(Cut); w.Write((byte)Call); w.Write(CallBy); w.Write(CallAt);
            w.Write((short)LotBytes); w.Write((short)HandBytes); // Rejects a build with another layout.
            foreach (var c in Crew)
            {
                w.Write(c.Id); Put(w, c.Position); w.Write((short)MathF.Round(c.Yaw * 10000));
                w.Write(c.LastSeq); w.Write((byte)c.Last);
            }
            foreach (var l in Lots)
            {
                w.Write(l.Operation); w.Write(l.BaseCents); w.Write(l.Grams); w.Write(l.Count);
                w.Write((byte)l.Place); w.Write(l.Where);
                w.Write((byte)((l.Latched ? 1 : 0) | (l.Accepted ? 2 : 0)));
                Put(w, l.Position); w.Write(l.NoFlow); w.Write(l.HalvedAt);
            }
            return data;
        }
        // Returns the new state, or null when the packet is damaged, repeated or older than this one.
        public TankState Read(byte[] data)
        {
            if (data == null || data.Length < Header || data[8] > MaxLots ||
                data.Length != Header + HandBytes * Seats + LotBytes * data[8]) return null;
            using var r = new BinaryReader(new MemoryStream(data));
            var next = new TankState { Epoch = r.ReadInt32(), Tick = r.ReadInt32() };
            if (next.Epoch < 1 || next.Tick < 0 || next.Epoch < Epoch || next.Epoch == Epoch && next.Tick <= Tick) return null;
            next.Lots = new Lot[r.ReadByte()];
            next.Rank = r.ReadByte(); next.Reserve = r.ReadInt32(); next.Want = (Load)r.ReadByte(); next.On = (Load)r.ReadByte();
            next.Tripped = r.ReadBoolean(); next.Blocked = r.ReadBoolean();
            next.HeatToBrake = r.ReadBoolean();
            next.Cut = r.ReadInt32(); next.Call = (Verb)r.ReadByte(); next.CallBy = r.ReadByte(); next.CallAt = r.ReadInt32();
            if (r.ReadInt16() != LotBytes || r.ReadInt16() != HandBytes || next.CallBy >= Seats) return null;
            for (int i = 0; i < Seats; i++)
                next.Crew[i] = new Hand
                {
                    Id = r.ReadUInt64(), Position = Get(r), Yaw = r.ReadInt16() * .0001f,
                    LastSeq = r.ReadInt32(), Last = (Answer)r.ReadByte()
                };
            for (int i = 0; i < next.Lots.Length; i++)
            {
                var l = new Lot
                {
                    Operation = r.ReadInt64(), BaseCents = r.ReadInt32(), Grams = r.ReadInt32(), Count = r.ReadByte(),
                    Place = (Place)r.ReadByte(), Where = r.ReadByte()
                };
                byte flags = r.ReadByte(); // Bit 1 is the latch, bit 2 is accepted.
                l.Latched = (flags & 1) != 0; l.Accepted = (flags & 2) != 0;
                l.Position = Get(r); l.NoFlow = r.ReadInt32(); l.HalvedAt = r.ReadInt32();
                if (l.Place > Place.Landed || l.Where >= (l.Place == Place.Seated ? Slots : Seats)) return null;
                next.Lots[i] = l;
            }
            return next;
        }
    }
}
