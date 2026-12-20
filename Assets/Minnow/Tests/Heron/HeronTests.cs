using System;
using V=System.Numerics.Vector3;
#if UNITY_EDITOR
using NUnit.Framework;
#endif

namespace Minnow.Heron
{
    public sealed class HeronTests
    {
        static void Require(bool condition,string message)
        {
            if(!condition)throw new InvalidOperationException(message);
        }
        HeronWatch w;
        int seq;
        Hand Player=>w.Crew[0];
        void Start(Run run=Run.Fishing,int count=1)
        {
            w=new HeronWatch(run);
            for(int i=0;i<count;i++)w.Join(i);
        }
        void Advance(int steps)
        {
            for(int i=0;i<steps;i++){
                w.Step();Require(w.CatchKg==w.Made*25,"Lost or duplicated catch at "+w.Tick);
            }
        }
        void Act(Job job,bool alt=false)
        {
            Require(w.Use(0,++seq,job,alt),$"Expected {job} near {Player.Pos} got {w.Context(0,alt)}");
        }
        void Walk(float x,float z)
        {
            for(int n=0;n<400;n++){
                float dx=x-Player.Pos.X,dz=z-Player.Pos.Z;
                if(dx*dx+dz*dz<.004f){
                    w.Move(0,new Command{Seq=++seq});return;
                }
                Require(w.Move(0,new Command{Seq=++seq,X=Math.Clamp(dx*14,-1,1),Z=Math.Clamp(dz*14,-1,1)}),"Move");
                Advance(1);
            }
            throw new Exception($"Stuck near {Player.Pos} trying to reach {x}, {z}");
        }
        void Below()
        {
            Walk(.1f,4);Walk(1.57f,3.55f);Act(Job.Ladder);Advance(50);
            Walk(1.32f,5.72f);Walk(0,5.72f);Walk(0,8.65f);
        }
        void Stack()
        {
            Walk(-.48f,7.85f);Act(Job.Gate,true);Advance(36);
            Act(Job.Stow);Act(Job.Release,true);Advance(35);Walk(0,8.65f);
        }
#if UNITY_EDITOR
        [Test]
#endif
        public void Trip()
        {
            Start();Act(Job.Helm);Act(Job.Helm);
            Walk(0,13.6f);Walk(0,2.24f);Act(Job.Net);
            Require(!w.Use(0,++seq,Job.Net),"Early haul");
            Advance(205);Act(Job.Net);Advance(305);
            Require(w.Raw==4,"Winch yield");
            Walk(0,5.17f);Walk(-1.1f,5.17f);
            for(int i=0;i<4;i++)Act(Job.Sort);
            Walk(-1.1f,6.67f);for(int i=0;i<4;i++)Act(Job.Cut);
            for(int i=0;i<3;i++){
                Walk(-1.1f,8.17f);Act(Job.Pack);Walk(.51f,8.67f);
                if(i<2){Act(Job.Load);Advance(100);}
                else{
                    Require(!w.Use(0,++seq,Job.Load)&&Player.Box,"Chute overflow");
                    Walk(-1.1f,8.17f);Act(Job.Return);Walk(0,8.67f);
                }
            }
            Below();Act(Job.Take);Stack();Act(Job.Take);Stack();
            Require(w.Count[1]==2&&w.Shut[1]&&w.Waiting==0&&w.Cut==2,"Stowage");
            Walk(0,13.4f);Walk(-.7f,13.4f);Act(Job.Escape);Advance(51);
            Require(!Player.Lower,"Forward escape");
            Walk(0,13.6f);Walk(-.72f,14.22f);Act(Job.Helm);
        }
#if UNITY_EDITOR
        [Test]
#endif
        public void Service()
        {
            Start(Run.Jam);Act(Job.Lock);Require(!w.Use(0,++seq,Job.Unlock),"Unsafe unlock");
            Below();Act(Job.Brake);
            for(int i=0;i<8;i++){w.Move(0,new Command{Seq=++seq,Keys=Buttons.Work});Advance(10);}
            Advance(30);float at=w.Wind;Advance(45);
            Require(at>0&&at<1&&w.Wind==at,"Interrupted handwheel");
            for(int i=0;i<11;i++){w.Move(0,new Command{Seq=++seq,Keys=Buttons.Work});Advance(10);}
            Act(Job.Take);Stack();Act(Job.Inspect);Act(Job.Inspect);Act(Job.Reset);
            Walk(0,5.75f);Walk(1.35f,5.75f);Act(Job.Power);Act(Job.Power);
            Walk(1.35f,4.18f);Act(Job.Ladder);Advance(50);Walk(.5f,4.6f);Walk(.5f,8.65f);
            Act(Job.Unlock);Require(w.CanFeed&&w.Count[1]==1,"Jam recovery");
        }
#if UNITY_EDITOR
        [Test]
#endif
        public void Storm()
        {
            foreach(var scenario in new[]{Run.Even,Run.Port,Run.Spill}){
                Start(scenario,6);Advance(700);
                bool spill=scenario==Run.Spill;
                Require(w.LostToDeck==(spill?6:0)&&w.Damage==spill&&w.Boxes==48,"Unexpected storm result "+scenario);
                var copy=HeronWire.Read(HeronWire.Write(w,4),out var seat);
                Require(seat==4&&copy.Boxes==48&&copy.Damage==spill&&copy.Tick==w.Tick,"Late join");
                Advance(2300);
            }
            Start(Run.Spill);Walk(-.37f,8.65f);Act(Job.Release,true);Advance(800);
            Require(w.LostToDeck==0&&!w.Damage,"Securing P3");
        }
#if UNITY_EDITOR
        [Test]
#endif
        public void Crew()
        {
            Start(Run.Fishing,6);
            Require(!w.Move(0,new Command{Seq=1,X=float.NaN}),"Invalid direction");
            Require(w.Move(0,new Command{Seq=2,Z=1})&&!w.Move(0,new Command{Seq=1}),"Input ordering");
            Act(Job.Helm);
            Require(!w.Use(0,seq,Job.Helm),"Duplicate work");
            Advance(300);Require(w.Speed>0&&w.Throttle<.27f,"Expired input");
            w.Leave(0);Require(w.Pilot==-1&&w.Throttle==0,"Helm release");
            w.Join(0);w.Crew[2].Box=true;w.Made=1;w.Leave(2);
            Require(w.Cut==1,"Deck disconnect");
            w.Join(2);w.Crew[2].Pos=new V(0,HeronDeck.Floor,9);w.Crew[2].Box=true;w.Cut=0;
            w.Leave(2);w.Join(2);Require(w.Loose[0].On&&w.Boxes==1,"Hold disconnect");
            w.Crew[0].Pos=new V(0,HeronDeck.Floor,9);Act(Job.Pickup);Stack();
            Require(w.Count[1]==1&&w.Shut[1],"Recover loose box");
            w.Count[1]=0;
            for(int i=0;i<96;i++)w.Loose[i]=new FreeBox{X=.5f,Y=.2f,Z=9,On=true};
            var data=HeronWire.Write(w,5);
            Require(data.Length<1200&&HeronWire.Read(data,out int seat).Boxes==96&&seat==5,"Snapshot capacity");
        }
    }
}
