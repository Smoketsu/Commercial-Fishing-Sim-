using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        // Follow the mould profile up the outer wall, across the lip and down
        // inside the lining. Each ring has five segments per quarter radius.
        void InsulatedChest()
        {
            const float x=-1.64f,z=-.35f;
            const string resin="157477",rib="218A87",liner="D0E3DD";
            V centre=P(x,0,z);
            V[] prior=null;
            void Ring(string colour,float y,float half,float radius)
            {
                var next=new V[24];
                for(int k=0;k<24;k++)
                {
                    float a=(k/6+k%6*.2f)*PI*.5f;
                    var corner=P(k<6 || k>=18 ? 1:-1,0,k<12 ? 1:-1);
                    next[k]=centre+Y*y+corner*P(half-radius,0,half+.2f-radius)+radius*P(Cos(a),0,Sin(a));
                }
                for(int k=0;k<24;k++)
                {
                    int m=(k+1)%24;
                    if(prior==null) Tri(colour,-Y,centre+Y*y,next[k],next[m]);
                    else Panel(colour,V.Cross(next[k]-prior[k],next[m]-next[k]),prior[k],next[k],next[m],prior[m]);
                }
                prior=next;
            }
            void Cap(string colour)
            {
                for(int i=0;i<24;i++) Tri(colour,Y,centre+Y*prior[i].Y,prior[i],prior[(i+1)%24]);
                prior=null;
            }

            Start("Ice station");
            Ring(Dark,.024f,.365f,.057f);
            Ring(Rubber,.052f,.396f,.064f);
            Ring(Blue,.104f,.398f,.064f);
            Ring(resin,.124f,.388f,.061f);
            Ring(resin,.555f,.411f,.071f);
            Ring(rib,.571f,.424f,.078f);
            Ring(resin,.604f,.424f,.078f);
            Ring(Blue,.609f,.416f,.078f);
            Ring(rib,.690f,.419f,.075f);
            Ring(liner,.705f,.411f,.071f);
            Ring(White,.708f,.359f,.049f);
            Ring(liner,.694f,.345f,.046f);
            Ring(liner,.505f,.341f,.043f);
            Cap(liner);
            foreach(int s in Sides)
            {
                Bevel(Rubber,x,.023f,z+s*.458f,.728f,.046f,.115f,.012f);
                Bevel(Blue,x,.429f,z+s*.596f,.335f,.138f,.045f,.02f);
                Pipe(Steel,P(x-.142f,.455f,z+s*.637f),P(x+.142f,.455f,z+s*.637f),.018f);
                Pipe(Rubber,P(x-.099f,.455f,z+s*.637f),P(x+.099f,.455f,z+s*.637f),.024f,14);
                foreach(int j in Sides)
                {
                    Bevel(rib,x+j*.136f,.437f,z+s*.616f,.056f,.121f,.081f,.015f);
                    Bevel(rib,x+j*.392f,.337f,z+s*.482f,.047f,.45f,.067f,.017f);
                }
                float l=z+s*.379f;
                Bevel(Dark,x+.417f,.621f,l,.037f,.16f,.109f,.009f);
                Bevel(Steel,x+.436f,.618f,l,.016f,.128f,.081f,.007f);
                Pipe(Alloy,P(x+.448f,.661f,l-.05f),P(x+.448f,.661f,l+.05f),.012f);
                Bevel(Rubber,x+.451f,.603f,l,.021f,.104f,.064f,.009f);
                Bevel(Gold,x+.46f,.571f,l,.018f,.028f,.064f,.005f);
                Pipe(Steel,P(-2.045f,.735f,l-.091f),P(-2.045f,.735f,l+.091f),.027f,14);
                for(int j=-1;j<=1;j++)
                    Bevel(rib,x+.398f,.335f,z+s*(.24f+j*.067f),.035f,.281f,.036f,.012f);
            }
            V drain=P(x+.38f,.167f,z-.385f);
            Pipe(Rubber,drain,drain+X*.031f,.048f,16);
            Pipe(White,drain+.031f*X,drain+.055f*X,.034f,10);
            Bevel(Blue,x+.411f,.374f,z,.034f,.138f,.328f,.012f);
            Mark("ICE",White,P(x+.431f,.373f,z),Z,Y,.015f);

            // Keep the centre clear above the ice bed for the removable tray.
            var rng=new System.Random(487);
            float R()=>(float)rng.NextDouble();
            Ring("A7CBD0",.52f,.336f,.05f);
            Ring(liner,.545f,.337f,.05f);
            Cap("B9D7DF");
            for(int i=0;i<440;i++)
            {
                float u=R()*.602f-.301f,v=R()*.958f-.479f;
                float a=R()*PI, r=.014f+.023f*R();
                V across=P(Cos(a),0,Sin(a)),along=V.Cross(across,Y);
                float y=.544f+.018f*R()+(Abs(v)>.39f ? .041f*R():0);
                Beam(i%3==0 ? White:i%3==1 ? liner:"B9D7DF",P(x+u,y,z+v),
                    r*(across+.42f*Y),.019f*(Y-.42f*across),along*.023f);
            }

            Start("Ice lid",P(-2.045f,.735f,z));
            Ring(liner,.703f,.338f,.045f);
            Ring(Rubber,.710f,.402f,.066f);
            Ring(Rubber,.719f,.406f,.066f);
            Ring(White,.728f,.424f,.077f);
            Ring(White,.787f,.424f,.077f);
            Ring(White,.806f,.408f,.071f);
            Ring(White,.81f,.393f,.069f);
            Ring(White,.81f,.348f,.059f);
            Ring(liner,.801f,.338f,.052f);
            Cap(liner);
            for(int i=-5;i<=5;i++) Bevel(White,x,.806f,z+i*.087f,.559f,.012f,.04f,.005f);
            foreach(int s in Sides)
            {
                Bevel(Alloy,x+.423f,.752f,z+s*.379f,.022f,.056f,.09f,.007f);
                Bevel(Dark,x+.436f,.738f,z+s*.379f,.014f,.023f,.067f,.004f);
                Pipe(Steel,P(x+.32f,.8f,z+s*.131f),P(x+.32f,.855f,z+s*.131f),.017f);
            }
            Pipe(Alloy,P(x+.32f,.855f,z-.146f),P(x+.32f,.855f,z+.146f),.016f);
            Pipe(Rubber,P(x+.32f,.855f,z-.103f),P(x+.32f,.855f,z+.103f),.021f,14);
        }
    }
}
