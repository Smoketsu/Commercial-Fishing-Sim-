using System;
using System.Numerics;
using V=System.Numerics.Vector3;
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
