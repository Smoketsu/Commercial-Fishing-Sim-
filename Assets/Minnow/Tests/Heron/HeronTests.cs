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
            Require(!HeronDeck.Clear(-2.88f,9.63f,false)&&!HeronDeck.Clear(2.97f,1.16f,false),"Mast and exhaust keep-outs");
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

#if UNITY_EDITOR
        [Test]
#endif
        public void SixMuster()
        {
            Start(Run.Fishing,6);
            Require(!HeronDeck.Clear(-2.88f,9.63f,false)&&!HeronDeck.Clear(2.97f,1.16f,false),"Mast and exhaust keep-outs");
            for(int i=0;i<6;i++){
                var p=w.Crew[i].Pos;
                Require(HeronDeck.Clear(p.X,p.Z,false)&&Math.Abs(p.X)>.54f,"Invalid muster "+i);
                for(int j=0;j<i;j++)
                    Require(V.Distance(p,w.Crew[j].Pos)>.54f,"Overlapping crew");
            }
            Walk(0,13.4f);Walk(0,2.35f);
            var old=w.Crew[2].Pos;
            w.Leave(2);w.Crew[4].Pos=old;w.Join(2);
            Require(V.Distance(old,w.Crew[2].Pos)>.54f,"No fallback berth");
            w.Crew[3].Pos=new V(1.57f,0,3.47f);
            w.Crew[5].Pos=new V(1.36f,HeronDeck.Floor,4.15f);
            Require(!w.Use(3,1,Job.Ladder),"Occupied landing");
            w.Leave(5);Require(w.Use(3,2,Job.Ladder),"Reopened landing");
            w.Crew[3].Climb=0;w.Crew[3].Pos=new V(.04f,HeronDeck.Floor,8.37f);
            w.Crew[4].Pos=new V(.06f,HeronDeck.Floor,9.04f);
            w.Waiting=w.Made=1;
            var job=w.Context(4);
            Require(job==Job.Take&&w.Use(3,3,Job.Take)&&!w.Use(4,1,job),"Contested crate");
            w.Leave(3);w.Leave(3);
            Require(w.Boxes==1&&w.LostToDeck==1&&w.Loose[0].On,"Disconnect settlement");
        }
#if UNITY_EDITOR
        [Test]
#endif
        public void Shove()
        {
            Start(Run.Spill);Advance(720);
            Require(w.Damage&&w.LostToDeck==6,"Spill setup");
            // Stick to the center until blocked, pick up a crate, then kick a path
            // to the P3 gate without using either overflow rack.
            Walk(0,10.55f);
            bool blocked=false;
            for(int k=0;k<180;k++){
                float z=Player.Pos.Z;
                w.Move(0,new Command{Seq=++seq,Z=-1});Advance(1);
                if(Math.Abs(z-Player.Pos.Z)<.001f){blocked=true;break;}
            }
            Require(blocked,"Spill must obstruct normal movement");
            Act(Job.Pickup);
            for(int k=0;k<300;k++){
                float dx=-.37f-Player.Pos.X,dz=8.65f-Player.Pos.Z;
                if(w.Context(0)==Job.Stow&&w.Bay(Player.Pos)==2)break;
                w.Move(0,new Command{Seq=++seq,X=Math.Clamp(dx*4,-1,1),Z=Math.Clamp(dz*4,-1,1),Keys=Buttons.Brace});
                Advance(1);
            }
            w.Move(0,new Command{Seq=++seq});
            Require(w.Bay(Player.Pos)==2,"Could not push to P3 from "+Player.Pos);
            Act(Job.Stow);Act(Job.Release,true);Advance(60);
            Require(w.Count[2]==3&&w.Boxes==48&&w.CatchKg==1200,"Cargo after kick");
        }
#if UNITY_EDITOR
        [Test]
#endif
        public void SixDelayed()
        {
            Start(Run.Fishing,6);w.DrillStart=100;w.Storm=1;
            var bots=new HeronDrill[6];
            var actions=new int[6];var packets=new byte[6,8][];
            for(int i=0;i<6;i++)bots[i]=new HeronDrill();
            for(int step=0;step<3600;step++){
                for(int i=0;i<6;i++){
                    if(step%2==0)packets[i,step%8]=HeronWire.Write(w,i);
                    if(step<6)continue;
                    var copy=i==0?w:HeronWire.Read(packets[i,((step-6)/2*2)%8],out _);
                    var command=bots[i].Sample(copy,i,step+1);
                    if((step+i)%13!=0)w.Move(i,command);
                    if(bots[i].Action!=Job.None&&w.Use(i,step+1,bots[i].Action,bots[i].Alternate))actions[i]++;
                }
                if(step==775||step==843)w.Power=!w.Power;
                Advance(1);
                if(w.Mark==192&&w.Shut[2]&&w.Shut[8])break;
            }
            Require(w.Mark==192&&w.Count[2]==2&&w.Count[8]==2&&w.Shut[2]&&w.Shut[8]&&w.CatchKg==100
                &&Array.TrueForAll(actions,n=>n>0),"Delayed drill incomplete "+string.Join("/",actions));
        }
    }
}
