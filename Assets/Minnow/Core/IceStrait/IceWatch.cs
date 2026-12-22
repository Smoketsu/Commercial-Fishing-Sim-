using System;
using Minnow.Icing;
using V = System.Numerics.Vector3;

namespace Minnow
{
    // Ice on the boat the crew is sailing. Watch.cs calls StepIce, ResetIce and StowTool. Tools that build without
    // this folder leave those calls out.
    public sealed partial class Watch
    {
        public IceField Ice { get; private set; }      // The ice aboard. Null on a trip without freezing weather.
        public readonly IceHand[] IceHands = new IceHand[6]; // Tools and strikes, by crew slot.
        public bool IceChanged;                        // An order was accepted since the runtime last sent the ice.
        public byte IceWash { get; private set; }      // Side the ice has put under water, as Bilge.Port or Bilge.Starboard. 0 for neither.
        public double IceSpray { get; private set; }   // 0..1 of the spray that can come aboard at the boat's place and heading.
        IceWeather iceSky;                             // Cold, wind and spray around the boat.
        double iceThrown;                              // The same as IceSpray, but not cut to 0 at the pier. Worked out once a second.
        int iceTick;
        readonly int[] nextSwing = new int[6];         // The iceTick each crew slot may strike again. Putting the mallet away does not shorten it.

        // Before a trip, after the boat is chosen. freezing: this trip's weather freezes spray to the boat.
        public void FitIce(bool freezing)
        {
            Ice = freezing ? new IceField(BoatIce.Plan) : null;
            iceSky = new IceWeather { AirC = -14, SeaC = -.5, Wind = 13, From = IceStrait.WindFrom, Rate = 18 };
            iceTick = 0; IceWash = 0; IceSpray = iceThrown = 0; IceChanged = true;
            Array.Clear(IceHands, 0, 6); Array.Clear(nextSwing, 0, 6);
        }
        partial void ResetIce() => FitIce(false);
        partial void StowTool(int slot) { if (slot >= 0) { IceHands[slot] = default; IceChanged = true; } }

        // A player's order. patch and revision: the ice they aimed at and the strikes it had taken on their screen.
        public Reply WorkIce(ulong id, IceAct act, int patch = 0, int revision = 0)
        {
            int i = Find(id);
            if (id == 0 || i < 0 || Ice == null) return Reply.Refused;
            var said = Judge(i, act, patch, revision);
            IceHands[i].Said = said;
            IceChanged = true;
            return said;
        }
        // Both hands are free and the person is on their feet.
        bool HandsFree(int i) => CrewRules.Available(Crew[i], Box.Owner, Line.User) && !Fishing.Busy(Crew[i].Id) && Crew[i].Patch == 0;
        Reply Judge(int i, IceAct act, int patch, int revision)
        {
            ref IceHand h = ref IceHands[i];
            var s = Crew[i];
            if (!HandsFree(i)) return Reply.Refused;
            switch (act)
            {
                case IceAct.TakeMallet:
                case IceAct.TakePusher:
                    if (h.Has) return Reply.Refused;
                    if (!BoatIce.AtRack(s.Pos)) return Reply.TooFar;
                    h = new IceHand { Has = true, Tool = act == IceAct.TakeMallet ? Tool.Mallet : Tool.Pusher, Since = 255 };
                    return Reply.Done;
                case IceAct.PutAway:
                    // shortcut: a tool goes straight back to the rack, change it if tools should lie on deck.
                    if (!h.Has) return Reply.Refused;
                    h = default;
                    return Reply.Done;
                case IceAct.Lower:
                case IceAct.Raise:
                    if (!h.Has || h.Tool != Tool.Pusher) return Reply.WrongTool;
                    h.Down = act == IceAct.Lower;
                    return Reply.Done;
                case IceAct.Strike:
                    if (!h.Has || h.Tool != Tool.Mallet) return Reply.WrongTool;
                    if (patch < 0 || patch >= Ice.Attached.Length) return Reply.Refused;
                    if (iceTick < nextSwing[i]) return Reply.TooSoon;
                    if (!BoatIce.InReach(s.Pos, s.Yaw, patch)) return Reply.TooFar;
                    h.Since = 0; nextSwing[i] = iceTick + IceTrial.Swing;
                    if ((ushort)Ice.Revision[patch] != (ushort)revision) return Reply.Gone; // Someone else broke this piece first.
                    var hit = Ice.Strike(patch);
                    return hit == Icing.Hit.Broke ? Reply.Broke : hit == Icing.Hit.Bare ? Reply.Bare : Reply.Choked;
            }
            return Reply.Refused;
        }

        partial void StepIce(Frame f)
        {
            if (Ice == null) return;
            float speed = Harbor.Speed(f);
            if (iceTick++ % 50 == 0)
            {
                // Land upwind stops the spray. A squall brings the most.
                float open = Region.Water is IceStrait strait ? strait.Exposure(f.Origin) : 1; // 0 behind land, 1 in the open.
                float storm = Risk.Spatial ? Risk.Plan(Fishing.TripSeed).Rain(f.Origin) : Risk.Storm ? 1 : 0;
                iceSky.Spray = open * (.6 + .4 * storm);
                iceSky.Wind = 13 + 9 * storm;
                iceThrown = iceSky.Thrown(f.Heading, speed);
            }
            // Nothing freezes on at the pier, so a crew never leaves with a load they did not earn.
            bool pier = Inlet.Range(f.Origin, Harbor.Berth) <= 40;
            IceSpray = pier ? 0 : iceThrown;
            if (!pier) Ice.Grow(iceSky, f.Heading, speed);
            for (int i = 0; i < 6; i++)
            {
                ref IceHand h = ref IceHands[i];
                if (!h.Has) continue;
                if (!HandsFree(i)) { StowTool(i); continue; } // Hands needed for something else.
                if (h.Since < 255) h.Since++;
                if (!h.Down || Crew[i].Pos.Y < -.5f) continue;
                V ahead = Motor.Wish(new Command { Yaw = Crew[i].Yaw, Z = 1 }); // Way the person faces, on deck.
                float pace = V.Dot(deckMotion[i], ahead); // m/s the blade moves forward.
                if (pace > .05f) Ice.Push(Crew[i].Pos.X + ahead.X * .95f, Crew[i].Pos.Z + ahead.Z * .95f, ahead.X, ahead.Z, pace);
            }
            Ice.Step(Math.Asin(-f.Direction(V.UnitX).Y), Math.Asin(f.Direction(V.UnitZ).Y));
            // Enough ice on one side puts that rail under, and water comes aboard slower than one pump clears it.
            double pull = Ice.Weigh().S; // kg m, positive to starboard.
            IceWash = (byte)(Math.Abs(pull) < BoatIce.Awash ? 0 : pull < 0 ? Bilge.Port : Bilge.Starboard);
            if (IceWash != 0 && iceTick % 2 == 0 && Risk.Enabled != 0 && Risk.End == Loss.None)
                if (IceWash == Bilge.Port) Risk.Water.Left++; else Risk.Water.Right++;
        }
        // Hands each ice load to the hull once: where it acts on deck, and kilograms.
        public void IceLoads(Action<V, float> give) =>
            Ice?.Visit((id, kg, s, f, u) => give(new V((float)s, (float)u, (float)f), (float)kg));

        // The picture for every screen. tick and sea: the host's clock and trip number.
        public IceState ShowIce(int tick, int sea)
        {
            var state = new IceState { Tick = tick, Sea = sea, Wash = IceWash, Spray = (byte)(100 * IceSpray), Freezing = IceSpray > .02 };
            Array.Copy(Ice.Attached, state.Attached, state.Attached.Length);
            Array.Copy(Ice.Cracked, state.Cracked, state.Cracked.Length);
            for (int i = 0; i < state.Revision.Length; i++) state.Revision[i] = (ushort)Ice.Revision[i];
            Array.Copy(Ice.Loose, state.Loose, state.Loose.Length);
            Array.Copy(IceHands, state.Hands, 6);
            return state;
        }
    }
}
