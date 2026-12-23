using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public struct Instruments
    {
        // Operators and contact are one-based. Zero means unoccupied / no target.
        public byte Heat,Blocked,Red,Clear,Forecast,Engineer,Navigator,Contact,Confidence,Buoy;
        public static readonly V FloatPoint=new V(6,0,-12);
        public static float Depth(int index)=>index==0 ? 9:index==1 ? 12.5f:14;
        public static float Reach(int rank)=>2.5f+.5f*rank;
        public static bool Detect(Frame f,V centre,int index,int wide,int deep)
        {
            V d=Fishery.Flat(centre-f.Origin);
            if(d.Length()>55 || Depth(index)>12*(1+.05f*deep)) return false;
            float angle=MathF.Atan2(d.X,d.Z)*57.29578f;
            float cone=Harbor.Speed(f)<=5 ? 64+5*wide:38;
            return d.Length()<4 || MathF.Abs(Danger.Delta(angle,f.Heading))<=cone/2;
        }
    }

    public sealed partial class Watch
    {
        public readonly Duty[] Duties=new Duty[6];
        public Instruments Readings;
        float heat;
        int soundTicks,cleanTicks;
        ulong sounder,cleaner;
        int Rank(int i,Talent skill)=>i<0 ? 0:Duties[i]?.Skills.Bonus(skill)??0;
        bool Equipped(int i,Gear item)=>i>=0 && Duties[i]?.Skills.Has(item)==true;
        public int DockRank=>Pilot==0 ? 0:Rank(Find(Pilot),Talent.SoftDock);
        // Ticks in the water before crew slot i is put back on deck. The coat makes that 5 seconds sooner.
        public int ExposureLimit(int i)=>Danger.Exposure-(Equipped(i,Gear.Coat) ? 250:0);
        void ResetWork()
        {
            Array.Clear(Duties,0,6);
            markedBy=null;markUntil=0;
            Readings=default;heat=0;cleanTicks=soundTicks=0;cleaner=sounder=0;
        }
        void ReleaseWork(int slot)
        {
            // A replacement can arrive before the next simulation step.
            if(Readings.Navigator==slot+1)
            {
                Readings.Navigator=Readings.Contact=Readings.Confidence=0;
                Mate?.Release();sounder=0;soundTicks=0;
            }
            if(Readings.Engineer==slot+1)
            {
                Readings.Engineer=Readings.Clear=Readings.Forecast=0;
                cleaner=0;cleanTicks=0;
            }
        }
        void Assist(Signal signal)
        {
            for(int k=0;k<Crew.Length;k++)
                if(Crew[k].Id!=0 && Crew[k].Mode==Mode.Ghost && Crew[k].Mark==signal)
                    Duties[k]?.Credit(Contribution.Signal);
        }
        // Hold N at the chart or service hatch to monitor. B works the intake
        // or uses the pot hook on the empty practice buoy. Never trust a claimed station.
        void StepWork(Command[] input,Frame f)
        {
            int nav=-1,eng=-1;
            for(int i=0;i<Crew.Length;i++)
            {
                var s=Crew[i];
                if(s.Id==0) continue;
                var c=input[i];
                bool free=CrewRules.Available(s,Box.Owner,Line.User) && !Fishing.Busy(s.Id);
                bool chart=free && c.Panel==1 && Deck.Nearby(s.Pos,s.Mode,Cargo)==Fixture.Chart;
                bool panel=free && c.Panel!=0 && HatchOpen && Danger.AtLocker(s.Pos);
                if(chart && (nav<0 || sounder==s.Id)) nav=i;
                if(panel && (eng<0 || cleaner==s.Id)) eng=i;
                if(free && c.Panel==2 && Readings.Buoy==0 && MathF.Abs(s.Pos.X)>1.3f &&
                    Fishery.Flat(f.World(s.Pos)-Instruments.FloatPoint).Length()<=Instruments.Reach(Rank(i,Talent.BuoyHook)))
                    Readings.Buoy=1;
            }
            // Resolve both claims before awarding time. A higher slot can
            // retain control even if a lower slot also holds N.
            for(int i=0;i<Crew.Length;i++)
            {
                var s=Crew[i];
                if(s.Id==0 || Duties[i]==null) continue;
                var c=input[i];
                bool monitor=i==nav || (i==eng && (heat>0 || Risk.Water.Total>0)) ||
                    (s.Mode==Mode.Helm && c.Panel==1 && Harbor.Speed(f)>.5f);
                bool gear=Fishing.Owned(s.Id)>=0 && (c.Has(Buttons.Reel) || c.Has(Buttons.Ease));
                bool moving=s.Mode==Mode.Helm ? MathF.Abs(c.X)+MathF.Abs(c.Z)>.1f :
                    s.Mode==Mode.Deck && s.Velocity.LengthSquared()>.04f;
                bool work=s.Mode==Mode.Ghost ? s.Mark!=Signal.None : (moving || monitor || gear ||
                    s.Repair>0 || (c.Has(Buttons.Reel) && Risk.Hauling!=0));
                Duties[i].Observe(s.Mode==Mode.Ghost,i==eng);
                if(!Harbor.Inside(f)) Duties[i].Step(work);
                else Duties[i].BreakObservation();
            }
            Scan(nav,f);
            Engine(eng,eng>=0 && input[eng].Panel==2);
        }
        void Scan(int i,Frame f)
        {
            Readings.Navigator=(byte)(i+1);
            if(Mate!=null)
            {
                // With nobody at the chart table, the sonar runs for whoever drives, with their own training.
                // The table stays free: Readings.Navigator is still 0.
                if(i<0 && Pilot!=0)i=Find(Pilot);
                sounder=i<0?0:Crew[i].Id;
                Mate.Scan(Grounds,f,sounder,Rank(i,Talent.WideSweep),Rank(i,Talent.DeepScan),Rank(i,Talent.FishSign));
                Readings.Contact=0; // Dynamic contacts use versioned plot commands only.
                Readings.Confidence=Mate.Display.Focus.Progress;
                return;
            }
            int hit=-1;
            float best=56;
            if(i>=0)
            {
                for(int k=0;k<Fishing.SchoolCount;k++)
                {
                    V centre=Fishing.Centre(k);
                    float range=Fishery.Flat(centre-f.Origin).Length();
                    if(range<best && Instruments.Detect(f,centre,k,Rank(i,Talent.WideSweep),Rank(i,Talent.DeepScan)))
                    {hit=k;best=range;}
                }
            }
            ulong id=i<0 ? 0:Crew[i].Id;
            if(hit<0 || sounder!=id || Readings.Contact!=hit+1) soundTicks=0;
            sounder=id;
            Readings.Contact=(byte)(hit+1);
            int need=150-15*Rank(i,Talent.FishSign);
            if(hit>=0 && soundTicks<need) soundTicks++;
            Readings.Confidence=(byte)(100*soundTicks/need);
        }
        void Engine(int i,bool clearing)
        {
            ulong id=i<0 ? 0:Crew[i].Id;
            if(id!=cleaner || !clearing || Readings.Blocked==0) cleanTicks=0;
            cleaner=id;
            Readings.Engineer=(byte)(i+1);
            int need=250-25*Rank(i,Talent.ClearIntake);
            if(clearing && Readings.Blocked!=0 && ++cleanTicks>=need)
            {
                cleanTicks=0;Readings.Blocked=0;heat=MathF.Max(0,heat-45);
                Duties[i]?.Credit(Contribution.Intake);
            }
            Readings.Clear=(byte)(cleanTicks*100/need);
            float rate=Throttle>.9f ? (Readings.Blocked!=0 ? 1.6f:1):
                MathF.Abs(Throttle)<.1f ? -3*(1+.08f*Rank(i,Talent.ColdStart)):-.8f;
            heat=Math.Clamp(heat+rate*Motor.Dt,0,100);
            if(heat>=70) Readings.Blocked=1;
            if(heat>=100) Readings.Red=1;
            if(heat<75) Readings.Red=0;
            Readings.Heat=(byte)heat;
            float seconds=rate<=0 ? float.PositiveInfinity:(100-heat)/rate;
            Readings.Forecast=(byte)(seconds<=Rank(i,Talent.EarlyWarning)*5 ? MathF.Ceiling(seconds):0);
        }
    }
}
