using static System.Math;

namespace Minnow.Pots
{
    public enum SetPhase : byte
    {
        HaulOnly, Ready, Tilting, Rolling, Released, Sinking, Settling, Set,
        Casting, Recovering, Feeding, Gate, Power, Hauling, Landing, Secured
    }

    // Server-side transverse trial. Keep the same cage, bridle and measured rest position
    // when passing from deck coordinates into the pickup solver's bottom-relative frame.
    public sealed class CrabSet
    {
        public const double Bed = 22.06, Rest = .45 - Bed, Hinge = 4.56;
        public const int Timeout = 6000;
        public SetPhase Phase { get; private set; } = SetPhase.Ready;
        public int ReleasedAt = -1, ContactAt = -1, SetAt = -1, CastAt = -1, HaulAt = -1;
        public bool Picking => SetAt >= 0;
        public bool Transfer => Picking && pickup.stage == Stage.Haul && pickup.paid <= 7.19;
        public bool BrakeReady;
        readonly Pickup pickup;
        double s=3.1, z=1.30, a, speed, travel, tilt, vx, vz, spin, airborne, paid=2.45;
        double contactAngle, contactAge, markerX=Hinge, markerZ=1.32, markerF=1.55;
        double wet;
        bool feeding;
        const double Step=.001;
        public CrabSet(Pickup model) { pickup=model; }

        static double Ease(double x) { x=Max(0,Min(1,x)); return x*x*(3-2*x); }
        static double Blend(double x,double y,double u) => x+(y-x)*u;
        void Roll(int tick, bool lift, bool clear)
        {
            // Both seats must agree until the stops retract. After that gravity owns the slide.
            if(Phase!=SetPhase.Rolling)
            {
                tilt=Min(.34,Max(0,tilt+Step*(lift && clear ? .173 : -.215)));
                Phase=tilt==0 ? SetPhase.Ready : tilt<.34 ? SetPhase.Tilting : SetPhase.Rolling;
            }
            if(Phase==SetPhase.Rolling)
            {
                speed+=Step*9.81*(Sin(tilt)-.055*Cos(tilt));
                travel+=Step*speed;
            }
            a=-tilt;
            double dx=travel-1.46;
            // Raise the pivot to the rail crown before the load starts moving.
            s=Hinge+dx*Cos(a)-.45*Sin(a);
            z=.85+.21*Ease(tilt/.34)+dx*Sin(a)+.45*Cos(a);
            if(travel<1.49)return;
            ReleasedAt=tick+1;
            vx=speed*Cos(a); vz=speed*Sin(a);
            Phase=SetPhase.Released;
        }

        void Sink(int tick)
        {
            airborne+=Step;
            tilt=Max(0,tilt-.215*Step);
            double u=Ease((airborne-.78)/.35);
            markerX=Blend(Hinge+2.68*airborne,6.76,u);
            markerF=Blend(1.55-1.72*airborne,-.13,u);
            markerZ=Blend(1.32+2.25*airborne-4.905*airborne*airborne,
                          Pickup.Wave(2.26,-.13,airborne)+.10*Sin(airborne*6)*Exp(-airborne),u);
            if(ContactAt<0)
            {
                double wave=Pickup.Wave(s-4.5,0,airborne);
                wet=Ease((wave-z+.58)/1.16);
                if(wet>.5) Phase=SetPhase.Sinking;
                double drift=vx-.115;
                vx-=Step*wet*.92*drift*Abs(drift);
                vz+=Step*(-9.81+wet*(1.86-1.655*vz*Abs(vz)));
                spin+=Step*(-.66*(1-wet)+wet*(-6*a-2.5*spin+.39*Sin(1.75*airborne)));
                s+=vx*Step; z+=vz*Step; a+=spin*Step;
                if(z-Corner(a)<=-Bed)
                {
                    ContactAt=tick+1;
                    Phase=SetPhase.Settling;
                    contactAngle=a;
                    z=Corner(a)-Bed;
                }
            }
            else
            {
                contactAge+=Step;
                a=contactAngle*Exp(-6*contactAge)*Cos(10*contactAge);
                z=Corner(a)-Bed+.064*Abs(Sin(12*contactAge))*Exp(-6*contactAge);
                vx*=Exp(-6*Step); s+=vx*Step;
            }

            // Pay out extra scope for the recovery block as the cage descends.
            double ds=s-markerX, du=z+.95-markerZ;
            double distance=Sqrt(ds*ds+du*du+markerF*markerF);
            paid=Max(paid,Max(distance+.22,26.47*Ease((1.5-z)/23.05)));
        }
        static double Corner(double angle) => .45*Cos(angle)+1.03*Abs(Sin(angle));

        public void Advance(int tick,bool power,bool guide,bool feed)
        {
            if(!Picking)
            {
                for(int j=0;j<20;j++)
                {
                    if(ReleasedAt<0) Roll(tick,power,guide);
                    else Sink(tick);
                }
                if(contactAge>=1.20)
                {
                    Phase=SetPhase.Set; SetAt=tick+1;
                    pickup.FromSet(s-4.5,z+Bed,a,paid,airborne);
                }
                return;
            }
            if(Phase==SetPhase.Feeding && feed) feeding=true;
            var order=new Order {
                cast=guide && Phase==SetPhase.Set, aimF=-1.28, retrieve=guide,
                feed=feeding,close=feeding,arm=power,drive=power?1:0
            };
            for(int i=0;i<20;i++) pickup.Step(order);
            switch(pickup.stage)
            {
                case Stage.Drift: Phase=SetPhase.Set; break;
                case Stage.Cast:
                case Stage.Find: if(CastAt<0) CastAt=tick+1; Phase=SetPhase.Casting; break;
                case Stage.Hooked: Phase=SetPhase.Recovering; break;
                case Stage.Rail: Phase=SetPhase.Feeding; break;
                case Stage.InGroove: Phase=SetPhase.Gate; break;
                case Stage.Locked:
                case Stage.Lifting: Phase=SetPhase.Power; break;
                default:
                    if(HaulAt<0) HaulAt=tick+1;
                    Phase=SetPhase.Hauling; break;
            }
        }

        public void Fill(ref CrabHaulHost.Pose p)
        {
            p.Phase=Phase; p.Tilt=tilt;
            p.WaveTime=Picking?pickup.WaveTime:airborne;
            p.ReleasedAt=ReleasedAt; p.ContactAt=ContactAt; p.SetAt=SetAt;
            p.CastAt=CastAt; p.HaulAt=HaulAt;
            p.BuoyS=markerX; p.BuoyU=markerZ; p.BuoyF=markerF;
            if(!Picking)
            {
                p.S=s; p.U=z; p.Angle=a; p.Paid=paid; p.Immersion=wet;
                p.EyeS=s-.7*Sin(a); p.EyeU=z+.7*Cos(a)+.25*Ease(airborne);
                p.HookS=4.8; p.HookU=1.64;
            }
            else
            {
                p.BuoyS=4.5+pickup.bx; p.BuoyU=pickup.bz; p.BuoyF=pickup.bf;
                p.GaffS=4.5+pickup.hx;p.GaffU=pickup.hz;p.GaffF=pickup.hf;
                p.Feed=pickup.feed; p.Gate=pickup.gate;
            }
        }
    }
}
