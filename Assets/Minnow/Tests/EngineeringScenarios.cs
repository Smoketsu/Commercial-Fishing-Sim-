using System;
using V=System.Numerics.Vector3;
namespace Minnow
{
    public static partial class Scenarios
    {
        sealed class Rig
        {
            public readonly Watch W=new Watch();
            public readonly PowerTrial P=new PowerTrial(8);
            public BenchState S=>P.View;
            public readonly Command[] Keys=new Command[6];
            public readonly Frame Hull=new Frame(V.UnitY,System.Numerics.Quaternion.Identity,V.Zero,V.Zero,V.Zero);
            int sequence;
            public Rig()
            {
                W.Reset();W.Risk=new Danger{Enabled=1,Until=-5000};
                for(int i=0;i<3;i++){W.Join((ulong)i+1);Place(i,i);}
            }
            public void Place(int slot,int station)=>W.Crew[slot].Board(PowerTrial.Point(station)*new V(.77f,1,1));
            public SwitchRequest Message(int slot,int station,Switch key)=>new SwitchRequest{
                Actor=W.Crew[slot].Revision,Lease=S.Lease(station),Epoch=8,Station=station,Sequence=++sequence,Key=key};
            public bool Send(int station,Switch key,int seat=-1)
            {
                if(seat<0)seat=station;
                return P.Submit(W,W.Crew[seat].Id,Message(seat,station,key));
            }
            public void Step(int ticks=1)
            {
                for(int t=0;t<ticks;t++)
                {
                    P.Step(W);W.Tick(Keys,Hull,Hull,sea);
                    Check(S.Power.Used<=6,"Capacity");
                }
            }
        }
        static void PoweredWater()
        {
            var r=new Rig();var w=r.W;
            w.Risk.Water=new Bilge{Left=1500,Right=1500,Holes=3};
            Check(r.Send(1,Switch.Haul)&&r.Send(0,Switch.PumpOn)&&r.Send(0,Switch.Priority),"Simultaneous");
            r.Step(500);
            Check(w.Risk.Water.Total==3500 && r.S.Cut==0 && r.S.Turns==500,"Working but rising");
            w.Risk.Water.Holes=1;r.Step(500);Check(w.Risk.Water.Total==3000,"One hole");
            var b=new Bilge{Left=1500,Right=1500,Holes=3};
            for(int i=0;i<500;i++)b.Step();
            Check(b.Points==100 && b.Critical==1,"Threshold");
            for(int i=0;i<498;i++)b.Step();
            Check(!b.Sunk && b.Critical==499,"Too early");b.Step();Check(b.Sunk,"Exact grace");
        }
        static void BracedRepair()
        {
            var r=new Rig();var w=r.W;
            w.Risk.Water=new Bilge{Left=1500,Right=1500,Holes=3};
            r.Send(1,Switch.Haul);r.Send(0,Switch.Priority);r.Send(0,Switch.PumpOn);
            w.HatchOpen=true;w.Crew[2].Board(Deck.Hatch);
            bool Patch()=>w.Safety(3,SafetyAction.TakePatch,w.Crew[2].Revision,r.Hull);
            Check(Patch()&&!Patch(),"Patch single");
            w.Crew[2].Pos=Danger.Seam(1);
            r.Keys[2]=new Command{Panel=Plate.First,Keys=Buttons.Work};r.Step(20);
            Check(w.Crew[2].Repair==57 && w.Crew[2].Patch==0,"Partial");
            r.Keys[2].Keys|=Buttons.Brace;r.Step();Check(w.Crew[2].Repair==0,"Leaning stops the wrench");
            int ticks=0; // Until the port seam is dry.
            while(w.Risk.Water.Open(1) && ++ticks<600)
            {
                int before=w.Risk.Water.Total;RepairHand.Seal(ref r.Keys[2],w,2);r.Step();
                Check(w.Risk.Water.Total==before+(w.Risk.Water.Open(1)?1:-1),"Seal before inflow");
            }
            Check(w.Risk.Water.Holes==2,"Port sealed");
            int left=w.Risk.Water.Total;r.Keys[2]=default;
            r.Step(500);Check(w.Risk.Water.Total==left-500,"Residual water");
        }
        static void BatchRelay()
        {
            var r=new Rig();r.Send(1,Switch.Haul);r.Step(200);
            r.Send(0,Switch.Priority);r.Send(0,Switch.PumpOn);
            r.Send(2,Switch.Divert);r.Step();
            Check(r.S.Shed && r.S.Bypass==4 && r.S.Hopper==4,"Bypass");
            r.W.Leave(3);r.Step(299);Check(r.S.Cut==200 && r.S.Processor==0,"Handoff");
            Check(r.W.Join(9)==2,"Replacement");r.Place(2,2);
            // Switch the pump off at the boundary. Its previous grant expires on this same step.
            Check(r.Send(0,Switch.PumpOff) && r.Send(2,Switch.Inspect) && r.Send(2,Switch.Resume),"Deliberate restart");
            r.Step(199);Check(r.S.Cut==399 && r.S.CutBoxes==0,"Exact work");r.Step();
            Check(r.S.CompletedAge==700 && r.S.CutBoxes==1 && r.S.Cut==0,"700 tick trace");
        }
        static void OverloadRace()
        {
            foreach(int grace in new[]{75,150,250})
            {
                var b=new AuxBoard(grace);b.Resolve(Circuit.All^Circuit.Pump,false);
                for(int i=1;i<grace;i++)
                {
                    var s=b.Resolve(Circuit.All,false);
                    Check(s.Warning==i && s.NextTrip==Circuit.Cutter && s.Reason(Circuit.Pump)==SupplyStop.Waiting &&
                        s.Used==6 && s.Requested==8,"Denied motor");
                }
                var trip=b.Resolve(Circuit.All,false);
                Check(trip.Trips==Circuit.Cutter && trip.Units(Circuit.Pump)==2,"Trip tick");
                Check(b.Resolve(trip.Demand,false,0,Circuit.Cutter).Trips!=0,"Capacity reset");
                Check(b.Resolve(trip.Demand^Circuit.Pump,false,0,Circuit.Cutter).Trips==0,"Cold reset");
            }
            var r=new Rig();r.Send(1,Switch.Haul);r.Step();r.Send(0,Switch.PumpOn);
            r.Step(149);Check(r.W.Risk.Water.Pump==0,"No pump");r.Step();
            Check(!r.Send(0,Switch.TripReset) && r.S.Cut==150,"Premature breaker reset");
            r.Send(1,Switch.Brake);r.Step();Check(r.Send(0,Switch.TripReset),"Capacity recovered");r.Step();
            Check(!r.Send(2,Switch.Resume) && r.S.Cut==150,"Guard remains");
        }
        static void IsolationAndStop()
        {
            var r=new Rig();r.Step();
            Check(r.Send(0,Switch.Preview),"Preview");r.Step();Check(r.S.Ready && r.S.Brake && r.S.Power.Used==4,"No start");
            var stale=r.Message(1,1,Switch.Haul);
            r.Send(0,Switch.DriveOff);r.P.Obstruct();r.Send(0,Switch.CutOff);r.Step();
            r.Send(0,Switch.DriveOn);r.Send(0,Switch.CutOn);r.Step();
            Check(!r.P.Submit(r.W,2,stale) && r.S.Jam,"Old lever");
            Check(r.Send(2,Switch.ClearJam)&&r.Send(2,Switch.Inspect),"Service");
            var pending=r.Message(2,2,Switch.Resume);
            r.W.Threat.Harpooner=1;Check(!r.Send(0,Switch.Preview) && r.Send(0,Switch.Stop) && !r.P.Submit(r.W,3,pending),"Shared stop, also with the harpoon in hand");r.W.Threat.Harpooner=0;
            int ice=r.S.Ice;r.Step(400);
            Check(r.S.Ice==ice && r.S.FrozenAge<0 && !r.Send(0,Switch.ArmDrive),"No grade freeze or remote rearm");
            r.Send(2,Switch.ArmLine);r.Step(300-ice);
            Check(r.S.FrozenAge==700 && r.S.Brake && r.S.StopDrive,"Elapsed ice age");
            r.Send(1,Switch.ArmDrive);r.Send(1,Switch.Haul);r.Step();r.W.Leave(2);r.Step();
            Check(r.S.Brake && r.S.Operator==0 && r.S.Power.Units(Circuit.Winch)==0,"Lost drive");
        }
        static void PowerOwnership()
        {
            var r=new Rig();var w=r.W;var a=r.Message(0,0,Switch.Priority);
            Check(!r.P.Submit(w,2,a),"Wrong range");
            Check(r.P.Submit(w,1,a) && !r.P.Submit(w,1,a),"Duplicate");
            r.Place(2,0);Check(!r.Send(0,Switch.Normal,2),"Contested");
            w.Crew[0].Mode=Mode.Swim;r.Step();Check(r.Send(0,Switch.Normal,2),"Overboard");
            a=r.Message(2,0,Switch.PumpOn);a.Epoch--;Check(!r.P.Submit(w,3,a),"Epoch");
            a.Epoch++;a.Actor--;Check(!r.P.Submit(w,3,a),"Actor");
            w.Risk.End=Loss.Flood;int t=r.S.Tick;r.Step();Check(r.S.Tick==t && !r.Send(0,Switch.Preview,2),"Terminal");
        }
        static void ParkOrWait()
        {
            var r=new Rig();r.Send(1,Switch.Haul);r.Step(200);
            r.Send(0,Switch.PumpOn);r.Send(1,Switch.Brake);r.Step(200);
            Check(r.S.Brake && r.S.Power.Warning==0 && r.S.CutBoxes==1 &&
                r.S.Power.Units(Circuit.Pump)==2,"Finish while parked");
            r.Send(1,Switch.Haul);r.Step();
            Check(r.S.Brake && r.S.Power.Used==6,"Denied drive");
            r.Send(0,Switch.PumpOff);r.Step();
            Check(r.S.Brake && r.S.Turns==200,"No deferred drive");
            Check(r.Send(1,Switch.Haul),"Fresh lever");r.Step();Check(!r.S.Brake,"Fresh motion");
        }
        static void AgedCut()
        {
            var r=new Rig();r.Step(200);r.Send(2,Switch.HoldCut);
            r.Step(11799);Check(r.S.CutGrade==100,"First grade");
            r.Step();Check(r.S.CutGrade==80 && r.S.CutLot==1,"Four minutes");
            r.Step(12000);Check(r.S.CutGrade==50 && r.S.Cut==200,"Eight minutes");
            r.Send(2,Switch.Inspect);r.Send(2,Switch.Resume);r.Step(200);
            Check(r.S.CutBoxes==1 && r.S.CompletedAge==24200 && r.S.CutLot==2,"No refreshed age");
        }
        static void IntakeLimits()
        {
            var r=new Rig();var w=r.W;w.Throttle=.9f;r.Step(100);Check(w.Readings.Heat==0,"Throttle limit");
            w.Throttle=1;r.Step(9990);Check(w.Readings.Blocked==0,"Early fouling");
            r.Step(20);Check(w.Readings.Blocked!=0,"Foul");r.Step(2010);Check(w.Readings.Red==1,"Redline");
            w.Throttle=0;r.Step(416);Check(w.Readings.Red==1,"Latch");r.Step(1);
            Check(w.Readings.Red==0 && w.Readings.Blocked!=0,"Cool but blocked");
            w.HatchOpen=true;w.Crew[0].Board(Deck.Hatch);r.Keys[0].Panel=2;r.Step(250);
            Check(w.Readings.Clear==0 && w.Readings.Blocked!=0,"Waiting there clears nothing");
            for(int t=0;t<70;t++){RepairHand.Clear(ref r.Keys[0],w);r.Step();}
            Check(w.Readings.Blocked==0 && w.Readings.Heat==0,"Clear");
        }
    }
}
