using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    public enum EndPhase:byte { Stowed, HeldA, CastA, FloatA, LeadDown, Paying, TailDown, HeldB, CastB, Complete }

    public sealed partial class Set
    {
        public bool PhysicalDeployment;
        public EndPhase Phase;
        public int Handler, PhaseTick;
        public V AnchorA, AnchorB;
        public bool Lifted;
        V throwVelocity, leadVelocity, tailVelocity;
        int liftTick;
        // Buoy line length in metres. Charted water is deeper, so the crew ties on a third more than the depth.
        float Pendant(V anchor)=>Fit.Charted?Max(16,Bottom(anchor)*1.35f):16;
        public const float LiftLimit=1100;
        public bool TailOut=>Phase>=EndPhase.TailDown;
        public bool OnBed(V p)=>p.Y<=-Bottom(p)+.13f;
        public bool Settled
        {
            get
            {
                if(Phase!=EndPhase.Complete||Stage!=Stage.Soak||Released==0||!OnBed(AnchorA)||!OnBed(AnchorB))return false;
                for(int i=0;i<Released;i++)if(Hooks[i].Soak==0||!OnBed(Hooks[i].P))return false;
                return true;
            }
        }
        public V GripPoint(int id)
        {
            var c=Crew[id];
            float swing=Math.Clamp((Tick-PhaseTick)/21f,0,1);
            return c.Pos+new V(-.61f+.14f*swing,c.Duck?.73f:1.19f,.18f-.23f*swing);
        }
        void Transition(EndPhase phase,Call cue)
        {
            Phase=phase;PhaseTick=Tick;Revision++;Signal(cue);
        }
        void ReturnMarker(int id)
        {
            if(Handler!=id)return;
            Handler=0;Armed=false;
            Transition(Phase==EndPhase.HeldA?EndPhase.Stowed:EndPhase.TailDown,Call.Brake);
        }
        bool Deploy(int id,Act a)
        {
            if(Drive!=Drive.Brake||Crossed!=0||Pilot==id)return false;
            if(a==Act.ArmA||a==Act.ArmB)
            {
                bool first=a==Act.ArmA;
                if(Handler!=0||Stage!=(first?Stage.Rack:Stage.Setting)||
                    Phase!=(first?EndPhase.Stowed:EndPhase.TailDown)||first&&BusyBank(0))return false;
                Handler=id;Armed=first;
                Transition(first?EndPhase.HeldA:EndPhase.HeldB,Call.Ready);
                return true;
            }
            if(a==Act.ReleaseA||a==Act.ReleaseB)
            {
                bool first=a==Act.ReleaseA;
                if(Handler!=id||Phase!=(first?EndPhase.HeldA:EndPhase.HeldB)||Tick-PhaseTick<12||
                    first&&BusyBank(0))return false;
                var point=Hull.World(GripPoint(id));
                float strength=Math.Clamp((Tick-PhaseTick-12)/33f,0,1);
                throwVelocity=Hull.At(point)+Hull.Direction(new V(-4.7f-1.6f*strength,3.1f+strength,
                    1.3f*Cos(Crew[id].Yaw*Trial.Deg)));
                if(first){Owner=id;A=point;Stage=Stage.Setting;}else B=point;
                Handler=0;Armed=false;
                Transition(first?EndPhase.CastA:EndPhase.CastB,Call.Clear);
                return true;
            }
            if(a!=Act.Weight||Stage!=Stage.Setting)return false;
            var kick=Hull.Direction(new V(-.62f,-.6f,0));
            if(Phase==EndPhase.FloatA)
            {
                AnchorA=Hull.World(Fit.Guide);leadVelocity=Hull.At(AnchorA)+kick;
                Transition(EndPhase.LeadDown,Call.Ready);return true;
            }
            if(Phase!=EndPhase.Paying||Released==0||approach>1.65f)return false;
            AnchorB=Hull.World(Fit.Guide);tailVelocity=Hull.At(AnchorB)+kick;
            Transition(EndPhase.TailDown,Call.Ready);return true;
        }
        bool FreeCross(Act a)
        {
            if(Crossed==0||Drive!=Drive.Brake||Phase!=EndPhase.Paying||approach>.55f||Load>LiftLimit)return false;
            if(!Lifted&&a==Act.LiftLead)
            {
                Lifted=true;liftTick=Tick;Revision++;Signal(Call.Slack);return true;
            }
            if(!Lifted||a!=Act.Clear||Tick-liftTick<18)return false;
            Lifted=false;Crossed=0;mismatch=Slack=0;Revision++;Signal(Call.Clear);return true;
        }
        void Sink(ref V p,ref V v)
        {
            if(OnBed(p)){p.Y=-Bottom(p)+.12f;v=default;return;}
            bool wet=p.Y<=Surface(p).Y;
            v+=(wet?1.9f*(Flow*.35f-v)-V.UnitY*6.8f:-V.UnitY*9.81f)*Dt;
            p+=v*Dt;
            if(OnBed(p)){p.Y=-Bottom(p)+.12f;v=default;}
        }
        V Float(V p,V anchor)
        {
            p=Surface(p+Flow*Dt);
            var d=p-anchor;float height=d.Y;d.Y=0;
            float radius=Sqrt(Max(0,Pendant(anchor)*Pendant(anchor)-height*height));
            if(d.Length()>radius)p=Surface(anchor+V.Normalize(d)*radius);
            return p;
        }
        void AdvanceEnds(V guide)
        {
            if(Handler!=0&&!InReach(Crew[Handler].Pos,Fit.Control))ReturnMarker(Handler);
            if(Phase==EndPhase.CastA||Phase==EndPhase.CastB)
            {
                bool first=Phase==EndPhase.CastA;
                throwVelocity.Y-=9.81f*Dt;
                var p=(first?A:B)+throwVelocity*Dt;
                if(p.Y<=Surface(p).Y)
                {
                    p=Surface(p);
                    if(!first){Stage=Stage.Soak;Slack=0;}
                    Transition(first?EndPhase.FloatA:EndPhase.Complete,Call.Splash);
                }
                if(first)A=p;else B=p;
            }
            if(Phase>=EndPhase.LeadDown&&(!Recovering||FromB))
            {
                Sink(ref AnchorA,ref leadVelocity);
                if(Phase==EndPhase.LeadDown&&AnchorA.Y<Surface(AnchorA).Y-.6f)
                    Transition(EndPhase.Paying,Call.Clear);
            }
            if(TailOut&&(!Recovering||!FromB))Sink(ref AnchorB,ref tailVelocity);
            if(Phase>=EndPhase.FloatA&&(!Recovering||FromB))A=Float(A,Phase==EndPhase.FloatA?guide:AnchorA);
            if(Phase==EndPhase.Complete&&(!Recovering||!FromB))B=Float(B,AnchorB);
        }
        void BrakeLoad(V guide)
        {
            V end=Released==0?AnchorA:Hooks[Released-1].P;
            var d=end-guide;d.Y=0;
            float reach=d.Length();
            float excess=Max(0,reach-(Material-Released*Spacing)-.8f);
            Load=Min(Fit.Hold,excess*880);
            Reaction=d*(Load/Max(.01f,reach));Lead=end;
        }
        // Limit movement while the next tie is sinking. Keep bottomed spans on the bed.
        void BoundSpans()
        {
            V prev=AnchorA;
            for(int i=0;i<Released;i++)
            {
                var h=Hooks[i];var d=h.P-prev;
                if(!h.Snag&&d.LengthSquared()>Spacing*Spacing)
                {
                    h.P-=V.Normalize(d)*Min(d.Length()-Spacing,Dt*2.5f);
                    float floor=-Bottom(h.P)+.12f;
                    h.P.Y=h.Soak>0?floor:Max(h.P.Y,floor);
                }
                prev=h.P;
            }
        }
    }
}
