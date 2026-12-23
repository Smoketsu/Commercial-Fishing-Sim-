using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void FloodRates()
        {
            var b=new Bilge{Holes=Bilge.Port};
            void Run(int steps) {for(int n=0;n<steps;n++) b.Step();}
            Run(1249);Check(!b.Slow,"Early slowdown");
            Run(1);Check(b.Points==50 && b.Slow && !b.Alarm && b.Right==0,"Single seam");
            var dry=Hydro.Centre(6400,0,0);
            var wet=Hydro.LoadedCentre(dry,6400,b,10);
            Check(wet.X<0 && wet.Z<0 && wet.Y<dry.Y,"Port list and stern trim");
            Run(750);Check(b.Alarm && b.Points==80,"Flood alarm");
            b.Pump=1;Run(50);Check(b.Points==79,"One seam under suction");
            b.Holes=3;Run(50);Check(b.Points==80,"Two seams under suction");
            b.Pump=0;b.Holes=0;Run(250);Check(b.Points==80,"Patch discarded water");
            b.Pump=1;Run(1500);Check(b.Total==0 && b.Left==0 && b.Right==0,"Overdraw");
            b.Left=5000;b.Pump=0;
            Run(499);Check(!b.Sunk && b.Critical==499,"Early sink");
            b.Pump=1;Run(1);Check(b.Critical==0,"Last tick recovery");
            b.Left=5000;b.Pump=0;Run(500);Check(b.Sunk,"Sink threshold");
        }

        static void SquallResponse()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.StartTrip(5);
            int start=w.Risk.Until;w.StartTrip(5);
            Check(start==w.Risk.Until && !w.Risk.Alert,"Replay forecast");
            var cmd=new Command[6];cmd[0].Keys=Buttons.Brace;
            var f=Dock(0,4);
            w.Risk=Danger.Start(5,true);w.Risk.Until=1;
            Check(w.Risk.Alert,"No alert");
            w.Tick(cmd,f,f,sea);
            Check(w.Risk.Storm && w.Risk.Water.Holes==3 && w.Crew[0].Mode==Mode.Deck &&
                w.Crew[1].Mode==Mode.Stagger,"Broadside or brace");
            w.StartTrip(5);w.Risk=Danger.Start(5,true);w.Risk.Until=1;
            var bow=new Frame(f.Origin,Quaternion.CreateFromAxisAngle(V.UnitY,MathF.PI/2),f.Velocity,V.Zero,f.Centre);
            w.Tick(cmd,bow,bow,sea);
            Check(w.Risk.Water.Holes==0 && w.Crew[1].Mode==Mode.Down,"Bow response");
            w.Reset();Check(w.Risk.Enabled==0 && w.Risk.Water.Total==0,"Pier restoration");
        }

        static void PatchRace()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.StartTrip(8);
            var cmd=new Command[6];var f=Dock();
            w.Risk.Water=new Bilge{Holes=3,Left=500,Right=500};
            for(int i=0;i<2;i++)
            {
                ref var s=ref w.Crew[i];s.Board(Deck.Hatch);
                if(i==0)
                {
                    Check(!w.Safety(s.Id,SafetyAction.PumpOn,s.Revision,f),"Closed cover");
                    w.Act(i,ActionKey.OpenHatch,f);
                    Check(!w.Safety(s.Id,SafetyAction.PumpOn,s.Revision-1,f) &&
                        w.Safety(s.Id,SafetyAction.PumpOn,s.Revision,f),"Stale pump");
                }
                Check(w.Safety(s.Id,SafetyAction.TakePatch,s.Revision,f),"Take patch");
                s.Board(Danger.Seam(Bilge.Port));
            }
            void Seal(int side) // Both players work until this side is dry.
            {
                for(int n=0;n<600 && w.Risk.Water.Open(side);n++)
                {
                    for(int i=0;i<2;i++)RepairHand.Seal(ref cmd[i],w,i);
                    w.Tick(cmd,f,f,sea);
                }
            }
            Seal(Bilge.Port);
            Check(w.Crew[0].Patch+w.Crew[1].Patch==1 && w.Risk.Water.Holes==2,"Double consumption");
            for(int i=0;i<2;i++)w.Crew[i].Board(Danger.Seam(Bilge.Starboard));
            Seal(Bilge.Starboard);
            Check(w.Risk.Water.Holes==0 && w.Risk.Water.Total>0 && w.Crew[0].Patch+w.Crew[1].Patch==0,"Seal remaining seam");
            cmd[0]=cmd[1]=default;
            for(int n=0;n<2000 && w.Risk.Water.Total>0;n++) w.Tick(cmd,f,f,sea);
            Check(w.Risk.Water.Total==0,"Pump dry");
        }

        static void ExposureRescue()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.StartTrip(3);
            var f=Dock();var cmd=new Command[6];
            ref var s=ref w.Crew[1];
            w.Crew[0].Board(new V(1.55f,0,-4.85f));
            for(int run=0;run<20;run++)
            {
                s.Mode=Mode.Swim;s.Pos=f.World(new V(0,-2.2f,-12));s.Exposed=1748;
                w.Line=new Ring{State=RingMode.Floating,Point=s.Pos+V.UnitY*1.3f};
                w.Act(1,ActionKey.Use,f);
                cmd[0].Keys=0;w.Tick(cmd,f,f,sea);
                Check(s.Mode==Mode.Towed && s.Exposed==1749,"Idle hook paused timer");
                cmd[0].Keys=Buttons.Reel;w.Tick(cmd,f,f,sea);
                Check(s.Exposed==1749 && w.Risk.Hauling==1,"Active haul did not pause exposure");
                for(int k=0;k<170;k++) w.Tick(cmd,f,f,sea);
                Check(s.Mode==Mode.Deck && s.Exposed==0 && w.Line.State==RingMode.Rack,"Reboard");
            }
        }

        static void LooseLoad()
        {
            var w=new Watch();w.Join(1);w.StartTrip(7);
            var f=Dock();var cmd=new Command[6];
            for(int i=0;i<3;i++)
            {
                w.Crew[0].Board(new V(0,0,-2));
                w.Box.Point=new V(-.42f,Tote.HalfHeight,-2);
                w.Box.Velocity=V.UnitX*(i==0 ? -3:3);
                cmd[0].Keys=i==1 ? Buttons.Brace:0;
                w.Tick(cmd,f,f,sea);
                Check(w.Crew[0].Mode==(i==2 ? Mode.Down:Mode.Deck),"Approaching load or brace");
            }
            Check(w.Box.Velocity.Length()<1 && w.Crew[0].Protected>0,"Repeated tote hit");
        }

        // A lost connection must not end the day at once when only ghosts are left aboard.
        static void LastSailorDrops()
        {
            // w: the host's crew. f: a boat at the dock. cmd: no input from anyone.
            var w=new Watch();var f=Dock();var cmd=new Command[6];
            // Seat 0 is the host's ghost and seat 1 is the last living guest.
            void Setup()
            {
                Array.Clear(w.Crew,0,6);w.Join(1);w.Join(2);w.StartTrip(6);
                w.Crew[0].Mode=Mode.Ghost;w.Tick(cmd,f,f,sea);
            }
            void Run(int ticks) {for(int n=0;n<ticks;n++) w.Tick(cmd,f,f,sea);}

            Setup();
            var prior=w.ReleaseSeat(2); // prior: the guest's state, kept for their return.
            w.Leave(2); // Sea Trial calls this again for the same guest.
            Run(Watch.RejoinTicks-1);
            Check(w.Risk.End==Loss.None,"Wiped while waiting for a reconnect");
            int slot=w.Join(3);prior.Id=3;w.Crew[slot]=prior;Run(Watch.RejoinTicks);
            Check(w.Risk.End==Loss.None && w.Living==1,"Reconnect did not save the day");
            w.Crew[slot].Mode=Mode.Ghost;Run(1);
            Check(w.Risk.End==Loss.Wipe,"Old wait delayed a real wipe");

            Setup();w.Leave(2);Run(Watch.RejoinTicks-1);
            Check(w.Risk.End==Loss.None,"Early wipe");
            Run(1);Check(w.Risk.End==Loss.Wipe,"Nobody returned");

            Setup();w.Leave(2);Setup();w.Crew[1].Mode=Mode.Ghost;Run(1);
            Check(w.Risk.End==Loss.Wipe,"Wait carried into the next day");
        }

        static void GhostWatch()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.StartTrip(6);
            var cmd=new Command[6];var f=Dock();
            ref var s=ref w.Crew[1];
            s.Mode=Mode.Swim;s.Pos=f.World(new V(0,-2,-14));
            for(int n=0;n<1749;n++) w.Tick(cmd,f,f,sea);
            Check(s.Mode==Mode.Swim,"Early exposure");
            var prior=w.ReleaseSeat(2);
            int slot=w.Join(3);prior.Id=3;w.Crew[slot]=prior;
            w.Tick(cmd,f,f,sea);
            Check(s.Mode==Mode.Ghost && w.Living==1 && w.Risk.End==Loss.None,"Rejoin clock");
            s.Pos=Deck.Pilot;w.Act(slot,ActionKey.Use,f);
            Check(w.Pilot==0 && !w.FishRequest(3,FishAction.Take,0,w.Fishing.A.Revision,f)
                && !w.HandleTote(3,ToteAction.Take,w.Box.Revision,f),"Ghost authority");
            w.Risk.Water.Holes=1;s.Pos=Danger.Seam(1);
            Check(w.Safety(3,SafetyAction.Signal,s.Revision,f) && s.Mark==Signal.Port &&
                !w.Safety(3,SafetyAction.Signal,s.Revision,f),"Ghost marker");
            cmd[1].Z=1;
            for(int n=0;n<200;n++) w.Tick(cmd,f,f,sea);
            Check(s.Mark==Signal.None && s.SignalTicks==200 && s.Pos.Z<=4.2f,"Bound ghost");
            w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,f);
            Check(w.Safety(1,SafetyAction.HoldCourse,w.Crew[0].Revision,f),"Last survivor");
            w.Act(0,ActionKey.Use,f);w.Tick(cmd,f,f,sea);
            Check(w.Risk.Auto==1,"Course lost on release");
            w.Crew[0].Mode=Mode.Swim;w.Crew[0].Exposed=1749;w.Tick(cmd,f,f,sea);
            Check(w.Risk.End==Loss.Wipe,"No living crew");
        }

        static void WreckLedger()
        {
            foreach(var loss in new[]{Loss.Wipe,Loss.Flood})
            {
                var p=Staff(2);var t=new Trip();t.Land();t.PackBox(1);
                t.w.Crew[1].Board(Deck.Pad(0));Check(t.Ask(1,FishAction.Stow,-1),"Secure");
                t.Land();
                Check(p.Depart(1,p.Book.Revision),"Sign");
                ReturnToBuyer(p);
                while(p.Left>1) p.Tick(default);
                Check(p.Tick(t.w.Fishing,loss) && !p.Tick(t.w.Fishing,loss) &&
                    !p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),t.w.Fishing),"Repeated tow");
                var b=PortCodec.ReadReport(PortCodec.Report(p.Book));
                Check(b.Last.Disaster==loss && !b.Last.Late && b.Last.Deposited==2 && b.Last.Gross==0 &&
                    b.Banked==0 && b.Cash==200 && b.Last.Ticks==Harbor.DayTicks,"Paid wreck");
                Check(p.Pay(1,p.Book.Revision,new[]{0,0}) && p.Depart(1,p.Book.Revision) &&
                    p.Book.Last.Day==2 && p.Book.Target==840,"Deadline moved");
            }
        }
    }
}
