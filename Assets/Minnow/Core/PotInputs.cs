using System;

namespace Minnow.Pots
{
    public enum PotRun : byte { Live, Coordinated, NoGuide, Late, SetLive, SetScript }
    [Flags] public enum PotKeys : byte { None=0, Brake=1, Pull=2, Latch=4 }

    // A press at tick N is applied before the first substep of [N,N+1).
    public static class PotInputs
    {
        public const int SetTransfer=2264;
        public const int Brake=462, LateBrake=510, Release=729, Pull=601, Ease=653, Latch=905;
        public static PotKeys Example(int tick, PotRun run = PotRun.Coordinated)
        {
            if(run==PotRun.SetScript)
            {
                PotKeys cmd=0;
                if(tick>=40 && tick<240 || tick>=850 && tick<1150) cmd|=PotKeys.Pull;
                if(tick>=55 && tick<252 || tick>=1290 && tick<2290) cmd|=PotKeys.Brake;
                if(tick==1160) cmd|=PotKeys.Latch;
                if(tick>=SetTransfer) cmd|=Example(tick-SetTransfer+CrabHaulHost.Transition);
                return cmd;
            }
            if (run == PotRun.Live || run==PotRun.SetLive) return PotKeys.None;
            PotKeys v = 0;
            if (tick >= (run == PotRun.Late ? LateBrake : Brake) && tick < Release) v |= PotKeys.Brake;
            if (run != PotRun.NoGuide && tick >= Pull && tick < Ease) v |= PotKeys.Pull;
            if (tick == Latch) v |= PotKeys.Latch;
            return v;
        }

        public static bool CyclePassed(CrabHaulHost.Pose p) =>
            p.Done && p.Id==CrabHaulHost.PotId && p.Phase==SetPhase.Secured &&
            p.ReleasedAt>0 && p.ContactAt>p.ReleasedAt && p.SetAt>p.ContactAt &&
            p.CastAt>p.SetAt && p.HaulAt>p.CastAt && p.TransferAt>p.HaulAt &&
            p.TransferAt==SetTransfer && p.BrakeTick==SetTransfer+Brake-CrabHaulHost.Transition &&
            p.LowerTick==SetTransfer+Release-CrabHaulHost.Transition &&
            p.Tick==SetTransfer+850 && p.PeakRail==0 && p.Seated && p.Secured;

        public static int Edge(double seconds) => Math.Max(0, (int)Math.Ceiling(seconds * CrabHaulHost.Hz - 1e-7));
        public static PotKeys For(PotStation station, PotKeys keys) =>
            keys & (station == PotStation.Brake ? PotKeys.Brake : PotKeys.Pull | PotKeys.Latch);
    }

    // Reliable ordered input stream. Commands run in pairs, never inferred from a late frame.
    public sealed class PotPair
    {
        public const int Window = 32;
        public readonly CrabHaulHost Host;
        public readonly PotStation Local;
        public ulong Guest { get; private set; }
        readonly PotKeys[] local = new PotKeys[Window], remote = new PotKeys[Window];
        int brake, guide;
        public int LocalNext { get; private set; }
        public int RemoteNext { get; private set; }
        public bool Waiting => LocalNext <= Host.Tick || RemoteNext <= Host.Tick;
        public PotPair(int generation, ulong guest, PotStation station, bool fullCycle=false)
        {
            if (guest == 0) throw new ArgumentException("Guest must differ from host");
            Guest = guest;
            Local = station;
            Host = new CrabHaulHost(generation,false,fullCycle);
            Attach(guest);
        }

        public void Detach()
        {
            Host.Leave(Guest);
            Host.Leave(0);
            Guest = 0;
            LocalNext = RemoteNext = Host.Tick;
        }

        public void Attach(ulong guest)
        {
            if (guest==0) throw new ArgumentException("Host cannot be guest");
            if (brake!=0 && Guest!=0) throw new InvalidOperationException("Seat already occupied");
            Guest = guest;
            brake = Host.Claim(PotStation.Brake, Local == PotStation.Brake ? 0 : guest, Host.Generation, true);
            guide = Host.Claim(PotStation.Guide, Local == PotStation.Guide ? 0 : guest, Host.Generation, true);
        }

        public bool Enqueue(ulong sender, int generation, int tick, PotKeys value)
        {
            if (Guest==0 || generation != Host.Generation || (sender != 0 && sender != Guest) ||
                tick < Host.Tick || tick >= Host.EndTick || tick >= Host.Tick + Window) return false;
            bool mine = sender == 0;
            var role = mine ? Local : Local == PotStation.Brake ? PotStation.Guide : PotStation.Brake;
            if (tick != (mine ? LocalNext : RemoteNext) || PotInputs.For(role,value) != value) return false;
            (mine ? local : remote)[tick % Window] = value;
            if (mine) LocalNext++; else RemoteNext++;
            return true;
        }

        public bool Step()
        {
            if (Guest==0 || Waiting || Host.Complete) return false;
            int tick = Host.Tick;
            var keys = local[tick % Window] | remote[tick % Window];
            var pose = Host.Read();
            bool pull = (keys & PotKeys.Pull) != 0;
            bool latch = (keys & PotKeys.Latch) != 0 && !pull && (pose.Seated || pose.Phase==SetPhase.Feeding);
            return Host.Input(PotStation.Brake,Local == PotStation.Brake ? 0 : Guest,Host.Generation,
                              brake,tick+1,true,(keys & PotKeys.Brake)!=0)
                && Host.Input(PotStation.Guide,Local == PotStation.Guide ? 0 : Guest,Host.Generation,
                              guide,tick+1,true,pull,latch)
                && Host.Advance();
        }
    }
}
