using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    public partial struct Fishery
    {
        /// <summary>Fish on their way to the ice chest: swung aboard, loose, in hands or in the air. Each has a place in the tub promised to it. One nobody buys never goes there, so it is left out.</summary>
        public int Pending
        {
            get {int count=0;for(int i=0;i<6;i++) if(At(i).Handling && RodFish.Sells(Kind(At(i)))) count++;return count;}
        }
        public bool CanLift=>Hold.Room && Hold.Count+Pending<4;
        public static bool CanGrab(V feet,Rod r,int cargo)
        {
            if(r.Phase!=RodPhase.Loose || V.DistanceSquared(feet,r.Point)>1.18f*1.18f) return false;
            for(int k=1;k<6;k++)
                if(Deck.Blocked(V.Lerp(feet,r.Point,k/6f),.2f,cargo,.025f)) return false;
            return true;
        }
        public int ClosestFish(V feet,int cargo)
        {
            int best=-1;
            for(int n=0;n<6;n++)
                if(CanGrab(feet,At(n),cargo) && (best<0 || V.DistanceSquared(feet,At(n).Point)<V.DistanceSquared(feet,At(best).Point)))
                    best=n;
            return best;
        }
    }

    // The parked rail retains the hook ID and reservation until deposit or escape.
    // Point changes from a world mouth to a deck-local centre on Lift and back
    // to world space during Thrown. The host
    // alone needs the velocities. Observers can join from phase, timer and point.
    public sealed partial class Watch
    {
        readonly V[] deckSpeed=new V[6];
        // Host only. Grip and flight timers restart during handoffs. Exposure never does.
        readonly int[] firstAir=new int[6];
        readonly ushort[] looseAge=new ushort[6];
        void Swing(ref Rod r,int n)
        {
            looseAge[n]=0;Claim(r.Owner,CatchKind.Rod); // It may be the day's best.
            firstAir[n]=Fishing.Hold.Clock+1; // zero means no swing (direct rehearsal injection)
            int sign=n<3 ? -1:1;
            r.Give(0);
            r.Phase=RodPhase.Swing;
            r.Timer=r.SlackMm=0;
            r.DepthMm=r.CrossPull=0;
            r.Tension=r.Payout=0;r.SwimYaw=0; // Fresh, see Rod.Fresh.
            r.Point=Deck.Socket(n)+new V(sign*.66f,.49f,0);
            deckSpeed[n]=new V(-sign*2.28f,2.42f,0);
        }
        void DropCatch(ref Rod r,int n)
        {
            r.Give(0);
            r.Timer=looseAge[n];
            r.Phase=RodPhase.Loose;
            deckSpeed[n]=V.Zero;
        }

        bool HandleCatch(ref Rod r,int n,Sailor who,FishAction action,Frame hull)
        {
            if(action==FishAction.GrabFish && !Fishing.Busy(who.Id) && Fishery.CanGrab(who.Pos,r,Cargo))
            {
                looseAge[n]=r.Timer;
                r.Give(who.Id);
                r.Point=who.Pos+V.UnitY*.86f;
                r.Phase=RodPhase.Held;
                r.Timer=0;
                CancelHands(Find(who.Id));
                return true;
            }
            if(r.Phase!=RodPhase.Held || r.Owner!=who.Id) return false;
            if(action==FishAction.DropFish || action==FishAction.Deposit) CancelHands(Find(who.Id));
            if(action==FishAction.DropFish) {DropCatch(ref r,n);return true;}
            if(action==FishAction.Deposit && !RodFish.Sells(Fishing.Kind(r)))return ThrowBack(ref r,n,who,hull);
            if(action!=FishAction.Deposit || !Fishing.Hold.Room || !IceOpen || !Fishery.AtIce(who.Pos,Cargo)) return false;
            LandFish(ref r,n);
            return true;
        }

        // A fish nobody buys goes over the nearer side, or over the other one when a wall is in the way. Between two walls it lands on deck.
        bool ThrowBack(ref Rod r,int n,Sailor who,Frame hull)
        {
            int i=Find(who.Id);
            V from=who.Pos+V.UnitY*(who.Height-.46f),over=V.UnitX*(who.Pos.X<0 && !Fishery.AtIce(who.Pos,Cargo)?-1:1); // over: toward the nearer side, but away from the ice chest, whose open lid is in the way.
            if(!TakeFlight(ref r,i,n,hull,from,from+over*.3f,over*5+V.UnitY*2.5f) && !TakeFlight(ref r,i,n,hull,from,from-over*.3f,over*-5+V.UnitY*2.5f))DropCatch(ref r,n);
            return true;
        }

        // It is back in the sea. The day's sheet counts only those that were worth something.
        void Lose(int n,Rod r){Miss(n,r.Source);if(RodFish.Sells(Fishing.Kind(r)))Fishing.Hold.Escaped++;}
        // Tells every screen how spoiled the fish is, percent, with the age that LandFish would record now.
        void Age(ref Rod r,int n){if(firstAir[n]!=0)r.SwimYaw=(byte)(100-FishMark.FreshOf(Fishing.Hold.Clock-firstAir[n]+1));}
        void LandFish(ref Rod r,int n)
        {
            Fishing.Sound(n,FishImpact.Ice);
            int source=r.Source;
            if(Grounds==null)Fishing.Disturb(source,true);
            else
            {
                source=sourceId[n];
                if(Grounds.Close(claimsByRail[n],true)!=1)return;
                claimsByRail[n]=0;
            }
            Fishing.Hold.Land(firstAir[n]==0 ? Fishing.Hold.Clock : firstAir[n]-1,Fishing.Sort(r),Fishing.Mark(r).Size);
            firstAir[n]=0;
            if(markedBy!=null && Fishing.Hold.Clock<=markUntil && source==markedSchool)
                markedBy.Credit(Contribution.Mark);
            r.Give(0);
            r.Clear();
        }

        void StepCatch(ref Rod r,int n,Frame hull)
        {
            Age(ref r,n);
            if(r.Phase==RodPhase.Held)
            {
                int i=Find(r.Owner);
                if(i>=0 && Crew[i].Mode==Mode.Deck)
                {
                    r.Point=Crew[i].Pos+V.UnitY*.86f;
                    GripStep(ref r,n,i,hull);
                    return;
                }
                DropCatch(ref r,n);
            }
            const float floor=.052f;
            ref V v=ref deckSpeed[n];
            var p=r.Point;
            r.Timer++;
            if(r.Phase==RodPhase.Swing)
            {
                v.Y-=9.81f*Motor.Dt;
                r.Point+=v*Motor.Dt;
                if(r.Point.Y>floor) return;
                r.Point.Y=floor;
                r.Phase=RodPhase.Loose;
                r.Timer=0;
                r.Revision++;
                v*=.23f;v.Y=1.28f;
                return;
            }

            // Alternating kicks across the wet deck, then a stronger aft bias.
            // Gravity follows the boat's heel. Escape requires crossing the actual gate.
            bool rest=p.Y<=floor && v.Y<=0;
            if(rest && r.Timer%23==0)
            {
                float beat=r.Fish*1.73f+r.Timer*.217f;
                V kick=new V(.54f*Sin(beat),0,.42f*Cos(beat));
                if(r.Timer>300) // Six seconds on deck.
                {
                    float aim=Abs(p.X)>.22f ? -Math.Sign(p.X):0;
                    kick=new V(aim*Min(1.19f,Abs(p.X)*2.8f),0,Abs(p.X)>.68f ? -.31f:-1.43f);
                    kick.X+=.13f*Sin(beat);
                    if(p.Z>.46f && Abs(p.X)<1.31f && Abs(p.X)>.22f) kick.Z=0;
                }
                v=kick+V.UnitY*(1.18f+.28f*Sin(beat));
            }
            V g=V.Transform(-9.81f*V.UnitY,Q.Conjugate(hull.Rotation));
            v+=new V(.34f*g.X,Min(-5,g.Y),.34f*g.Z)*Motor.Dt;
            p.Y+=v.Y*Motor.Dt;
            if(p.Y<=floor) {p.Y=floor;v.Y=0;v*=.66f;}
            // Sweep axes separately so a glance can slide along a coaming.
            bool Blocked(V at)=>Deck.Blocked(new V(at.X,0,at.Z),.11f,Cargo,.144f);
            var dx=p+V.UnitX*v.X*Motor.Dt;
            if(Blocked(dx)) v.X*=-.42f; else p=dx;
            var dz=p+V.UnitZ*v.Z*Motor.Dt;
            if(Blocked(dz)) v.Z*=-.42f; else p=dz;
            r.Point=p;
            if(p.Z<-Deck.Length*.5f && Abs(p.X)<.36f)
            {
                Lose(n,r);
                r.Clear(RodPhase.Escaped);
            }
        }
    }
}
