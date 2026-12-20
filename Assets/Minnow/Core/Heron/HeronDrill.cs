using System;
using static System.MathF;

namespace Minnow.Heron
{
    // Each station runs on its own client, from its latest visible snapshot.
    // Never writes to simulation state. Runs on the same command path as manual play.
    public sealed class HeronDrill
    {
        public static readonly string[] Roles={"Skipper","Mate","Engineer","Winch","Processor","Packer"};
        public Job Action {get;private set;}
        public bool Alternate {get;private set;}
        public int Stage {get;private set;}
        int cooldown,ready,previous=-1,observed=-1;
        float yaw;
        public Command Sample(HeronWatch w,int seat,int seq)
        {
            var h=w.Crew[seat];
            var c=new Command{Seq=seq,Yaw=yaw};
            int t=w.Tick-w.DrillStart;
            Action=Job.None;Alternate=false;
            if(w.DrillStart<=0||t<0||h.Climb>0||h.Stun>0)return c;
            bool Go(float x,float z,float face,float pitch=14)
            {
                float dx=x-h.Pos.X,dz=z-h.Pos.Z;
                float range=Sqrt(dx*dx+dz*dz);
                bool there=range<.105f;
                float desired=there?face:Atan2(dx,dz)*180/PI;
                float diff=(desired-yaw+540)%360-180;
                yaw=(yaw+Math.Clamp(diff,-9,9)+540)%360-180;
                c.Yaw=yaw;c.Pitch=pitch;
                if(!there){
                    float a=yaw*PI/180;
                    float speed=Min(.81f,range*2.45f);
                    c.X=speed*(dx*Cos(a)-dz*Sin(a))/range;
                    c.Z=speed*(dz*Cos(a)+dx*Sin(a))/range;
                }
                return there;
            }
            void Do(Job job,bool alt=false)
            {
                if(w.Tick<cooldown||w.Context(seat,alt)!=job)return;
                Action=job;Alternate=alt;cooldown=w.Tick+22;
            }
            void Next(){Stage++;ready=w.Tick+20;}
            switch(seat){
                case 0:
                    if(w.Pilot!=seat){Do(Job.Helm);break;}
                    float error=w.Mark==0?0:(w.Mark-w.Heading+540)%360-180;
                    float speed=w.Mark==0?0:w.Mark==12?1.1f:3.4f;
                    c.X=Math.Clamp(error*.33f,-1,1);
                    c.Z=Math.Clamp((speed-w.Speed)*2.6f-w.Throttle*3,-1,1);
                    c.Yaw=5*Sin(t*.005f);c.Pitch=9;
                    break;
                case 1:
                    if(Stage==0){
                        if(Go(.96f,14.31f,0,28)&&t>70)Do(Job.Chart);
                        if(w.Mark==12)Next();
                    }else if(Stage==1){
                        if(Go(.12f,13.29f,-167,15)&&t>170)Next();
                    }else if(Stage==2){
                        if(Go(.05f,10.1f,-157)&&t>300)Next();
                    }else if(Stage==3){
                        Go(-1.06f,9.75f,-143,13);
                        if(w.Made>0&&w.Cut>0)Next();
                    }else if(Stage==4){
                        if(Go(0,10.1f,0))Next();
                    }else if(Stage==5){
                        if(Go(0,13.35f,0))Next();
                    }else{
                        if(Go(.96f,14.31f,0,28)&&w.Mark==12&&w.Raw+w.Sorted+w.Cut==0&&w.Waiting==0&&w.Count[2]+w.Count[8]==4)Do(Job.Chart);
                    }
                    break;
                case 2:
                    if(Stage==0){
                        if(h.Lower){Next();break;}
                        if(Go(1.53f,3.55f,-139,51)&&t>115)Do(Job.Ladder);
                    }else if(Stage==1){
                        if(Go(1.28f,5.75f,84,18)&&t>295)Next();
                    }else if(Stage==2){
                        if(Go(.02f,5.76f,0))Next();
                    }else if(Stage==3){
                        if(Go(.02f,8.65f,90,32))Next();
                    }else{
                        int total=w.Count[2]+w.Count[8];
                        int bay=Stage==4?(total%2==0?2:8):observed;
                        if(Stage==4){
                            if(h.Box){observed=bay;Next();break;}
                            if(Go(.025f,8.65f,90,34)&&w.Drop<=0&&w.Waiting>0&&w.Tick>=ready)Do(Job.Take);
                        }else if(Stage==5){
                            if(Go(bay==2?-.55f:.55f,HeronDeck.BayZ[bay],bay==2?-90:90,29)&&w.Tick>=ready){
                                if(w.Shut[bay])Do(Job.Gate,true);
                                else if(w.Gate[bay]>=.99f)Do(Job.Stow);
                                if(!h.Box)Next();
                            }
                        }else{
                            Go(bay==2?-.55f:.55f,HeronDeck.BayZ[bay],bay==2?-90:90,30);
                            if(!w.Shut[bay]&&w.Tick>=ready)Do(Job.Release,true);
                            if(w.Shut[bay]){Stage=4;ready=w.Tick+20;}
                        }
                    }
                    break;
                case 3:
                    if(Go(-.36f,2.29f,-121,26)&&w.Mark==12&&w.Made==0){
                        if(w.NetPhase==0&&t>300||w.NetPhase==2&&t>590)Do(Job.Net);
                    }
                    break;
                case 4:
                    if(w.Raw>0||w.Made==0){
                        if(Go(-1.16f,5.14f,-90,36)&&w.Raw>0&&w.Tick>=ready){Do(Job.Sort);ready=w.Tick+39;}
                    }else if(Go(-1.16f,6.69f,-90,38)&&w.Sorted>0&&w.Tick>=ready){Do(Job.Cut);ready=w.Tick+76;}
                    break;
                case 5:
                    if(previous!=(h.Box?1:0)){previous=h.Box?1:0;ready=w.Tick+30;}
                    if(!h.Box){
                        if(Go(-1.12f,8.13f,-90,31)&&w.Cut>0&&w.Tick>=ready)Do(Job.Pack);
                    }else if(Go(.61f,8.67f,90,32)&&w.CanFeed&&w.Tick>=ready)Do(Job.Load);
                    break;
            }
            return c;
        }
    }
}
