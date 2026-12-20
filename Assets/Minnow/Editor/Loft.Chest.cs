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
            const float x=IceStation.X,z=IceStation.Z;
            const string resin=Finishes.Tub,rib="218A87",liner="D0E3DD";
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
            Ring(Blue,.081f,.396f,.064f);
            Ring(Rubber,.086f,.391f,.064f);
            Ring(resin,.108f,.394f,.064f);
            Ring(resin,.124f,.388f,.061f);
            Ring(resin,.144f,.37f,.06f);
            Ring(resin,.478f,.398f,.071f);
            Ring(resin,.504f,.415f,.072f);
            Ring(rib,.52f,.415f,.072f);
            Ring(Blue,.524f,.403f,.072f);
            Ring(resin,.555f,.411f,.071f);
            Ring(rib,.571f,.424f,.078f);
            Ring(resin,.604f,.424f,.078f);
            Ring(Blue,.609f,.416f,.078f);
            Ring(rib,.690f,.419f,.075f);
            Ring(liner,.705f,.411f,.071f);
            Ring(White,IceStation.Rim,.359f,.049f);
            Ring(liner,.694f,IceStation.Width/2,IceStation.Corner);
            Ring(liner,.505f,.341f,.043f);
            Cap(liner);
            foreach(int s in Sides)
            {
                Bevel(Rubber,x,.023f,z+s*.458f,.728f,.046f,.115f,.012f);
                Bevel(Blue,x,.429f,z+s*.596f,.355f,.138f,.045f,.02f);
                // Dropped grip with two proud end cheeks and through pins.
                foreach(int end in Sides)
                    Pipe(Alloy,P(x+end*.155f,.455f,z+s*.637f),P(x+end*.169f,.455f,z+s*.637f),.016f,8);
                Pipe(Steel,P(x-.142f,.455f,z+s*.637f),P(x+.142f,.455f,z+s*.637f),.018f);
                Pipe(Rubber,P(x-.099f,.455f,z+s*.637f),P(x+.099f,.455f,z+s*.637f),.024f,14);
                foreach(int j in Sides)
                {
                    Bevel(rib,x+j*.136f,.437f,z+s*.616f,.056f,.121f,.081f,.015f);
                    Bevel(resin,x+j*.382f,.309f,z+s*.482f,.069f,.478f,.092f,.025f);
                }
                float l=z+s*.379f;
                Bevel(Dark,x+.417f,.621f,l,.037f,.16f,.109f,.009f);
                Bevel(Steel,x+.436f,.618f,l,.016f,.128f,.081f,.007f);
                Pipe(Alloy,P(x+.448f,.661f,l-.05f),P(x+.448f,.661f,l+.05f),.012f);
                Bevel(Rubber,x+.451f,.603f,l,.021f,.104f,.064f,.009f);
                Bevel(Gold,x+.46f,.571f,l,.018f,.028f,.064f,.005f);
                // Fixed hinge cheeks flank the moving barrel. Link latch bases to the catches.
                foreach(int j in Sides)
                {
                    V pivot=IceStation.Hinge+Z*(l-z+j*.069f);
                    Pipe(Steel,pivot-.022f*Z,pivot+.022f*Z,.024f,14);
                    Pipe(Alloy,pivot-.025f*Z,pivot+.025f*Z,.011f,8);
                    Bevel(Steel,pivot.X-.009f,.688f,pivot.Z,.029f,.091f,.041f,.006f);
                    Pipe(Plate,P(x+.43f,.66f,l+j*.033f),P(x+.439f,.704f,l+j*.033f),.006f,8);
                    Bevel(rib,x+.383f,.314f,z+s*(.225f+j*.045f),.038f,.294f,.042f,.016f);
                }
            }
            V drain=P(x+.365f,.167f,z-.385f);
            Pipe(Rubber,drain,drain+X*.031f,.048f,16);
            Pipe(White,drain+.031f*X,drain+.055f*X,.034f,10);
            Pipe(Blue,drain+.055f*X,drain+.061f*X,.026f,10);
            Box(White,x+.43f,.167f,z-.385f,.012f,.01f,.044f);
            Bevel(Blue,x+.397f,.325f,z,.035f,.127f,.314f,.011f);
            InkFace(Blue,P(x+.4145f,.325f,z),Z*.146f,Y*.0525f,8,438,180,64);

            // Keep the centre clear above the ice bed for the removable tray.
            var rng=new System.Random(487);
            float R()=>(float)rng.NextDouble();
            Ring("A7CBD0",.519f,.336f,.05f);
            Ring(liner,.545f,.337f,.05f);
            Cap("B9D7DF");
            // Moulded runners carry the tray. Low crushed ice beneath, larger wet
            // fragments in the two end wells. Every fragment roots in the bed.
            foreach(int s in Sides)
                Bevel(liner,x+.209f*s,IceStation.Seat-.021f,z,.031f,.042f,.668f,.005f);
            for(int i=0;i<388;i++)
            {
                bool well=i>=202;
                float u=.573f*(R()-.5f),v=well ? (i%2==0 ? 1:-1)*(.416f+.074f*R()):.66f*(R()-.5f);
                float a=R()*PI, r=.017f+.019f*R();
                V across=P(Cos(a),0,Sin(a)),along=V.Cross(across,Y);
                float height=well ? .025f+.067f*R():.012f+.021f*R();
                V c=P(x+u,.541f+height*.5f,z+v);
                Beam(i%5==0 ? White:i%2==0 ? "A7CBD0":"B9D7DF",c,
                    r*across+.004f*Y,(height*.5f+.002f)*Y-.004f*across,along*.021f);
            }

            Start("Ice lid",IceStation.Hinge);
            Ring(liner,.703f,.338f,.045f);
            Ring(liner,.704f,.348f,.046f);
            Ring(Rubber,.708f,.355f,.052f);
            Ring(Rubber,.708f,.396f,.066f);
            Ring(Rubber,.719f,.406f,.066f);
            Ring(White,.728f,.424f,.077f);
            Ring(rib,.735f,.424f,.077f);
            Ring(Blue,.741f,.424f,.077f);
            Ring(White,.755f,.42f,.077f);
            Ring(White,.787f,.42f,.077f);
            Ring(White,.806f,.408f,.071f);
            Ring(White,.81f,.393f,.069f);
            Ring(White,.81f,.348f,.059f);
            Ring(liner,.801f,.338f,.052f);
            Cap(liner);
            // Recessed nonslip panel, corner bumpers and a central moulded ID.
            for(int i=-4;i<=4;i++)
                if(Abs(i)>1) Bevel(White,x-.046f,.806f,z+i*.106f,.496f,.018f,.056f,.008f);
            Bevel(Blue,x-.04f,.806f,z,.277f,.012f,.166f,.005f);
            InkFace(Blue,P(x-.04f,.812f,z),Z*.078f,-X*.1335f,204,358,92,144);
            foreach(int s in Sides)
            {
                V pin=IceStation.Hinge+s*.379f*Z;
                Pipe(Alloy,pin-.045f*Z,pin+.045f*Z,.025f,14);
                Bevel(Plate,pin.X+.009f,.765f,pin.Z,.048f,.062f,.086f,.009f);
                foreach(int end in Sides)
                {
                    Bevel(rib,x+end*.329f,.805f,z+s*.521f,.119f,.026f,.115f,.009f);
                    Pipe(Light,P(x+end*.33f,.818f,z+s*.52f),P(x+end*.33f,.821f,z+s*.52f),.012f,8);
                }
                Bevel(Alloy,x+.423f,.752f,z+s*.379f,.022f,.056f,.09f,.007f);
                Bevel(Dark,x+.436f,.722f,z+s*.379f,.014f,.036f,.067f,.004f);
                Pipe(Steel,P(x+.32f,.8f,z+s*.131f),P(x+.32f,.855f,z+s*.131f),.017f);
            }
            Pipe(Alloy,P(x+.32f,.855f,z-.146f),P(x+.32f,.855f,z+.146f),.016f);
            Pipe(Rubber,P(x+.32f,.855f,z-.103f),P(x+.32f,.855f,z+.103f),.021f,14);
        }
    }
}
