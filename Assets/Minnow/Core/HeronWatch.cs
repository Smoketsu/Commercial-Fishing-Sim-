using System;
using V=System.Numerics.Vector3;
using static Minnow.Heron.HeronDeck;
using static System.MathF;

namespace Minnow.Heron
{
    public enum Run : byte { Fishing, Even, Port, Spill, Jam }
    public enum Job : byte { None, Helm, Net, Sort, Cut, Pack, Load, Lock, Take, Brake, Wind, Inspect, Reset, Gate, Stow, Pickup, Power, Ladder, Escape, Chart, Repair, Remove, Release, Return, Unlock,
        // The trawl in the main game, see HeronTrawl. Each names what it leads to, so a press that arrives too late does nothing.
        FitTrawl, FitRing, Untie, TakePusher, HangUp, Toss, FitShrimp,
        TakePole, HangPole, Chum, Spray, StopSpray, // Pole-and-line fishing in Noio Bay, see PoleRig.
        FitDredge } // The scallop dredge, see HeronTrawl.
    public sealed class Hand
    {
        public bool Active,Box,Brace,Duck;
        public bool Engaged; // Busy with a crewmate, a patch, the tote or the life ring. Set in the main game only.
        public V Pos;
        public float Yaw,Pitch,Stun,Climb;
        public int Ease,Seq,Click;
        public Command Input;
        public bool Lower=>Pos.Y< -1;
    }
    public struct FreeBox
    {
        public float X,Z,Y,VX,VZ,VY,Tilt;
        public bool On;
    }
    public sealed class HeronWatch
    {
        public readonly Hand[] Crew=new Hand[6];
        public readonly int[] Count=new int[12];
        public readonly bool[] Shut=new bool[12];
        public readonly float[] Gate=new float[12];
        public readonly FreeBox[] Loose=new FreeBox[96];
        public Run Scenario;
        // True when this is the working plant of the Blue Heron in the main game (HeronShip). The crew, the helm
        // and the hull then belong to Watch, and this class only runs the net, benches, chute, racks and crates.
        public bool Fitted;
        public HeronTrawl Trawl;                       // The trawl and the fish on deck. Null in the practice scene.
        public PoleRig Poles;                          // The poles and the bait tank. Null outside Noio Bay.
        public int Haul=4;                             // Boxes of fish the next haul brings aboard. Practice always gets 4.
        public const float RingShoot=4,RingHaul=10;    // Winch seconds of the ring net, out and in. The last ones of the haul bring the bag aboard, see HeronNets. Trial.
        public float WinchPace=1;                      // How fast the winch brings the net in, see Refit. Its seconds on screen then count down faster too.
        public readonly int[] Strapped=new int[12];    // Boxes per rack already in the company's books. They stay put.
        public int Mark,DrillStart;
        public int Tick,Revision,Pilot=-1,Storm,NetPhase,Raw,Sorted,Cut,Waiting,Fault,Made,Hit,LostToDeck;
        public bool Locked,Brake,Panel,Power=true,Damage,Serviced;
        public float X,Z,Heading,Speed,Throttle,Rudder,Roll,Pitch,Heave,Drop,NetTime,Wind;
        public const float Dt=.02f;
        public const int TimeoutTicks=175;
        public float Time=>Tick*Dt;
        public int Boxes
        {
            get {int n=Waiting;foreach(var c in Count)n+=c;foreach(var h in Crew)if(h.Box)n++;foreach(var b in Loose)if(b.On)n++;return n;}
        }
        public int CatchKg=>(Boxes+Raw+Sorted+Cut)*25;
        public float Knots=>Speed/.51444444f;
        public bool CanFeed=>Power&&!Locked&&!Panel&&!Brake&&!Damage&&Fault==0&&Waiting<2&&Drop<=0;
        public HeronWatch(Run scenario=Run.Fishing)
        {
            Scenario=scenario;
            for(int i=0;i<6;i++)Crew[i]=new Hand();
            for(int i=0;i<12;i++)
            {
                Shut[i]=true;
                if(scenario==Run.Port?i<6:(scenario==Run.Even||scenario==Run.Spill)&&(i==1||i==2||i==4||i==6||i==8||i==10)) Count[i]=8;
            }
            if(scenario==Run.Spill)Shut[2]=false;
            if(scenario==Run.Jam){Waiting=1;Fault=1;}
            if(scenario!=Run.Fishing&&scenario!=Run.Jam)Storm=2;
            Made=Boxes;
        }
        public void Join(int i)
        {
            if(i<0||i>=6||Crew[i].Active)return;
            var h=Crew[i]=new Hand{Active=true,Pos=Spawn(i)};
            if(i==0){
                if(Scenario==Run.Fishing){h.Pos=new V(-.72f,1.08f,14.22f);}
                else if(Scenario==Run.Jam){h.Pos=new V(.49f,0,8.65f);h.Yaw=90;}
                else {h.Pos=new V(.1f,HeronDeck.Floor,10.52f);h.Yaw=-142;h.Pitch=19;}
            }
            for(int k=1;k<=12&&!Passable(h,h.Pos);k++)h.Pos=Spawn(i+k);
            Revision++;
        }
        public void Leave(int i)
        {
            var h=Crew[i];if(!h.Active)return;
            if(i==Pilot){Pilot=-1;Throttle=Rudder=0;}
            Spill(i);
            Crew[i]=new Hand();Revision++;
        }
        // Hand i lets go of a crate. In the hold it falls. On deck a mate puts it back on the ice bench.
        public void Spill(int i)
        {
            var h=Crew[i];if(!h.Box)return;
            if(h.Lower)ReleaseBox(h.Pos.X,h.Pos.Z,0,.4f);
            else Cut++;
            h.Box=false;Revision++;
        }
        public bool Move(int i,Command c)
        {
            if(i<0||i>=6||!c.Valid||!Crew[i].Active||c.Seq<=Crew[i].Seq)return false;
            var h=Crew[i];h.Input=c;h.Seq=c.Seq;h.Ease=18;h.Yaw=c.Yaw;h.Pitch=c.Pitch;
            return true;
        }
        public int Bay(V pos)
        {
            if(pos.Y> -1||Abs(pos.X)<.14f)return -1;
            int best=-1;float dist=.46f;
            for(int i=pos.X<0?0:6;i<(pos.X<0?6:12);i++){
                float d=Abs(pos.Z-BayZ[i]);
                if(d<dist){best=i;dist=d;}
            }
            return best;
        }
        public int Nearest(V p)
        {
            int id=-1;float range=1.25f;
            for(int j=0;j<Loose.Length;j++)if(Loose[j].On){
                float d=Range(p,Loose[j].X,Loose[j].Z);
                if(d<range){id=j;range=d;}
            }
            return id;
        }
        // Host chooses the operation again at execution. Never trust a remote slot or quantity.
        public Job Context(int i,bool alternate=false)
        {
            var h=Crew[i];V p=h.Pos;
            if(!h.Active||h.Stun>0||h.Climb>0)return Job.None;
            bool Near(float x,float z,float d)=>Range(p,x,z)<=d*d;
            if(!Fitted&&i==Pilot)return Job.Helm;
            if(!h.Lower){
                if(Poles!=null){
                    var pole=Poles.Context(this,i,alternate);
                    if(pole!=Job.None||Poles.Held(i)>=0)return pole;
                }
                if(Trawl!=null){
                    var own=Trawl.Context(this,i,alternate);
                    if(own!=Job.None||Trawl.Holds(i))return own;
                }
                if(alternate)return Job.None;    // R has jobs of its own only at the net, the poles and the racks. Everything else is on E.
                if(h.Box)return Near(1.1f,8.67f,1.21f)?Job.Load:Near(-1.77f,8.17f,1.21f)?Job.Return:Job.None;
                if(!Fitted&&Near(-.835f,14.81f,1.15f))return Job.Helm;
                if(!Fitted&&Near(.931f,14.81f,1.06f))return Job.Chart;
                if(Near(-1.442f,13.37f,.77f))return Job.Escape;
                if(Near(1.58f,3.45f,1.09f))return Job.Ladder;
                if(Near(-.48f,1.45f,1.47f))return Job.Net;
                if(Near(1.13f,8.67f,1.17f))return Locked?Job.Unlock:Job.Lock;
                if(Near(-1.77f,5.17f,1.15f))return Trawl!=null&&(Trawl.Table.Busy||Trawl.Shuck.Busy)?Job.None:Job.Sort; // Shrimp and scallops are worked with the mouse, see ShrimpTable and ShuckTable.
                if(Near(-1.77f,6.67f,1.15f))return Job.Cut;
                if(Near(-1.77f,8.17f,1.21f))return Job.Pack;
                return Job.None;
            }
            int bay=Bay(p);
            if(!h.Box&&Nearest(p)>=0&&!alternate)return Job.Pickup;
            if(bay>=0)return alternate?(Shut[bay]?Job.Gate:Job.Release):h.Box?Job.Stow:Shut[bay]?Job.Gate:Count[bay]>Strapped[bay]?Job.Remove:Job.Release;
            if(h.Box||alternate&&Nearest(p)<0)return Job.None;
            if(Near(1.57f,3.45f,1.18f))return Job.Ladder; // On R only while a loose crate beside it has E, or nobody could get out past one.
            if(Near(-1.48f,13.4f,1.05f))return Job.Escape;
            if(alternate)return Job.None;
            if(Near(1.79f,5.62f,1.24f))return Job.Power;
            if(Near(.98f,8.67f,1.14f)){
                if(Damage)return Job.Repair;
                if(Fault==1)return !Locked?Job.None:!Brake?Job.Brake:Job.Wind;
                if(Waiting>0)return Job.Take;
                if(Fault==2)return Serviced?Job.Reset:Job.Inspect;
                return Job.None;
            }
            return Job.None;
        }
        public bool Use(int i,int click,Job expected,bool alt=false)
        {
            if(i<0||i>=6||click<=Crew[i].Click||!Crew[i].Active)return false;
            var h=Crew[i];h.Click=click;
            if(expected==Job.None||Context(i,alt)!=expected)return false;
            int b=Bay(h.Pos);
            switch(expected){
                case Job.Helm:
                    if(Pilot==i){Pilot=-1;Throttle=Rudder=0;}
                    else if(Pilot<0){Pilot=i;h.Pos=new V(-.82f,1.08f,14.49f);}
                    else return false;
                    break;
                case Job.Chart:
                    // Plot the fishing run, then a reciprocal heading to leave the set.
                    Mark=Made==0?12:192;
                    break;
                case Job.Ladder:case Job.Escape:
                    bool fore=expected==Job.Escape;
                    V dest=h.Lower?(fore?new V(-1.22f,1.08f,13.31f):new V(1.57f,0,3.47f)):
                        (fore?new V(-.76f,HeronDeck.Floor,13.37f):new V(1.36f,HeronDeck.Floor,4.15f));
                    if(!Passable(h,dest))return false;
                    h.Pos=dest;h.Climb=.95f;break;
                case Job.Net:
                    if(!Power||Abs(Knots)>3||NetTime>0||!Fitted&&Raw+Sorted+Cut+Boxes>92)return false;
                    if(NetPhase==0) {NetPhase=1;NetTime=RingShoot;}
                    else if(NetPhase==2){NetPhase=3;NetTime=RingHaul;}
                    else return false;
                    break;
                case Job.Sort:if(Raw==0)return false;Raw--;Sorted++;break;
                case Job.Cut:if(Sorted==0)return false;Sorted--;Cut++;break;
                case Job.Pack:if(Cut==0)return false;Cut--;h.Box=true;break;
                case Job.Load:
                    if(!CanFeed)return false;
                    h.Box=false;Waiting++;Drop=1;break;
                case Job.Return:h.Box=false;Cut++;break;
                case Job.Unlock:case Job.Lock:
                    if(Locked&&(Fault!=0||Damage||Brake||Panel))return false;
                    Locked=!Locked;break;
                case Job.Brake:Brake=true;break;
                case Job.Wind:return false; // Continuous hold, see Step.
                case Job.Take:
                    if(Drop>0||!Power&&Fault!=2)return false;
                    Waiting--;h.Box=true;if(Waiting==1)Drop=.46f;break;
                case Job.Inspect:
                    if(!Brake||!Locked||Waiting!=0)return false;
                    if(Panel)Serviced=true;Panel=!Panel;break;
                case Job.Reset:
                    if(Panel||!Serviced||Waiting>0)return false;
                    Fault=0;Wind=0;Brake=Serviced=false;break;
                case Job.Repair:
                    if(!Locked)return false;
                    Damage=false;break;
                case Job.Power: Power=!Power;break;
                case Job.Gate:case Job.Release:
                    if(Shut[b]&&Gate[b]>.01f)return false;
                    Shut[b]=!Shut[b];break;
                case Job.Stow:
                    if(Shut[b]||Gate[b]<.97f||Count[b]>=8)return false;
                    Count[b]++;h.Box=false;break;
                case Job.Remove:
                    if(Gate[b]<.97f||Shut[b]||Count[b]<=Strapped[b])return false;
                    h.Box=true;Count[b]--;break;
                case Job.Pickup:
                    int n=Nearest(h.Pos);if(n<0)return false;
                    h.Box=true;Loose[n]=default;break;
                case Job.FitTrawl:case Job.FitRing:case Job.Untie:case Job.TakePusher:case Job.HangUp:case Job.Toss:case Job.FitShrimp:case Job.FitDredge:
                    if(Trawl==null||!Trawl.Use(this,i,expected))return false;
                    break;
                case Job.TakePole:case Job.HangPole:case Job.Chum:case Job.Spray:case Job.StopSpray:
                    if(Poles==null||!Poles.Use(this,i,expected))return false;
                    break;
                default:return false;
            }
            Revision++;return true;
        }
        bool Passable(Hand h,V p)
        {
            if(!Clear(p.X,p.Z,p.Y< -1))return false;
            foreach(var other in Crew)
                if(other!=h&&other.Active&&Abs(other.Pos.Y-p.Y)<1.4f&&Range(p,other.Pos.X,other.Pos.Z)<.285f)return false;
            if(p.Y< -1)foreach(var q in Loose)
                if(q.On&&q.Y<.4f&&Range(p,q.X,q.Z)<.25f&&Range(p,q.X,q.Z)<Range(h.Pos,q.X,q.Z))return false;
            return true;
        }
        // Bracing and walking against a grounded tote kicks it sideways.
        // Normal movement still stops against it. Step/Slide solves crate contacts.
        void Shove(Hand h,V delta)
        {
            if(!h.Lower||!h.Brace||delta.LengthSquared()<.000001f)return;
            V dir=V.Normalize(delta);
            for(int i=0;i<Loose.Length;i++){
                ref var b=ref Loose[i];
                if(!b.On||b.Y>.21f)continue;
                float x=b.X-h.Pos.X,z=b.Z-h.Pos.Z;
                if(x*x+z*z>.39f||x*dir.X+z*dir.Z<.045f)continue;
                // Move objects off the path. At a bulkhead, slide along the wall instead.
                float side=x*dir.Z-z*dir.X>=0?1:-1;
                float sx=dir.X*.61f+side*dir.Z,sz=dir.Z*.61f-side*dir.X;
                if(b.X*sx>0&&MathF.Abs(b.X)>.68f){sx=0;sz=dir.Z>=0?1:-1;}
                if(b.Z<6.86f&&sz<0||b.Z>13.60f&&sz>0){sz=0;sx=b.X>0?-1:1;}
                bool pinned=false;
                foreach(var other in Crew)if(other!=h&&other.Active&&other.Lower&&
                    Range(other.Pos,b.X+sx*.2f,b.Z+sz*.2f)<.28f)pinned=true;
                if(pinned)continue;
                b.VX+=Math.Clamp(sx-b.VX,-.19f,.19f);
                b.VZ+=Math.Clamp(sz-b.VZ,-.19f,.19f);
            }
        }
        void Walk(Hand h)
        {
            var delta=Motor.Wish(h.Input)*(Dt*(h.Brace?1.28f:h.Box?1.91f:h.Duck?1.46f:h.Input.Has(Buttons.Sprint)?4.46f:2.88f));
            Shove(h,delta);
            for(int n=0;n<2;n++){
                V v=h.Pos;if(n==0)v.X+=delta.X;else v.Z+=delta.Z;
                v.Y=Height(v.X,v.Z,h.Lower);
                if(Passable(h,v))h.Pos=v;
            }
        }
        public void Step()
        {
            Tick++;
            bool winding=false;
            for(int i=0;i<6;i++){
                var h=Crew[i];if(!h.Active)continue;
                if(h.Ease>0)h.Ease--;else h.Input=default;
                h.Stun=Max(0,h.Stun-Dt);h.Climb=Max(0,h.Climb-Dt);
                h.Brace=h.Input.Has(Buttons.Brace);h.Duck=h.Input.Has(Buttons.Duck);
                if(h.Climb>0||h.Stun>0)continue;
                // Aboard the sailing boat Motor has already walked this person. Q + walk still pushes crates.
                if(Fitted)Shove(h,Motor.Wish(h.Input)*(Dt*1.28f));
                else if(Pilot==i){
                    Throttle=Math.Clamp(Throttle+h.Input.Z*Dt*.62f,-1,1);
                    Rudder+=Math.Clamp(h.Input.X-Rudder,-Dt*1.44f,Dt*1.44f);
                }else Walk(h);
                if(h.Input.Has(Buttons.Work)&&Context(i)==Job.Wind)winding=true;
            }
            if(winding&&(Wind=Min(1,Wind+Dt*.29f))>=1){Fault=2;Revision++;}
            if(Power&&NetTime>0&&Abs(Knots)<3.5f){
                NetTime=Max(0,NetTime-Dt*(NetPhase==3?WinchPace:1));
                if(NetTime==0){
                    if(NetPhase==1)NetPhase=2;
                    else {NetPhase=0;Raw+=Haul;Made+=Haul;}
                    Revision++;
                }
            }
            if(Power&&!Locked&&!Damage&&Fault==0&&Drop>0){
                float next=Max(0,Drop-Dt*.55f);
                if(Drop>.148f&&next<=.148f&&Waiting==1&&(Fitted?Abs(Roll)>10:Abs(Roll)>20&&Storm==2)){
                    Fault=1;Drop=0;Revision++;
                }else Drop=next;
            }
            if(!Fitted)AdvanceHull();
            for(int b=0;b<12;b++){
                bool forced=Scenario==Run.Spill&&b==2&&Tick<502;
                Gate[b]=Math.Clamp(Gate[b]+(Shut[b]||forced?-1:1)*Dt*1.55f,0,1);
                if(!Shut[b]&&Gate[b]>=.88f&&Count[b]>(Fitted?Strapped[b]:2)&&Side(b)*Roll>(Fitted?9:15)&&Tick%7==0){
                    int k=--Count[b];
                    ReleaseBox(Side(b)*.92f,BayZ[b],-Side(b)*(1.6f+.4f*(k%4)),.25f+.29f*(k%4));
                    Revision++;
                }
            }
            for(int j=0;j<Loose.Length;j++)if(Loose[j].On)Slide(ref Loose[j],j);
        }
        void AdvanceHull()
        {
            float kg=CatchKg;
            float thrust=Power?Throttle*(Throttle<0?37000:43000):0;
            Speed+=Dt*(thrust-1480*Speed*Abs(Speed))/(1.07f*(141506+kg));
            Heading+=Dt*Rudder*Speed*1.69f;
            if(Abs(Heading)>360)Heading%=360;
            X+=Speed*Dt*Sin(Heading*PI/180);Z+=Speed*Dt*Cos(Heading*PI/180);
            float moment=0;
            for(int b=0;b<12;b++)moment+=Side(b)*Count[b]*25*1.6575f;
            foreach(var q in Loose)if(q.On)moment+=25*q.X;
            float list=-Atan(moment/((141506+kg)*.92f))*180/PI;
            float a=Time-11.1f,sea=Storm==2?1:Storm==1?.35f:.074f;
            Roll=list-sea*((12.1f+8.25f*Exp(-a*a/12.5f))*Cos(2*PI*a/5.94f)+3.8f*Cos(2*PI*a/4.36f))-Rudder*Speed*.45f;
            Pitch=sea*(3.75f*Sin(.83f*a+.15f)+1.42f*Cos(1.9f*a+.93f));
            Heave=1.3f-kg/113500+sea*.63f*Sin(1.0578f*a);
        }
        void ReleaseBox(float x,float z,float vx,float y)
        {
            for(int j=0;j<Loose.Length;j++)if(!Loose[j].On){
                Loose[j]=new FreeBox{X=x,Z=z,Y=y,VX=vx,VZ=.38f*Sin(3.7f*j+1),On=true};
                LostToDeck++;return;
            }
            throw new InvalidOperationException("More than 96 crates");
        }
        void Slide(ref FreeBox q,int index)
        {
            q.VY-=Dt*9.81f;q.Y+=q.VY*Dt;
            if(q.Y<.147f){q.Y=.147f;q.VY=Abs(q.VY)>.6f?-q.VY*.18f:0;}
            else q.Tilt=Min(90,q.Tilt+Dt*155);
            q.VX-=Dt*9.81f*Sin(Roll*PI/180);
            q.VZ+=Dt*9.81f*Sin(Pitch*PI/180);
            if(q.Y<.15f){
                q.VX-=Math.Clamp(q.VX,-Dt*2.83f,Dt*2.83f);
                q.VZ-=Math.Clamp(q.VZ,-Dt*1.21f,Dt*1.21f);
            }
            q.X+=q.VX*Dt;q.Z+=q.VZ*Dt;
            foreach(var h in Crew)if(h.Active&&h.Lower&&!h.Brace&&h.Stun==0&&Abs(q.VX)>1.55f&&Range(h.Pos,q.X,q.Z)<.29f){
                h.Stun=1.4f;q.VX*=-.3f;Hit++;Revision++;
            }
            if(!Damage&&q.X>.59f&&q.VX>1.5f&&Abs(q.Z-8.67f)<.42f){Damage=true;Revision++;}
            for(int k=0;k<index;k++)if(Loose[k].On){
                ref FreeBox p=ref Loose[k];float dx=q.X-p.X,dz=q.Z-p.Z;
                float dist=Sqrt(dx*dx+dz*dz);
                if(dist>=.56f||Abs(p.Y-q.Y)>.29f)continue;
                if(dist<.001f){dx=0;dz=1;}else{dx/=dist;dz/=dist;}
                float overlap=(.56f-dist)*.5f;
                p.X-=dx*overlap;q.X+=dx*overlap;p.Z-=dz*overlap;q.Z+=dz*overlap;
                float kick=Min(0,(q.VX-p.VX)*dx+(q.VZ-p.VZ)*dz)*.56f;
                q.VX-=kick*dx;p.VX+=kick*dx;q.VZ-=kick*dz;p.VZ+=kick*dz;
                Bound(ref p);
            }
            Bound(ref q);
        }
        static void Bound(ref FreeBox q)
        {
            if(Abs(q.X)>.735f){q.X=Math.Clamp(q.X,-.735f,.735f);q.VX*=-.25f;}
            if(q.Z<6.78f||q.Z>13.68f){q.Z=Math.Clamp(q.Z,6.78f,13.68f);q.VZ*=-.24f;}
        }
    }
}
