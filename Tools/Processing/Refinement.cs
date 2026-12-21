using System;
using System.Linq;
using Minnow;
using Minnow.Processing;
using static Minnow.Processing.Station;
using V = System.Numerics.Vector3;

partial class Test
{
    static void Refinement()
    {
        Assert(KnifeGuide.Complete(0, 3) && KnifeGuide.Complete(5, -78));
        Assert(!KnifeGuide.Complete(80, -15) && !KnifeGuide.Complete(2, 89) && !KnifeGuide.Complete(8, -56));
        var split = new Test(true, 6);
        split.Offer(1, 4, Kind.Cod);
        split.Tip(1);
        split.Act(Work.Draw, A, 5, ok:false);
        split.Act(Work.Draw, A, 2);
        split.Act(Work.Draw, A, 2, 1);
        Assert(split.l[A].Count == 0 && split.l[Tray0].Count == 2 && split.l[Tray1].Count == 2);
        split.Act(Work.Feed, Sorter);
        split.Act(Work.Lay, Table, seat:1);
        split.Advance(600);
        Assert(split.l.Wear == 20 && split.l[Table].Count == 2 && split.l.Aboard == 4);
        split.Advance(500);
        Assert(split.l.Wear == 20, "no idle wear");
        var slow = new Test(true);
        slow.Act(Work.Pace, Brake);
        slow.Act(Work.Pump, Pump);
        slow.Feed(1);
        slow.Advance(600);
        Assert(!slow.l.Drives[1].Trip && slow.l.Drives[1].Elapsed == 200);
        slow.Advance(400);
        Assert(slow.l.Wear == 13 && slow.l.Drives[1].Completed == 1);
        var fast = new Test(true);
        fast.Feed(1);
        fast.Advance(600);
        Assert(fast.l.Wear == 40 && fast.l.Drives[1].Completed == 1);
        fast.Feed(2);
        fast.Advance(600);
        Assert(fast.l.Debris && fast.l.Wear == 80);
        fast.Feed(3);
        fast.Advance(399);
        Assert(!fast.l.Jam);
        fast.Advance(1);
        Assert(fast.l.Jam && fast.l.Drives[1].Elapsed == 199);
        Console.WriteLine("PASS  tap, guided stroke, split 2+2, half-load 20%, fast 40%, steady 13% under pump, warned jam");
        foreach (bool big in new[]{true,false})
        {
            var pad = Fishery.Flat(Line.Point(big, Pad));
            Assert(Line.AtStow(big, pad, 0) && !Line.AtStow(big, pad + V.UnitX, 0));
            Assert(!Line.AtStow(big, pad, big ? 12 : 6));
        }
        SixSeat(false);
        SixSeat(true);
    }

    // Host command and snapshot regression. Scripted positions, no transport or video claims.
    static void SixSeat(bool powered)
    {
        var d = new Drill(true, 7, true);
        for (ulong i = 1; i <= 6; i++) d.Join(i);
        var actions = new int[6];
        int seq = 0;
        void Step(int n)
        {
            while (n-- > 0) d.Step();
        }
        void Send(int seat, Work job, Station station, int arg = 0, int? expected = null, Cause outcome = Cause.OK)
        {
            V at = d.View.Point(station);
            V pos = Fishery.Flat(at) + V.UnitX * (at.X < 0 ? .82f : -.82f);
            if (station == Pad) pos = Fishery.Flat(at) + V.UnitZ * .26f;
            d.Watch.Crew[seat].Board(pos);
            d.Project();
            var snapshot = new Picture();
            Assert(Read(snapshot, Image(d.View)));
            var gap = at - (pos + V.UnitY * 1.61f);
            float yaw = MathF.Atan2(gap.X,gap.Z) * 57.29578f;
            float pitch = MathF.Atan2(-gap.Y, Fishery.Flat(gap).Length()) * 57.29578f;
            int token = expected ?? snapshot.RevisionFor(job,station);
            var cause = d.Apply((ulong)seat+1, 7, ++seq, token, snapshot.HoldRev, job, station, arg, yaw, pitch);
            Assert(cause == outcome, $"{seat} {job} at {station} got {cause} wanted {outcome}");
            if (cause == Cause.OK) actions[seat]++;
            Assert(d.Apply((ulong)seat+1,7,seq,token,snapshot.HoldRev,job,station,arg,yaw,pitch)==Cause.Stale);
            Assert(d.Line.Total == d.Line.Aboard + d.Line.Wet + d.Line.Delivered + d.Line.Lost);
            Step(3);
        }
        Step(300);
        for (int k=0;k<6;k++)
        {
            int Seat(int s) => (k+s)%6;
            Station well = k%2==0 ? A : B;
            Send(Seat(0),Work.Draw,well,4);
            if (powered)
            {
                if (d.View.Wear >= 70)
                {
                    Send(Seat(1),Work.Stop,Cutter);
                    Send(Seat(1),Work.Clear,Cutter);
                    Send(Seat(1),Work.Run,Cutter);
                }
                if (d.View.Ice == 0) Send(Seat(2),Work.Refill,Icer);
                Send(Seat(0),Work.Feed,Sorter);
                Step(900);
            }
            else
            {
                Send(Seat(0),Work.Lay,Table);
                Send(Seat(1),Work.Sweep,Table,1);
                int token = d.View.CodVersion;
                // Open a different station while the processor is dragging.
                if (k==0) Send(Seat(3), Work.Lid,Chest);
                Send(Seat(2),Work.Stroke,Cod,0,token);
                Send(Seat(4),Work.Stroke,Cod,0,token,Cause.Stale);
                for (int j=1;j<4;j++) Send(Seat(2),Work.Stroke,Cod,j);
                int old = d.View.CodVersion;
                Send(Seat(3),Work.Collect,Cod);
                Send(Seat(4),Work.Stroke,Cod,2,old,Cause.Stale);
                Send(Seat(3),Work.Deposit,Chest);
                Send(Seat(4),Work.Ice,Chest);
            }
            var exit = powered ? Output : Chest;
            Send(Seat(4),Work.Seal,exit);
            Send(Seat(5),Work.Lift,exit);
            Send(Seat(5),Work.Stow,Pad);
            Step(140);
        }
        Assert(actions.All(n=>n>0) && d.Line.Delivered==24 && d.Line.Slots==6 && d.Line.Stowed==120000);
        Assert(d.Line.Lost==0 && d.Line.Aboard==0);
        Console.WriteLine($"PASS  six scripted seats {(powered?"powered":"manual")}, accepted actions {string.Join("/",actions)}, 24 cod / 6 boxes / $1200, zero loss");
    }
}
