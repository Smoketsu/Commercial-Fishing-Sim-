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

        // Nobody dies. A swimmer the crew never picks up is put back on deck after 35 seconds and can go on working.
        static void SwimmerReturns()
        {
            // danger: a trip with storms, or practice without any. crew: 1 is alone, 2 has a guest swimming as well.
            foreach(bool danger in new[]{true,false})
            for(int crew=1;crew<=2;crew++)
            {
                var w=new Watch();var cmd=new Command[6]; // cmd: no input from anyone.
                for(int i=0;i<crew;i++)w.Join((ulong)i+1);
                if(danger)w.StartTrip(6);
                for(int i=0;i<crew;i++){w.Act(i,ActionKey.Overboard,Dock());w.Crew[i].Patch=1;} // Each still holds a leak patch.
                int wet=0; // Ticks the last player spent in the water.
                for(int n=0;n<2000;n++)
                {
                    // The boat sails off at 6 m/s, faster than anyone swims.
                    var f=new Frame(new V(0,.8f,n*.12f),Quaternion.Identity,V.UnitZ*6,V.Zero,new V(0,.8f,n*.12f));
                    w.Tick(cmd,f,f,sea);
                    if(Danger.Wet(w.Crew[crew-1].Mode))wet++;
                }
                Check(wet==Danger.Exposure-1,"Time in the water");
                for(int i=0;i<crew;i++)
                    Check(w.Crew[i].Mode==Mode.Deck && w.Crew[i].Pos==Deck.Spawn(i) && w.Crew[i].Exposed==0 && w.Crew[i].Patch==0,"Not back on deck");
                Check(w.Living==crew && w.Risk.End==Loss.None,"The trip must go on");
                w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,Dock());
                Check(w.Pilot==1,"Back at work");
            }
        }

        // Dropping out in the water and joining again carries on the same count.
        static void SwimmerRejoins()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.StartTrip(6);
            var cmd=new Command[6];var f=Dock();
            w.Crew[1].Mode=Mode.Swim;w.Crew[1].Pos=f.World(new V(0,-2,-14));
            for(int n=0;n<Danger.Exposure-1;n++) w.Tick(cmd,f,f,sea);
            Check(w.Crew[1].Mode==Mode.Swim,"Back too early");
            var prior=w.ReleaseSeat(2); // prior: the guest's state, kept for their return.
            int slot=w.Join(3);prior.Id=3;w.Crew[slot]=prior;
            w.Tick(cmd,f,f,sea);
            Check(w.Crew[slot].Mode==Mode.Deck && w.Risk.End==Loss.None,"Rejoin clock");
        }

        // Alone, the captain can lock the course and leave the wheel.
        static void SoloCourse()
        {
            var w=new Watch();w.Join(1);w.StartTrip(6);
            var cmd=new Command[6];var f=Dock();
            w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,f);
            Check(w.Safety(1,SafetyAction.HoldCourse,w.Crew[0].Revision,f),"Hold course");
            w.Act(0,ActionKey.Use,f);w.Tick(cmd,f,f,sea);
            Check(w.Risk.Auto==1,"Course lost on release");
        }

        static void WreckLedger()
        {
            using var old=new OldPrices();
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
