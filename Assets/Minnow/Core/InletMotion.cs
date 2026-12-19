using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    public enum InletMotion
    {
        Fixed,Flash,Door,Lamps,Buyer,Cable,Stack,Boat,Unload,Flag,Worker,Lean,Sleeve,Load,
        Back,Fluke,Blow,Seal,Rest,Look,Contact,Bird,Wing,Fry
    }

    public struct InletPose
    {
        public V Position,Scale;
        public Q Rotation;
        public bool Visible;
        public int Water;
    }

    public sealed class InletMotionSet
    {
        public readonly SurfacePose[] Surface=new SurfacePose[5];
        public Passage Pass;
        public void Sample(in InletFrame f)
        {
            Pass=Inlet.Schedule(f);
            for(int i=0;i<3;i++)Surface[i]=Inlet.Cetacean(f,Pass,i);
            for(int i=0;i<2;i++)Surface[3+i]=Inlet.Seal(f,i);
        }
        static float S(float a,float b,float t)=>Inlet.Ease(a,b,t);
        static V X=>V.UnitX;
        static V Y=>V.UnitY;
        static V Z=>V.UnitZ;
        static Q Turn(float yaw,float pitch=0,float roll=0)=>Q.CreateFromYawPitchRoll(yaw,pitch,roll);
        static float BirdTime(int i,float t)=>(t+i*8.45f)%(31+i*1.6f);
        static float Flight(float u)=>S(5,6,u)*S(16,14.8f,u);
        static readonly V[] Roost={new V(-11.76f,1.6f,-100.98f),new V(-11.76f,1.6f,-93.49f),
            new V(-14,6.7f,-88),new V(-17.8f,9.37f,-96),new V(-17.8f,9.37f,-105.5f),
            new V(-21,9.37f,-86.5f),new V(-25,9.37f,-96),new V(-11.76f,1.6f,-111.06f)};
        public InletPose Pose(InletMotion kind,int id,V origin,in InletFrame f)
        {
            var p=new InletPose{Position=origin,Rotation=Q.Identity,Scale=V.One,Visible=true,Water=-1};
            float t=f.Shift;
            switch(kind)
            {
                case InletMotion.Flash:
                    p.Scale=new V(1,.21f+.79f*Pow(Max(0,Cos(t*PI/3)),36),1);break;
                case InletMotion.Door:
                    p.Scale.Y=f.Storm?1:.09f+.91f*S(-.82f,-1,Cos(.108f*t));
                    p.Position.Y+=3.23f*(1-p.Scale.Y);break;
                case InletMotion.Lamps:p.Visible=f.Late>.38f || f.Storm;break;
                case InletMotion.Buyer:p.Visible=f.Buyer && !f.Return;break;
                case InletMotion.Stack:p.Visible=f.Late<.25f+id*.31f;break;
                case InletMotion.Cable:p.Rotation=Turn(0,(f.Storm?.109f:.054f)*Sin(1.87f*t)*(.62f+.38f*Cos(.37f*t)));break;
                case InletMotion.Flag:p.Rotation=Turn(f.Wind<0?3.04f:-.1f,0,.13f*Sin(5*t));break;
                case InletMotion.Boat:p.Water=5;p.Rotation=Turn(0,.013f*Sin(t*1.2f),.017f*Sin(t));break;
                case InletMotion.Unload:
                    p.Position.Y=f.Storm?0:.54f*S(.36f,.84f,f.Late)*(.5f+.5f*Sin(t*.72f));break;
                case InletMotion.Worker:
                    p.Position.X-=f.Storm?2.55f:f.Late*.44f;
                    p.Rotation=Turn(id==0?-.59f:PI-.38f);break;
                case InletMotion.Lean:
                case InletMotion.Sleeve:
                case InletMotion.Load:
                    int who=kind==InletMotion.Sleeve?id/2:id;
                    float u=(t+who*4.7f)%(who==0?13.4f:10.1f);
                    float grab=S(1,2.5f,u)*S(9.3f,8,u);
                    float lift=S(2.6f,3.8f,u)*S(7.9f,6.9f,u);
                    float move=S(3.7f,5.05f,u)*S(6.9f,5.65f,u);
                    float lean=grab*(.72f-.49f*lift)+.045f*Sin(t);
                    V load=new V(0,.34f+.51f*lift,.66f-.22f*move);
                    if(who==1) load=new V(0,.6f+.2f*lift,.68f-.33f*move);
                    if(kind==InletMotion.Load) p.Position=load;
                    else if(kind==InletMotion.Lean)p.Rotation=Turn((1-grab)*.41f*Sin(t),lean);
                    else
                    {
                        float side=id%2==0?-1:1;
                        p.Position=new V(side*.24f,.79f+.45f*Cos(lean),.45f*Sin(lean));
                        V delta=V.Lerp(new V(side*.06f,-.59f,.09f),load+X*side*.28f-p.Position,grab);
                        p.Rotation=Turn(Atan2(delta.X,delta.Z),-Asin(delta.Y/delta.Length()));
                        p.Scale.Z=delta.Length();
                    }
                    break;
                case InletMotion.Back:
                case InletMotion.Seal:
                case InletMotion.Contact:
                case InletMotion.Blow:
                    int k=kind==InletMotion.Seal?id+3:id;
                    var a=Surface[k];p.Visible=a.Active;p.Position=a.Point;
                    p.Water=k;
                    if(kind==InletMotion.Contact)
                    {
                        p.Visible&=a.Contact>.022f;
                        p.Position.Y=.024f;
                        float r=(k==2?5.4f:1)*(.84f+.42f*(1-a.Contact));
                        p.Scale=new V(r,a.Contact,r);
                        p.Rotation=Turn(k<3?PI*.5f:0);
                    }
                    else if(kind==InletMotion.Blow)
                    {
                        p.Visible&=a.Breath>.025f;p.Position.Y=.86f;
                        p.Scale=new V(a.Breath);
                        p.Rotation=Turn(0,.08f,-.33f*f.Wind);
                    }
                    else
                    {
                        p.Rotation=a.Rotation;
                        if(k==3 && a.Point.Y>.5f)p.Water=-1;
                    }
                    break;
                case InletMotion.Rest:p.Rotation=Turn(-1.38f+id*.22f,-.09f);break;
                case InletMotion.Look:p.Rotation=Turn(id<2?Surface[id+3].Look:.52f*Sin(t*.54f+id),-.18f+.1f*Sin(t+id));break;
                case InletMotion.Fluke:p.Rotation=Turn(0,.32f*Sin(Surface[id].Roll-.6f));break;
                case InletMotion.Bird:
                case InletMotion.Wing:
                    int bird=kind==InletMotion.Wing?id/2:id;
                    float clock=BirdTime(bird,t);
                    float flight=bird==7 || f.Storm?0:Flight(clock);
                    float step=S(1,2,clock)*S(4,3,clock);
                    if(kind==InletMotion.Bird)
                    {
                        p.Visible=f.Buyer || bird>=3 && bird<=6;
                        float v=S(5,16,clock)*2*PI;
                        p.Position=Roost[bird]+new V(5*Sin(v),flight*(2+3*(1-Cos(v))),5*(1-Cos(v))+.118f*step);
                        if(f.Storm||bird==7)p.Position=Roost[bird];
                        p.Rotation=Turn(1.57f-v,.61f*step-.18f*flight,-.29f*flight);
                    }
                    else
                    {
                        float sign=id%2==0?-1:1;
                        float flap=Sin(t*13+bird)*(.64f-.56f*S(8,10,clock));
                        p.Rotation=bird==7?Turn(0,0,sign*(.48f+.15f*Sin(t))):
                            Turn(sign*(1-flight)*1.36f,0,sign*(flap*flight+.15f));
                        p.Scale.X=bird==7?1:.36f+.64f*flight;
                    }
                    break;
                case InletMotion.Fry:
                    p.Position+=new V(.66f*Sin(t),-.94f,1.23f*Sin(t*.78f));
                    float scatter=S(8,3,Inlet.Range(p.Position,f.Hull));
                    p.Position.Y-=.67f*scatter;
                    p.Scale.X=1+.55f*scatter;
                    p.Rotation=Turn(.66f*Sin(t*2)+PI*S(-.3f,.3f,Cos(t*.78f)));
                    p.Water=6;p.Visible=f.Buyer && !f.Return && f.Clearance(p.Position)>0;
                    break;
            }
            return p;
        }
    }
}
