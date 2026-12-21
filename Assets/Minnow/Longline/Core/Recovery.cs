using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    public enum RecoveryPhase:byte { Idle, Hooked, AtRail, Belayed, Threaded, AtRoller }
    public sealed partial class Set
    {
        public RecoveryPhase Recovery;
        public int Strokes, StrokeTick;
        public bool Recovering=>Stage==Stage.Picked&&Recovery!=RecoveryPhase.Idle;
        public V WorkingAnchor=>FromB?AnchorB:AnchorA;
        public V WorkingFloat=>FromB?B:A;
        public static readonly V Cleat=new V(-1.78f,1.11f,4.42f);
        float strokeLength;
        const int StrokeTime=21;
        void StartRecovery()
        {
            Brake(Call.Secure);
            Recovery=RecoveryPhase.Hooked;
            Strokes=0;StrokeTick=Tick;strokeLength=0;
            Left=V.Distance(Hull.World(Guide),WorkingFloat);
        }
        public Act RecoveryAction()
        {
            switch(Recovery)
            {
                case RecoveryPhase.Hooked:return Act.Draw;
                case RecoveryPhase.AtRail:return Act.Belay;
                case RecoveryPhase.Belayed:return Act.Thread;
                case RecoveryPhase.Threaded:return Drive==Drive.Brake?Act.Slow:Act.Brake;
                case RecoveryPhase.AtRoller:return Act.StowWeight;
                default:return Act.None;
            }
        }
        bool WorkEnd(int id,Act a)
        {
            if(a==Act.Draw)
            {
                if(Recovery!=RecoveryPhase.Hooked||Tick-StrokeTick<StrokeTime||approach>1.1f)return false;
                strokeLength=Min(1.04f,Left);StrokeTick=Tick;Strokes++;
            }
            else if(a==Act.Belay)
            {
                if(Recovery!=RecoveryPhase.AtRail||approach>1.1f)return false;
                Recovery=RecoveryPhase.Belayed;
            }
            else if(a==Act.Thread)
            {
                if(Recovery!=RecoveryPhase.Belayed||Drive!=Drive.Brake)return false;
                Recovery=RecoveryPhase.Threaded;
                Left=V.Distance(Hull.World(Guide),WorkingAnchor)+.55f;
            }
            else if(a==Act.Slow||a==Act.Run)
            {
                if(Recovery!=RecoveryPhase.Threaded||SwitchedOff||Tripped||approach>1.65f||
                    Driver!=0&&Driver!=id)return false;
                Driver=id;Drive=a==Act.Run?Drive.Run:Drive.Slow;
            }
            else if(a==Act.StowWeight)
            {
                if(Recovery!=RecoveryPhase.AtRoller||Drive!=Drive.Brake||approach>1.1f)return false;
                Left=previous=Max(Spacing,V.Distance(Current.P,Hull.World(Guide))+.6f);
                Stage=Stage.Haul;Recovery=RecoveryPhase.Idle;Slack=Side=0;
                Brake(Call.Clear);return true;
            }
            else return false;
            Revision++;Signal(Call.Secure);return true;
        }
        void RecoverEnd(V guide)
        {
            if(Recovery<=RecoveryPhase.AtRail)
            {
                if(approach>1.65f||V.Distance(guide,WorkingFloat)>5.5f)
                {
                    Stage=Stage.Soak;Recovery=RecoveryPhase.Idle;Misses++;
                    if(FromB)B=Surface(B);else A=Surface(A);
                    Brake(Call.Miss);return;
                }
                if(Tick-StrokeTick<=StrokeTime)Left=Max(0,Left-strokeLength/StrokeTime);
                var d=WorkingFloat-guide;
                V floatPoint=guide+d*(Left/Max(.001f,d.Length()));
                if(Left<.01f&&Recovery==RecoveryPhase.Hooked)
                {
                    Recovery=RecoveryPhase.AtRail;Revision++;Signal(Call.Ready);
                }
                if(FromB)B=floatPoint;else A=floatPoint;
                return;
            }
            if(FromB)B=Hull.World(Cleat);else A=Hull.World(Cleat);
            if(Recovery==RecoveryPhase.Belayed)return;
            var anchor=WorkingAnchor;
            var delta=anchor-guide;float span=delta.Length();
            var dir=delta/Max(.001f,span);
            Side=Abs(V.Dot(Hull.Direction(V.UnitX),dir));
            if(Drive>=Drive.Slow&&approach>1.65f)Brake(Call.Slow);
            if(Drive>=Drive.Slow)
            {
                Feed=Min(Left/Dt,(Drive==Drive.Run?1.55f:.78f)/(1+Side*.6f));
                Left=Max(0,Left-Feed*Dt);WheelTravel+=Feed*Dt;
            }
            Slack=Max(0,Left-span);
            Load=Slack>.001f?0:Min(6000,680+Max(0,span-Left)*1300+Side*970+Feed*95);
            Reaction=Load*dir;Lead=anchor;
            if(Recovery==RecoveryPhase.AtRoller)anchor=guide;
            else
            {
                // The brake locks rope length. A suspended weight can follow heave
                // or settle into slack. Never push it below the sampled bottom.
                anchor.Y=Max(-Bottom(anchor)+.12f,anchor.Y-.036f);
                delta=anchor-guide;
                anchor-=delta*(Min(.095f,Max(0,delta.Length()-Left))/Max(.001f,delta.Length()));
                if(Left<.01f&&V.Distance(anchor,guide)<.08f)
                {
                    Recovery=RecoveryPhase.AtRoller;anchor=guide;
                    Brake(Call.Secure);
                }
            }
            if(FromB)AnchorB=anchor;else AnchorA=anchor;
            var tie=Current.P-anchor;
            if(!Current.Snag&&tie.Length()>Spacing)
            {
                Current.P-=tie*(Min(.08f,tie.Length()-Spacing)/tie.Length());
                Current.Velocity=default;
            }
        }
    }
}
