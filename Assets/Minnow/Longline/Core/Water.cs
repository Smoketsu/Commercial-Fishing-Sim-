using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
namespace Minnow.Longline
{
    public sealed class SoundSea:ISea
    {
        public float Time;
        public float Height(V p)=>.21f*Sin(p.Z*.21f+Time*1.8f)+.09f*Cos(p.X*.4f-Time);
    }
    public sealed partial class Set
    {
        ISea water;
        internal bool Observation,BlindPending;
        float mismatch,previous,approach;
        V lastGuide;
        bool moved; // false until the first step, when there is no earlier roller position to compare.
        public V Flow=new V(.19f,0,.04f);
        public Func<V,float> Bottom=Depth;
        public static float Depth(V p)=>10+2.6f*Sin(p.X*.16f)+.8f*Cos(p.Z*.12f);
        V Surface(V p){p.Y=water?.Height(p)??0;return p;}
        public float SoakTime=>Released==0?0:Hooks[0].Soak*Dt;
        public float Latest(bool endB,float homeMetres,float weather,bool blocked)
        {
            if(blocked)return float.NaN;
            float cruise=4.6f/(1+.12f*weather+.014f*Count(Cargo.Iced));
            int remaining=0;foreach(var h in Hooks)if(h.Place==Place.Sea)remaining++;
            return 1260-15-1.24f*(homeMetres+Range(Hull.World(Fit.Guide),endB?B:A))/cruise-
                remaining*(Spacing/1.35f+8)-18;
        }
        bool Pickup(bool b,Hand c)
        {
            if(Stage!=Stage.Soak||Cut&&b==FromB)return false;
            var d=Hull.Local(b?B:A)-Fit.Guide;
            float yaw=c.Yaw*PI/180;
            var sight=new V(Sin(yaw),0,Cos(yaw));
            var target=Hull.Local(b?B:A)-c.Pos;target.Y=0;
            if(d.Length()>4.7f||approach>1.65f||V.Dot(sight,target)<.45f*target.Length())
            {Misses++;Signal(Call.Miss);return false;}
            FromB=b;Direction=b?-1:1;Next=b?Released-1:0;
            if(Current==null||Current.Place!=Place.Sea)return false;
            Stage=Stage.Picked;Left=Max(Spacing,V.Distance(Current.P,Hull.World(Fit.Guide))+.6f);
            previous=Left;Eased=0;
            if(PhysicalDeployment)StartRecovery();
            else {Revision++;Signal(Call.Secure);}
            return true;
        }
        void Advance()
        {
            Next+=Direction;Eased=0;
            if(Current==null||Current.Place!=Place.Sea){Stage=Stage.Tail;Brake(Call.Secure);return;}
            Stage=Stage.Haul;
            // A hook still fast on a deep bottom has more line out than the usual gap between hooks.
            Left=Fit.Charted?Max(Spacing,V.Distance(Current.P,Hull.World(Fit.Guide))):Spacing;
            previous=Left;Brake(At(Cargo.Tray)!=null?Call.TableFull:Call.Clear);
        }
        void ReturnOne(){Current.Place=Place.Returned;Returned++;Advance();}
        float Chance(int hook,int t,int salt)
        {
            uint n=unchecked((uint)(Seed*92821+hook*147163+t*7919+salt));
            n^=n>>16;n*=0x7feb352d;n^=n>>15;n*=0x846ca68b;n^=n>>16;
            return (n&65535)/65536f;
        }
        void Fish(Hook h)
        {
            if(h.Soak==0)h.WetTick=Tick;
            h.Soak++;
            if(!h.Bait||h.Reserved||h.Damaged)return;
            int i=h.Id;
            if(Known)
            {
                int bite=Observation?BottomWatch.Decision(i):50;
                if(h.Soak!=bite)return;
                h.Snag=i==7;
                if(i==4||i==7||i==9)return;
                if(i==1||i==5||i==12){Strip(h);return;}
                h.Sample=new Sample{Group=1,Index=i,Size=FishMark.Roll(1,i),Tick=Tick,Kind=i==6||i==11?Species.Halibut:Species.Cod};
            }
            else
            {
                if(h.Soak==1)h.Snag=!Fit.Charted&&Abs(h.P.Z-42)<2.5f&&Abs(h.P.X)<6||Chance(i,0,11)<.035f;
                if(h.Soak%50!=0)return;
                int seconds=h.Soak/50;
                if(Chance(i,seconds,101)<Min(.055f,.0012f+seconds*.000061f)){Strip(h);return;}
                if(!Stock.Find(h.P,Tick,out var sample))return;
                h.Eligible=true;
                // The bank slopes around 10 m in Needle Sound. Charted water already places fish by depth.
                float habitat=Fit.Charted?1:Max(.12f,1-Abs(h.P.Y+10)*.22f);
                if(Chance(i,seconds,712)>.023f*habitat*Max(.25f,1-seconds/220f))return;
                h.Sample=sample;
            }
            if(Stock.Reserve(ref h.Sample)){h.Reserved=true;h.Bait=false;Spent++;}
            else h.Sample=default;
        }
        void Strip(Hook h){h.Bait=false;h.Stripped=true;Spent++;}
        void Settle()
        {
            for(int i=0;i<Released;i++)
            {
                var h=Hooks[i];if(h.Place!=Place.Sea)continue;
                bool working=Stage>=Stage.Picked&&Stage<=Stage.Supported&&h==Current;
                if(working&&Stage>=Stage.Rail)continue;
                float floor=-Bottom(h.P)+(Observation?.021f:.12f);
                if(h.P.Y>floor+.01f)
                {
                    h.Velocity+=(Flow-h.Velocity)*(.85f*Dt)-V.UnitY*1.74f*Dt;
                    h.P+=h.Velocity*Dt;
                }
                if(h.P.Y<=floor+.01f)
                {
                    h.P.Y=floor;h.Velocity=default;
                    if(!working||Stage==Stage.Picked)Fish(h);
                }
            }
            if(PhysicalDeployment&&Stage<=Stage.Soak){BoundSpans();return;}
            // Unilateral distance projection. Anchored, fouled and bottomed points resist drift.
            for(int pass=0;pass<3;pass++)
            for(int i=1;i<Released;i++)
            {
                var l=Hooks[i-1];var r=Hooks[i];
                if(l.Place!=Place.Sea||r.Place!=Place.Sea||Stage>=Stage.Picked&&(l==Current||r==Current))continue;
                var d=r.P-l.P;float length=d.Length();if(length<=Spacing)continue;
                var shift=d*((length-Spacing)/length*.5f);
                if(!l.Snag&&l.Soak==0)l.P+=shift;
                if(!r.Snag&&r.Soak==0)r.P-=shift;
            }
        }
        // In deep water the hooks behind the one being worked hang from it. Without this they would sink
        // back to the bottom during each stop and have to be raised the whole way again.
        void Hang()
        {
            V end=Current.P; // The hook nearer the boat that this one hangs from.
            for(int j=Next+Direction;j>=0&&j<Released;j+=Direction)
            {
                var h=Hooks[j];
                if(h.Place!=Place.Sea||h.Snag)return;
                var d=h.P-end;float length=d.Length();
                if(length<=Spacing)return;
                h.P-=d*(Min(length-Spacing,.25f)/length);
                h.Velocity=default;end=h.P;
            }
        }
        void Pay(V guide,float speed)
        {
            if(Drive<Drive.Slow)return;
            float limit=Drive==Drive.Run?2:1;
            Feed=Min(limit,PhysicalDeployment?Max(.34f,speed):.34f+speed*1.15f);
            float error=speed-Feed;
            Slack=Max(0,Slack-error*Dt);
            mismatch=Max(0,mismatch+(error>.45f||Slack>2.4f?Dt:-2*Dt));
            Load=Min(Fit.Hold,Max(0,error)*1950);
            if(PhysicalDeployment)
            {
                Lead=Released>0?Hooks[Released-1].P:AnchorA;
                var delta=Lead-guide;
                Reaction=delta*(Load/Max(.01f,delta.Length()));
            }
            if(mismatch>.42f&&Call!=Call.Slow)Signal(Call.Slow);
            if(mismatch>1.65f)
            {
                Crossed=Released+1;Fouls++;if(!PhysicalDeployment)Slack=0;Brake(Call.Cross);return;
            }
            Material+=Feed*Dt;WheelTravel-=Feed*Dt;
            if(Material+.0001f<(Released+1)*Spacing)return;
            var h=Hooks[Released++];h.Place=Place.Sea;h.P=PhysicalDeployment?guide:Surface(guide);
            h.Velocity=PhysicalDeployment?Hull.Direction(new V(-.46f,-.8f,0)):Flow;
            if(h.Step==Shallow){Strip(h);h.Step=Free;}
            if(Released==Hooks.Length||BusyBank(Released))Brake(Call.Secure);
        }
        void Haul(V guide)
        {
            var h=Current;
            if(h==null)return;
            if(BlindPending)
            {
                // Hold the fixture still until the first powered pull. The decision
                // is private. Every outcome consumes exactly one portion.
                if(Drive!=Drive.Slow&&Drive!=Drive.Run)return;
                BlindPending=false;
                int draw=(Seed&int.MaxValue)%3;
                if(draw==2)Strip(h);
                else
                {
                    h.Snag=false;
                    h.Sample=new Sample{Group=1,Index=h.Id,Size=FishMark.Roll(1,h.Id),Tick=Tick,Kind=draw==0?Species.Cod:Species.Halibut};
                    if(!Stock.Reserve(ref h.Sample))throw new InvalidOperationException("07 reservation");
                    h.Reserved=true;h.Bait=false;Spent++;
                }
            }
            var delta=h.P-guide;var dir=delta/Max(.001f,delta.Length());

            var along=V.UnitZ;
            int other=Next+Direction;
            if(other>=0&&other<Released&&Hooks[other].Place==Place.Sea)along=Hooks[other].P-h.P;
            along.Y=0;
            Side=Abs(V.Dot(Hull.Direction(V.UnitX),along))/Max(.1f,along.Length());
            // Pin to the bottom before the branch leaves it. Require a fresh test after paying out.
            if(h.Snag&&!Snagged&&Drive>=Drive.Slow&&Drive!=Drive.Ease&&Left<=Max(3,delta.Length()-.25f))
            {Pin=h.P;Snagged=true;Eased=0;Brake(Call.Snag);}
            if(Snagged){h.P=Pin;SnagTicks++;}
            if(Drive==Drive.Ease)
            {
                float m=Min(1.1f*Dt,3-Eased);
                Left+=m;Eased+=m;WheelTravel-=m;Feed=-m/Dt;
                if(Eased>=2.999f)Brake(Call.Slack);
            }
            else if(Drive>=Drive.Slow&&!Snagged)
            {
                Feed=Min(Left/Dt,(Drive==Drive.Run?(Boost?Fit.Boost:Fit.Run):Fit.Slow)/(1+Side*.85f+Load/9000));
                Left=Max(0,Left-Feed*Dt);WheelTravel+=Feed*Dt;
            }
            float stretch=Max(0,delta.Length()-Left);
            Slack=Max(0,Left-delta.Length());
            // Project branch force onto the loaded span. A slack mainline cannot
            // transmit the fish's effort through the guide.
            float pulse=h.Reserved?Max(0,V.Dot(dir,h.Branch.Pull)):0;
            // A newly presented branch or a camera-independent fixture relocation is
            // not a physical velocity. Bound the damping term to the guide speed envelope.
            float damping=Min(4,Max(0,(delta.Length()-previous)/Dt))*85;
            var flow=Flow-Hull.At(guide);
            float spring=Snagged?Min(Max(800,5200-Eased*1300),stretch*970):Min(3800,stretch*470);
            Load=stretch<=0?0:Min(Fit.Pull,spring+damping+Side*970+flow.LengthSquared()*39+pulse);
            previous=delta.Length();Reaction=dir*Load;Lead=h.P;
            if(!Snagged&&stretch>0)
            {
                h.P-=dir*Min(stretch,.105f);
                h.Velocity=default;
                // Lift adjacent spans progressively. A snagged branch stays pinned.
                V end=h.P;
                for(int j=Next+Direction;j>=0&&j<Released;j+=Direction)
                {
                    var adjacent=Hooks[j];
                    if(adjacent.Place!=Place.Sea||adjacent.Snag)break;
                    var vec=adjacent.P-end;float length=vec.Length();
                    if(length<=Spacing)break;
                    adjacent.P-=vec*(Min(length-Spacing,.085f)/length);
                    adjacent.Velocity=default;end=adjacent.P;
                }
            }
            if(h.Reserved&&h.Air<0&&h.Branch.Eye.Y>=Surface(h.P).Y)h.Air=Tick;
            if(!Snagged&&Left<.01f&&V.Distance(guide,h.P)<.14f)
            {
                h.P=guide;Stage=Stage.Rail;
                if(h.Reserved&&h.Air<0)h.Air=Tick;
                Brake(h.Reserved?Call.Fish:Call.Secure);
            }
        }
        public void Step(Frame hull,ISea sea,int grant)
        {
            if(Stage==Stage.Closed)return;
            Tick++;Hull=hull;water=sea;
            var g=hull.World(Fit.Guide);approach=moved?Range(lastGuide,g)/Dt:0;lastGuide=g;moved=true;
            if(PhysicalDeployment)AdvanceEnds(g);
            else {A=Surface(A);B=Surface(B);}
            Reaction=default;Feed=Load=0;
            if(Driver!=0&&(!InReach(Crew[Driver].Pos,Fit.Control)||!Crew[Driver].Online||!NetIsolated||grant<2||SwitchedOff))
                Brake(grant<2||SwitchedOff?Call.Power:Call.Brake);
            Tripped=SwitchedOff;
            if(!Requesting)HoldSeat=HoldUntil=0;
            Boost=RequiredUnits==3&&grant>=3;
            for(int i=1;i<=6;i++)if(Crew[i].Target>0&&!InReach(Crew[i].Pos,Slot(Crew[i].Target-1)))Cancel(i);
            if(Steadier!=0&&!InReach(Crew[Steadier].Pos,Fit.Control))Steadier=0;
            if(Drive==Drive.Brake&&Stage>=Stage.Haul&&Stage<=Stage.Supported)Stopped++;
            Settle();
            if(Stage==Stage.Setting&&(!PhysicalDeployment||Phase==EndPhase.Paying))
            {
                if(PhysicalDeployment&&Drive==Drive.Brake)BrakeLoad(g);
                else Pay(g,approach);
            }
            if(Recovering)RecoverEnd(g);
            if(Stage==Stage.Haul)Haul(g);
            if(Stage==Stage.Rail||Stage==Stage.Supported)Current.P=g;
            if(Fit.Charted&&Stage>=Stage.Haul&&Stage<=Stage.Supported)Hang();
            for(int j=0;j<Released;j++)
            {
                var h=Hooks[j];if(h.Place!=Place.Sea)continue;
                bool taut=Stage==Stage.Haul&&h==Current&&Load>0;
                float bed=-Bottom(h.P);
                float standOff=Observation?(j==5?.088f:j==1?.145f:j==0?.072f:0):0;
                h.Branch.Step(h,Tick*Dt,bed,Flow,taut||h.P.Y>bed+.35f&&h.Soak>0,standOff);
            }
            SampleGuide();
            Peak=Max(Load,Peak);
            foreach(var h in Hooks)if(h.HeldBy>0)
            {
                int age=++h.Grip;
                if(!Crew[h.HeldBy].Gloves&&age>FishGrip.Safe&&(age-FishGrip.Safe)%FishGrip.Period(h.Id)==FishGrip.Peak&&
                    Chance(h.Id,Tick,51)<.15f)Drop(h.HeldBy);
            }
            if(Tick>=Deadline)Finish();
        }
    }
}
