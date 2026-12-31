using System;
using static System.MathF;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class Watch
    {
        const float Skin=.052f;
        static V Forward(Sailor s)=>Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
        public static V HandsAt(Sailor s)
        {
            float angle=Math.Clamp(s.Pitch,-55,65)*PI/180;
            return s.Pos+V.UnitY*(s.Height-.46f-.48f*Sin(angle))+Forward(s)*(.56f*Cos(angle));
        }

        // Segment against the expanded faces. Keep the earliest event, solids first on ties.
        struct Hit
        {
            public float T;
            public V Normal;
            public FishImpact Kind;
            public int Slot;
            public void Offer(float t,V normal,FishImpact kind,int slot=-1)
            {
                if(t<0 || t>1 || t>=T) return;
                T=t;Normal=normal;Kind=kind;Slot=slot;
            }
        }
        static bool Slab(float p,float d,float extent,V axis,ref float enter,ref float leave,ref V normal)
        {
            if(Abs(d)<1e-7f) return Abs(p)<=extent;
            float x=(-extent-p)/d,y=(extent-p)/d;
            if(Min(x,y)>enter) {enter=Min(x,y);normal=d<0 ? axis:-axis;}
            leave=Min(leave,Max(x,y));
            return enter<=leave;
        }
        static void Sweep(ref Hit h,V a,V b,V half,FishImpact kind,Q orientation=default)
        {
            V d=b-a,n=default;
            float t=float.NegativeInfinity,end=1;
            if(!Slab(a.X,d.X,half.X,V.UnitX,ref t,ref end,ref n) ||
               !Slab(a.Y,d.Y,half.Y,V.UnitY,ref t,ref end,ref n) ||
               !Slab(a.Z,d.Z,half.Z,V.UnitZ,ref t,ref end,ref n) || end<0) return;
            if(t<0)
            {
                V overlap=half-V.Abs(a);
                n=overlap.X<=Min(overlap.Y,overlap.Z) ? (a.X<0 ? -V.UnitX:V.UnitX):
                    overlap.Y<overlap.Z ? (a.Y<0 ? -V.UnitY:V.UnitY):(a.Z<0 ? -V.UnitZ:V.UnitZ);
                if(V.Dot(n,d)>0) return;
                t=0;
            }
            h.Offer(t,kind==FishImpact.Lid ? V.Transform(n,orientation):n,kind);
        }
        static Q Hinge(byte step)=>Q.CreateFromAxisAngle(V.UnitZ,step*(IceStation.OpenAngle*PI/180/IceAccess.Travel));
        // flight: a thrown fish. sells: the ice chest takes it.
        void Surfaces(ref Hit h,V a,V b,bool flight,bool sells=true)
        {
            var skin=new V(Skin);
            foreach(var block in Deck.Blocks)
            {
                if(block.Name=="Ice chest") continue;
                Sweep(ref h,a-block.Centre,b-block.Centre,block.Size*.5f+skin,FishImpact.Metal);
            }
            if(Cargo!=0)
            {
                V p=Deck.Cargo(Cargo);
                Sweep(ref h,a-p,b-p,new V(.46f,.4f,.46f)+skin,FishImpact.Metal);
            }
            if(Box.OnHull) Sweep(ref h,a-Box.Point,b-Box.Point,
                new V(Tote.Radius,Tote.HalfHeight,Tote.Radius)+skin,FishImpact.Metal);

            Q q=Hinge(Fishing.Lid),prior=flight ? Hinge(previousLid):q;
            V LidSpace(V p,Q rotation)=>V.Transform(p-IceStation.Hinge,Q.Conjugate(rotation))-new V(.405f,.022f,0);
            Sweep(ref h,LidSpace(a,prior),LidSpace(b,q),new V(.425f,.055f,.625f)+skin,FishImpact.Lid,q);

            // The expanded body is solid unless a descending centre crosses the clear tray.
            V c=new V(IceStation.X,IceStation.Rim*.5f,IceStation.Z);
            var body=new Hit{T=2};
            // Plane crossing uses the centre. Pad the sides horizontally to stop side entries.
            Sweep(ref body,a-c,b-c,new V(IceAccess.HalfX+Skin,c.Y,IceAccess.HalfZ+Skin),FishImpact.Rim);
            if(body.T<=1)
            {
                V p=V.Lerp(a,b,body.T)-c;
                bool score=flight && sells && body.Normal.Y>.99f && b.Y<a.Y && a.Y>=IceStation.Rim &&
                    Abs(p.X)<=IceAccess.ClearX-Skin && Abs(p.Z)<=IceAccess.ClearZ-Skin &&
                    IceOpen && previousLid>=19 && Fishing.Hold.Room && Fishing.Hold.Carrier==0;
                h.Offer(body.T,body.Normal,score ? FishImpact.Ice:FishImpact.Rim);
            }
        }

        bool Launch(ref Rod r,int i,int n,float charge,Frame hull)
        {
            var s=Crew[i];
            if(!(Abs(s.Pitch)<=90 && Abs(s.Yaw)<=360)) return false;
            V a=s.Pos+V.UnitY*(s.Height-.46f),b=HandsAt(s);
            float angle=Math.Clamp(s.Pitch,-62,72)*PI/180;
            V push=(Forward(s)*Cos(angle)-V.UnitY*Sin(angle))*(4.25f+charge*5.5f)+V.UnitY*1.85f;
            return TakeFlight(ref r,i,n,hull,a,b,push);
        }

        bool TakeFlight(ref Rod r,int i,int n,Frame hull,V a,V b,V push)
        {
            var hit=new Hit{T=2};
            Surfaces(ref hit,a,b,false);
            if(hit.T<=.06f) return false;
            if(hit.T<=1) b=V.Lerp(a,b,Max(0,hit.T-.04f));
            r.Point=hull.World(b);
            deckSpeed[n]=hull.At(r.Point)+hull.Direction(deckMotion[i]+push);
            pitcher[n]=Crew[i].Id;
            for(int j=0;j<6;j++)
            {
                ref var g=ref hand[j];
                if((g.GraceMask&(1<<n))==0) continue;
                g.GraceMask&=~(1<<n);
                if(g.GraceMask==0) CancelHands(j);
            }
            r.Give(0);
            r.Phase=RodPhase.Thrown;
            r.Timer=0;
            return true;
        }

        void Receivers(ref Hit best,V a,V b,int n,Frame hull)
        {
            for(int i=0;i<6;i++)
            {
                var s=Crew[i];
                int mask=hand[i].GraceMask;
                if(s.Hands!=HandPose.Ready || s.Id==pitcher[n] || !Free(i,hull) ||
                    (mask!=0 && (mask&(1<<n))==0)) continue;
                V reach=HandsAt(s)-s.Pos;
                V start=a-priorFeet[i]-reach,delta=b-s.Pos-reach-start;
                const float radius=.39f;
                float k=delta.LengthSquared(),dot=V.Dot(start,delta),c=start.LengthSquared()-radius*radius;
                float disc=dot*dot-k*c;
                if(c>0 && (disc<0 || k<1e-8f)) continue;
                float t=c<=0 ? 0:(-dot-Sqrt(disc))/k;
                if(t<0 || t>1 || t>=best.T) continue;
                V feet=V.Lerp(priorFeet[i],s.Pos,t),p=V.Lerp(a,b,t),from=feet+V.UnitY*(s.Height-.46f);
                reach-=V.UnitY*(s.Height-.46f);
                if(V.Dot(p-feet,Forward(s))<.13f || V.Dot(p-from,reach)<.48f*(p-from).Length()*reach.Length()) continue;
                var wall=new Hit{T=2};
                Surfaces(ref wall,from,p,false);
                if(wall.T>1) best.Offer(t,V.Zero,FishImpact.Gloves,i);
            }
        }

        // Loose flopping uses a wider footprint than flight. Nudge out by at most
        // the clearance difference (plus a little for diagonal corners).
        bool SettlePoint(ref V point)
        {
            if(!Deck.Blocked(Fishery.Flat(point),.11f,Cargo,.144f)) return true;
            for(int j=0;j<8;j++)
            {
                float a=j*PI*.25f;
                V p=point+new V(Cos(a),0,Sin(a))*.14f;
                if(!Deck.Supported(p) || Deck.Blocked(Fishery.Flat(p),.11f,Cargo,.144f)) continue;
                point=p;return true;
            }
            return false;
        }

        void Fly(ref Rod r,int n,Frame old,Frame hull,ISea sea)
        {
            ref V v=ref deckSpeed[n];
            r.Timer++;
            V a=old.Local(r.Point);
            v.Y-=9.81f*Motor.Dt;
            V next=r.Point+v*Motor.Dt,b=hull.Local(next);
            var hit=new Hit{T=2};
            Surfaces(ref hit,a,b,true,RodFish.Sells(Fishing.Kind(r)));
            if(a.Y>=Skin && b.Y<Skin)
            {
                float t=(a.Y-Skin)/(a.Y-b.Y);
                if(Deck.Supported(V.Lerp(a,b,t))) hit.Offer(t,V.UnitY,FishImpact.Deck);
            }
            float start=r.Point.Y-sea.Height(r.Point),end=next.Y-sea.Height(next);
            if(end<=0)
            {
                float t=start<=0 ? 0:start/(start-end);
                if(!Deck.Supported(V.Lerp(a,b,t)) || b.Y<0) hit.Offer(t,V.UnitY,FishImpact.Sea);
            }
            Receivers(ref hit,a,b,n,hull);
            if(hit.T>1) {r.Point=next;return;}
            if(hit.Kind==FishImpact.Ice) {LandFish(ref r,n);return;}
            Fishing.Sound(n,hit.Kind);
            if(hit.Kind==FishImpact.Sea)
            {
                Lose(n,r);
                r.Clear(RodPhase.Escaped);
                return;
            }
            if(hit.Kind==FishImpact.Gloves)
            {
                int i=hit.Slot;
                r.Give(Crew[i].Id);
                r.Phase=RodPhase.Held;
                r.Timer=0;
                r.Point=Crew[i].Pos+V.UnitY*.86f;
                Pose(i,HandPose.Receive,12);
                return;
            }
            V at=V.Lerp(a,b,hit.T)+hit.Normal*.004f;
            V baseSpeed=hull.At(hull.World(at));
            V rel=V.Transform(v-baseSpeed,Q.Conjugate(hull.Rotation));
            float inward=Min(0,V.Dot(rel,hit.Normal));
            rel=(rel-inward*hit.Normal)*.69f-inward*hit.Normal*.38f;
            if(hit.Kind==FishImpact.Deck && SettlePoint(ref at))
            {
                r.Point=at;
                DropCatch(ref r,n);
                v=rel*.55f;
                return;
            }
            // A closing lid can squeeze the proxy between two faces. Roll out over
            // the nearest clear inboard lip instead of repeatedly hitting at t=0.
            if(hit.Kind==FishImpact.Rim && hit.T==0 && at.Y>IceStation.Rim && !IceOpen)
            {
                at.X=IceAccess.X+IceAccess.HalfX+Skin+.02f;
                at.Y=IceStation.Rim;
                rel=new V(1.1f,.34f,0);
            }
            // Don't settle on a lid, coaming or flat ballast. Spill toward the free aisle.
            if(hit.Normal.Y>.55f && (rel.Y<1.2f || hit.Kind==FishImpact.Lid || hit.Kind==FishImpact.Rim))
            {
                if(at.Z>Deck.Length*.5f) {rel.X=at.X<0 ? -2.25f:2.25f;rel.Z=1.3f;}
                else if(at.Y>2.35f) rel.Z=-2.8f;
                else rel.X=at.X<0 ? 1.9f:-1.9f;
                rel.Y=Max(rel.Y,1.04f);
            }
            r.Point=hull.World(at);
            v=baseSpeed+hull.Direction(rel);
        }
    }
}
