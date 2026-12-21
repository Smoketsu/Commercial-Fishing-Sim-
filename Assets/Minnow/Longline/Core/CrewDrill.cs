using System;
namespace Minnow.Longline
{
    // Each process runs its own copy using only its received public snapshots.
    // No state mutations or direct server commands. Times are simulation ticks.
    public sealed class CrewDrill
    {
        public bool Hold, Neutral, Brake, Relief, Left, Rejoined, Steady, Complete;
        public bool Disconnect;
        public float Forward, Yaw = -90;
        int brakeTick, lastTick = -1, nextCommand, reliefTick, neutralTick, stageTick;
        Stage stage;
        public bool Passed(Set s) => Hold && Neutral && Brake && Relief && Left && Rejoined && Steady &&
            s.Stage == Stage.Done && s.Returned == 6 && s.Lost == 0 && s.Count(Cargo.Iced) == 3 &&
            s.Driver == 0 && s.Drive == Drive.Brake;

        public Act Read(Set s, int seat)
        {
            Disconnect = false;
            if (s.Tick <= lastTick) return Act.None;
            lastTick = s.Tick;
            if (stage != s.Stage) { stage = s.Stage; stageTick = s.Tick; }
            var guest = s.Crew[2];
            bool host = seat == 1;
            bool running = s.Driver != 0 && s.Drive >= Drive.Slow;
            if (s.Next == 1 && stage == Stage.Haul)
            {
                if (s.HoldSeat == 2 && s.Requesting)
                {
                    Hold = true;
                    if (!Neutral && s.Drive == Drive.Neutral) { Neutral = true; neutralTick = s.Tick; }
                }
                if (!Brake && Neutral && s.Drive == Drive.Brake && !s.Requesting) { Brake = true; brakeTick = s.Tick; }
                if (Brake && s.Driver == 2 && running && s.Feed > 0 && s.Load > 0 && !Relief)
                { Relief = true; reliefTick = s.Tick; }
                if (Relief && host && !guest.Online && s.Drive == Drive.Brake && s.Driver == 0) Left = true;
                if (Relief && !host && !Left && s.Tick - reliefTick >= 20 && s.Driver == 2 && s.Load > 0)
                { Disconnect = Left = true; return Act.None; }
                if (Left && guest.Online && guest.Lease > 1 && s.Drive == Drive.Brake && s.Driver == 0)
                    Rejoined = true;
            }
            if (stage == Stage.Rail && s.Next == 5 && guest.Gesture == Act.Steady)
                Steady = true;
            if (stage == Stage.Done && s.Call == Call.Ping && guest.Gesture == Act.Ping &&
                guest.GestureTick >= s.Crew[1].GestureTick && Passed(s)) Complete = true;
            Forward = 0;
            if (!host)
            {
                // Walk between unobstructed positions along z=5.23, facing the work.
                bool table = s.Carry(2) != null || s.At(Cargo.Table) != null;
                Yaw = table ? 90 : -90;
                if (table ? guest.Pos.X < .12f : guest.Pos.X > -.78f) Forward = 1;
            }
            if (s.Tick < nextCommand || Complete || !guest.Online) return Act.None;
            Act act = host ? Operator(s) : Hand(s);
            if (act != Act.None) nextCommand = s.Tick + 12;
            return act;
        }

        Act Operator(Set s)
        {
            if (stage == Stage.Soak && s.Tick >= BottomWatch.HaulTick) return Act.PickA;
            if (stage == Stage.Picked) return Act.Thread;
            if (stage == Stage.Haul && s.At(Cargo.Tray) == null)
            {
                if (s.Next == 1)
                {
                    if (s.Requesting && s.Drive >= Drive.Slow && s.Tick - s.Crew[2].GestureTick >= 18) return Act.Neutral;
                    if (Neutral && s.Requesting && s.Tick - neutralTick >= 30) return Act.Brake;
                    if (Hold && !Rejoined) return Act.None;
                    // Wait for the returning guest to acknowledge seeing the latched brake.
                    if (Rejoined && s.Crew[2].Gesture != Act.Ping) return Act.None;
                }
                if (s.Drive == Drive.Brake) return Act.Run;
            }
            if (s.Tick - stageTick < 24) return Act.None;
            if (stage == Stage.Rail)
            {
                if (s.Next == 5 && !Steady) return Act.None;
                return s.Current.Reserved ? Act.Support : Act.Unhook;
            }
            if (stage == Stage.Supported) return Act.Unhook;
            if (stage == Stage.Tail && s.Count(Cargo.Iced) == 3) return Act.Stow;
            return Act.None;
        }

        Act Hand(Set s)
        {
            if (s.Next == 1 && stage == Stage.Haul)
            {
                if (!Hold && s.Driver == 1 && s.Feed > 0) return Act.Ping;
                if (Brake && s.Tick - brakeTick >= 25 && !Relief && s.Drive == Drive.Brake) return Act.Slow;
                if (Rejoined && s.Drive == Drive.Brake && s.Crew[2].Gesture != Act.Ping) return Act.Ping;
            }
            if (Forward > 0) return Act.None;
            if (s.At(Cargo.Tray) != null && s.Carry(2) == null) return Act.LiftTray;
            if (s.Carry(2) != null) return Act.Lay;
            if (s.At(Cargo.Table) != null) return Act.Ice;
            if (stage == Stage.Rail && s.Next == 5 && !Steady) return Act.Steady;
            if (stage == Stage.Done && Passed(s)) return Act.Ping;
            return Act.None;
        }
    }
}
