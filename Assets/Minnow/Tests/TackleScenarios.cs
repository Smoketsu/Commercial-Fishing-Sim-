using System;
using System.Numerics;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
namespace Minnow
{
    public static partial class Scenarios
    {
        static void TackleKinematics()
        {
            for(int i=0;i<=200;i++)
            {
                float t=i*.02f;
                var pose=new RodMotion(RodPhase.Fighting,t,t,i/200f,t*1.4f,i>=135);
                V tip=pose.Tip();
                Check(tip.Length()<2.05f && tip.Z>1.25f,"bend cannot stretch or fold the rod");
                Check(Math.Abs((pose.Left-RodMotion.Axle).Length()-RodMotion.Handle.Length())<1e-5f,
                    "glove separated from reel");
                Check(Math.Abs(pose.Aim.LengthSquared()-1)<1e-5f,"invalid orientation");
                Check(pose.Joint(0).X<pose.Joint(RodMotion.Sections-1).X,"tip must flex most");
            }
            var low=new RodMotion(RodPhase.Fighting,1,1,.1f,0);
            var high=new RodMotion(RodPhase.Fighting,1,1,.9f,0);
            Check(high.Tip().Y<low.Tip().Y-.25f,"high tension did not load the rod");
        }
        // The rod shows the fish: hard jerks in a run, light ones otherwise, none on a loose line, and the same on every screen.
        static void FishPullsRod()
        {
            for(int fish=1;fish<=20;fish++)
            {
                var rod=new Rod{Phase=RodPhase.Fighting,Owner=1,Fish=fish,Tension=.4f};
                RailPlayback mine=default,theirs=default,loose=default;
                float run=0,calm=0,before=0,rise=0; // Strongest pull in and out of a run, the last pull, and how far it has risen since it last fell.
                int jerks=0;
                for(ushort tick=1;tick<=235;tick++)
                {
                    rod.Timer=tick;rod.SlackMm=(ushort)(rod.Surge ? 600:0); // An eased reel in a run.
                    mine.Sample(rod,0,tick,.02f,true,false);
                    theirs.Sample(rod,0,tick,.02f,false,false);
                    float tug=mine.Tug;
                    Check(tug>=0 && tug<=1 && tug==theirs.Tug,"Pull out of range or not the same for a crewmate");
                    if(rod.Surge)
                    {
                        run=Math.Max(run,tug);
                        float up=tug>before ? rise+tug-before:0;
                        if(up>.15f && rise<=.15f)jerks++;
                        rise=up;
                    }
                    else if(!rod.Warning && tick>20 && new FishMove(rod).Tick<new FishMove(rod).Start)calm=Math.Max(calm,tug);
                    before=tug;
                    rod.SlackMm=1500;
                    loose.Sample(rod,0,tick,.02f,true,false);
                    Check(tick<40 || loose.Tug<.01f,"A loose line pulled the rod");
                }
                Check(jerks>=3 && run>.4f && run>calm*2.5f && calm>.05f,$"Fish {fish}: {jerks} jerks, run {run}, calm {calm}");
            }
            var still=new RodMotion(RodPhase.Fighting,1,1,.4f,0);
            var pulled=new RodMotion(RodPhase.Fighting,1,1,.4f,0,tug:1);
            V Tip(RodMotion m)=>m.Grip+V.Transform(m.Tip(),m.Aim);
            Check(Tip(pulled).Y<Tip(still).Y-.35f && pulled.Grip.Z>still.Grip.Z,"The pull did not take the rod down");
            Check(pulled.Tip().Z>1.1f,"The pull folded the rod");
            // It also swings to the side the fish is on, only while it pulls, and not round behind the player.
            float Side(float x,float z,float tug) // x, z: metres to the right of the eye and ahead of it. Gives how far right the tip is.
            {
                FightFraming.Rig(new RodMotion(RodPhase.Fighting,1,1,.4f,0,tug:tug),62,16f/9,true,new V(x,-2,z),out var grip,out var aim);
                return grip.X+V.Transform(pulled.Tip(),aim).X;
            }
            float left=Side(-4,6,1),ahead=Side(0,6,1),right=Side(4,6,1);
            Check(left<ahead-.6f && right>ahead+.6f && Math.Abs(Side(4,6,0)-Side(-4,6,0))<.001f && Math.Abs(Side(1,-6,1))<2,$"Tip at {left}, {ahead} and {right} m for a fish to the left, ahead and right");
            Check(FightFraming.Drawn(new V(4,-2,6),0)==Q.Identity && V.Transform(V.UnitZ,FightFraming.Drawn(new V(4,-2,6),1)).X>.03f,"The view did not follow the pull");
            // A fish that crosses behind the player, 2 cm to one side and then the other, changes nothing. Neither does any small step on the way round.
            for(int degree=-180;degree<180;degree++)
            {
                V At(float a)=>new V(6*MathF.Sin(a*MathF.PI/180),-2,6*MathF.Cos(a*MathF.PI/180)); // a: degrees from straight ahead.
                V a=At(degree),b=At(degree+1);
                float step=Math.Abs(Side(b.X,b.Z,1)-Side(a.X,a.Z,1));
                float turn=(V.Transform(V.UnitZ,FightFraming.Drawn(b,1))-V.Transform(V.UnitZ,FightFraming.Drawn(a,1))).Length();
                Check(step<.05f && turn<.005f,$"A fish at {degree} degrees jumps the rod by {step} m and the view by {turn}");
            }
            Check(Math.Abs(Side(.01f,-6,1)-Side(-.01f,-6,1))<.001f,"The rod flips when the fish crosses behind");
        }
        static void CastTimeline()
        {
            for(int rail=0;rail<6;rail++)
            for(byte bait=0;bait<2;bait++)
            {
                int ticks=(bait==0 ? 150:95)+rail*4;
                var r=new Rod{Owner=4,Phase=RodPhase.Waiting,Bait=bait};
                var view=new RailPlayback();
                float last=0;
                for(int k=0;k<ticks;k++)
                {
                    r.Timer=(ushort)(ticks-k);
                    if(k==22) r.Give(6);
                    var pose=view.Sample(r,rail,k,.02f,false,false);
                    Check(pose.Flight>=last && pose.Flight<=1,"transfer restarted cast");
                    if(k<17) Check(pose.Flight==0,"release before load");
                    if(k>47) Check(pose.Flight==1,"cast did not reach float");
                    last=pose.Flight;
                }
            }
        }
        static void PassInMotion()
        {
            var r=new Rod{Phase=RodPhase.Fighting,Timer=145,Fish=12,Owner=4,Point=V.UnitX*9,Tension=.6f};
            var view=new RailPlayback();
            view.Sample(r,0,500,.02f,true,true);
            float first=view.Turns;
            Check(first>0,"held reel did not turn");
            float begin=view.Age;
            view.Sample(r,0,500,.008f,true,true);
            Check(view.Age>begin,"pose stepped at packet rate");
            for(int k=0;k<20;k++) view.Sample(r,0,500,.008f,true,true);
            Check(view.Age<=begin+.0401f,"pose outran a stalled connection");
            r.Give(5);r.Winding=1;
            r.Timer+=2;r.Point.X-=.058f;r.Tension+=.02f;
            view.Sample(r,0,502,.04f,false,false);
            Check(view.Turns>first && view.Age>2.9f && view.Point.X<9,"pass lost retrieve");
            float angle=view.Turns;
            r.Give(0);
            view.Sample(r,0,504,.04f,false,false);
            Check(view.Turns==angle,"racked reel wound itself");
            r.Phase=RodPhase.Alongside;
            view.Sample(r,0,506,.04f,false,false);
            Check(view.Age==0,"early lift");
            view.Sample(r,0,508,.04f,false,false);
            Check(view.Age>0,"stuck alongside");
            var late=new RailPlayback();
            late.Sample(r,0,508,.04f,false,false);
            Check(late.Age>=.48f,"late join replayed landing");
            view.Sample(default,0,1,.04f,false,false);
            Check(view.Turns==0 && view.Point==V.Zero,"reset retained another trip");
        }
    }
}
