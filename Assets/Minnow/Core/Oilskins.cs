using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // One local pair, independent of equipped tools. The renderer only needs to
    // upload vertices after the initial build. Each row is a transverse section.
    public sealed class Oilskins
    {
        public enum Finish { Jacket, Reflector, Seal, Rubber, Grip }
        public readonly V[] Points=new V[2048];
        public readonly int[][] Triangles=new int[5][];
        public readonly int[] Count=new int[5];
        public int Used {get;private set;}
        // Detailed gloves are shown on these arms, so only the sleeves are drawn, starting over the glove's cuff. Set before the first Arm.
        public bool Gloved;
        public SeaMotion.Palm Left,Right;                       // The hands last drawn, for the modelled crew and the gloves to copy.
        public readonly V[] Back=new V[2];                      // From each wrist toward its elbow, length one. Left, then right.
        public readonly bool[] Blades=new bool[2];              // Whether that hand holds its index and middle finger out.
        bool indexed;
        V across,up;
        int band;

        public Oilskins()
        {
            for(int i=0;i<5;i++) Triangles[i]=new int[6144];
        }
        public void Begin()=>Used=0;
        public void FinishPair()=>indexed=true;
        void Row(V centre,float width,float depth,Finish finish,bool first=false,float wrinkle=0)
        {
            const int N=10;
            int start=Used;
            for(int j=0;j<N;j++)
            {
                float a=j*(2*PI/N);
                var r=across*(width*Cos(a))+up*(depth*Sin(a));
                Points[Used++]=centre+r*(1+wrinkle*Sin(3*a+band*2.1f));
                if(first || indexed) continue;
                int k=(int)finish, at=Count[k], a0=start+j,b0=start+(j+1)%N;
                var tris=Triangles[k];
                tris[at++]=a0-N;tris[at++]=b0-N;tris[at++]=a0;
                tris[at++]=a0;tris[at++]=b0-N;tris[at++]=b0;
                Count[k]=at;
            }
            band++;
        }
        void Basis(V forward,V hint)
        {
            var x=V.Cross(hint,forward);
            if(x.LengthSquared()<.00001f) x=V.Cross(V.UnitX,forward);
            if(x.LengthSquared()<.00001f) x=V.Cross(V.UnitZ,forward);
            across=V.Normalize(x);
            up=V.Normalize(V.Cross(forward,across));
        }
        // side: -1 left, 1 right. shoulder, elbow: joints. hand: the wrist and the grip. scissors: the sign, for rock paper scissors.
        public void Arm(int side,V shoulder,V elbow,SeaMotion.Palm hand,bool scissors=false)
        {
            if(side<0)Left=hand;else Right=hand;
            var wrist=hand.Wrist;
            V axis=elbow-wrist;
            float length=axis.Length();
            V dir=length>.001f ? axis/length:-hand.Forward;
            Back[side<0 ? 0:1]=dir;Blades[side<0 ? 0:1]=scissors;
            // Parallel transport the sleeve cross section through a radiused
            // elbow. Keep the cuff near the wrist as the jacket bunches inside.
            V upper=shoulder-elbow;
            V back=V.Normalize(upper);
            float flex=Math.Clamp((1-V.Dot(dir,back))*.65f,0,1);
            Basis(dir,hand.Up);
            band=0;
            void Sleeve(float at,float radius,Finish kind,float fold=0,bool start=false)
                =>Row(wrist+axis*at,radius,radius*.94f,kind,start,fold);
            if(Gloved)
            {
                Sleeve(.1f,.03f,Finish.Seal,0,true);             // Inside the glove's cuff, so nobody sees into the sleeve.
                Sleeve(.1f,.055f,Finish.Seal);
                Sleeve(.155f,.054f,Finish.Seal);
                Sleeve(.17f,.063f,Finish.Jacket);
                Sleeve(.23f,.069f,Finish.Jacket,.05f);
            }
            else
            {
                Sleeve(-.036f,.037f,Finish.Rubber,0,true);
                Sleeve(.13f,.049f,Finish.Rubber);
                Sleeve(.19f,.052f,Finish.Grip);
                Sleeve(.22f,.056f,Finish.Seal);
                Sleeve(.25f,.054f,Finish.Seal);
                Sleeve(.265f,.052f,Finish.Seal);
                Sleeve(.28f,.055f,Finish.Seal);
            }
            Sleeve(.295f,.064f,Finish.Jacket);
            Sleeve(.36f,.073f,Finish.Jacket,.065f);
            Sleeve(.415f,.068f,Finish.Jacket,.057f);
            Sleeve(.49f,.075f,Finish.Jacket);
            Sleeve(.51f,.076f,Finish.Seal);
            Sleeve(.611f,.077f,Finish.Reflector);
            Sleeve(.634f,.077f,Finish.Seal);
            Sleeve(.687f,.082f,Finish.Jacket,.045f);
            var startBend=V.Lerp(wrist,elbow,.71f);
            var endBend=V.Lerp(elbow,shoulder,.29f);
            for(int i=0;i<=6;i++)
            {
                float t=i/6f;
                V a=V.Lerp(startBend,elbow,t),b=V.Lerp(elbow,endBend,t);
                Basis(V.Normalize(b-a),up);
                float r=.088f+.006f*Sin(i*2.4f)+.008f*flex;
                Row(V.Lerp(a,b,t),r,r*.94f,Finish.Jacket,false,.045f+.06f*flex);
            }
            Row(elbow+.46f*upper,.093f,.09f,Finish.Jacket,false,.062f);
            Row(elbow+.61f*upper,.1f,.098f,Finish.Jacket,false,.051f);
            Row(elbow+.89f*upper,.106f,.103f,Finish.Jacket,false,.043f);
            Row(shoulder,.095f,.092f,Finish.Jacket);
            Row(shoulder+.12f*upper,.001f,.001f,Finish.Jacket);

            if(Gloved)return;
            V f=hand.Forward,n=hand.Up;
            Basis(f,n);
            V x=across;
            Row(wrist-.026f*f,.011f,.011f,Finish.Rubber,true);
            Row(wrist,.043f,.032f,Finish.Rubber);
            Row(wrist+.052f*f,.056f,.029f,Finish.Rubber);
            Row(wrist+.077f*f,.056f,.026f,Finish.Rubber);
            Row(wrist+.09f*f,.051f,.021f,Finish.Rubber);
            Row(wrist+.101f*f,.038f,.003f,Finish.Rubber);
            // The four fingers curl through proximal, middle and distal joints.
            for(int j=0;j<4;j++)
            {
                float u=(j-1.5f)*side;
                float curl=scissors ? j<2 ? 0:1:hand.Curl;      // Scissors: index and middle finger out.
                float scale=j==3 ? .79f:j==1 ? 1:.92f;
                var p=wrist+f*(.089f-.004f*Abs(u))+x*(u*.026f);
                float r=j==3 ? .012f:.014f;
                V forward=V.Normalize(f+x*(u*(scissors && j<2 ? .22f:.081f)*(1-curl)));
                Basis(forward,n);
                Row(p-f*.016f,r*.86f,r,Finish.Rubber,true);
                Row(p,r,r*1.16f,Finish.Rubber);
                for(int k=0;k<3;k++)
                {
                    float bend=Math.Clamp(curl+(j-1.5f)*.075f*Sin(PI*curl),0,1);
                    float a=.025f+bend*(.49f+.85f*k);
                    V along=forward*Cos(a)-n*Sin(a);
                    Basis(along,n*Cos(a)+forward*Sin(a));
                    p+=along*(scale*(k==0 ? .042f:k==1 ? .026f:.019f));
                    var material=k==2 ? Finish.Grip:Finish.Rubber;
                    Row(p-along*.006f,r*.92f,r,material);
                    Row(p,r,r,material);
                    r*=.89f;
                    if(k==2) Row(p+along*.009f,.003f,.003f,material);
                }
            }
            V thumb=wrist+.032f*f-side*.036f*x-.01f*n;
            V outwards=V.Normalize(f*.68f-x*side-.27f*n);
            Basis(outwards,n);
            Row(thumb-outwards*.024f,.012f,.016f,Finish.Rubber,true);
            Row(thumb,.023f,.023f,Finish.Rubber);
            thumb+=outwards*.045f;
            Row(thumb,.019f,.019f,Finish.Rubber);
            V tip=V.Normalize(f+x*side*(hand.Curl*1.18f-.22f)-n*(.21f+.73f*hand.Curl));
            Basis(tip,n);
            Row(thumb+tip*.022f,.017f,.016f,Finish.Rubber);
            Row(thumb+tip*.039f,.015f,.014f,Finish.Grip);
            Row(thumb+tip*.048f,.003f,.003f,Finish.Grip);
        }
    }
}
