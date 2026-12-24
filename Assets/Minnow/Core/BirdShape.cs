using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A simple bird in the right size, outline and colors: a body, and one wing that is mirrored for the other side.
    // Three points for each triangle. The bill points along +Z, up is +Y, and the origin is the middle of the body.
    public sealed class BirdShape
    {
        // Column of the color picture. The order of BirdType.Colors.
        public enum Paint { Back, Belly, Head, Face, Wing, Tip, Under, Bill }
        public const int Paints=8;
        public readonly List<V> Body=new List<V>(),Wing=new List<V>();                 // Corners, metres. Wing is the right one, from the shoulder outward.
        public readonly List<Paint> BodyPaint=new List<Paint>(),WingPaint=new List<Paint>(); // Color of each corner.
        public readonly V Shoulder;                                                     // Where the right wing joins. Mirror X for the left.

        // sitting: on the water, with the neck and head held up. Its wings are folded into the body, so only Body is of use.
        public BirdShape(BirdType type,bool sitting=false)
        {
            float l=type.Length,fat=l*.135f;                                            // Bill to tail in flight, and half the body's width. Metres.
            float tail=-.5f*l,neck=.5f*l-type.Bill*l-type.Neck*l-.13f*l;                // Tail end, and where the neck begins.
            float head=.5f*l-type.Bill*l-.065f*l,level=fat*.42f;                        // Middle of the head: along Z, and its height.
            float thin=type.Neck>.15f?.36f:.62f;                                        // Neck's width as a part of the body's. Less where it is long.
            if(sitting){head=neck+.1f*l;level=fat*1.35f+type.Neck*l*.9f;}
            // Rings from tail to head: place along Z, half width, half height, height of the middle, and how far the ring leans back, radians.
            var rings=new[]{
                (tail,fat*.55f,fat*.07f,fat*.1f,0f),(tail+.17f*l,fat*.5f,fat*.35f,0f,0f),(tail+.36f*l,fat*.95f,fat*.9f,-fat*.05f,0f),
                (Lerp(tail+.36f*l,neck,.6f),fat,fat,0f,0f),(neck,fat*.72f,fat*.72f,fat*.15f,sitting?.5f:0),
                sitting?(neck+.055f*l,fat*thin,fat*thin,Lerp(fat*.6f,level,.55f),1.1f):(head-.055f*l,fat*thin,fat*thin,fat*.35f,0f),
                (head,fat*.58f,fat*.6f,level,sitting?.35f:0),(head+.05f*l,fat*.44f,fat*.46f,level-fat*.04f,0f),(head+.068f*l,fat*.1f,fat*.1f,level-fat*.09f,0f)};
            const int sides=8;                                                          // Corners of each ring.
            V Ring(int i,int k)
            {
                var (z,w,h,y,lean)=rings[i];float a=2*PI*(k+.5f)/sides;
                return new V(w*Sin(a),y+h*Cos(a)*Cos(lean),z-h*Cos(a)*Sin(lean));
            }
            for(int i=0;i+1<rings.Length;i++)for(int k=0;k<sides;k++)
            {
                bool top=k<2 || k>4;                                                    // Side k faces 45*(k+1) degrees from straight up. These five are the back.
                bool crown=k==0 || k>5;                                                 // The three on top of the head.
                var paint=i>=5?(crown?Paint.Head:Paint.Face):i==4?(top?Paint.Head:Paint.Belly):top?Paint.Back:Paint.Belly;
                Quad(Body,BodyPaint,paint,Ring(i,k),Ring(i+1,k),Ring(i+1,k+1),Ring(i,k+1));
            }
            // The bill: four sides to a point that hangs a little.
            float b=head+.045f*l,d=type.Depth*l*.5f,m=level-fat*.08f;
            V tip=new V(0,m-d*.4f,head+.065f*l+type.Bill*l),up=new V(0,m+d,b),low=new V(0,m-d,b),right=new V(d*.5f+.002f,m,b),left=new V(-d*.5f-.002f,m,b);
            foreach(var (p,q) in new[]{(up,right),(right,low),(low,left),(left,up)})Tri(Body,BodyPaint,Paint.Bill,q,p,tip);

            Shoulder=new V(fat*.7f,fat*.45f,.08f*l);
            float half=type.Span/2-Shoulder.X;                                          // One wing's length.
            float root=Min(.3f*l,half*.5f),mid=root*.8f;                                // Its width at the body, and at the wrist.
            V a0=new V(0,0,root*.5f),a1=new V(0,0,-root*.5f),b0=new V(half*.45f,half*.05f,root*.5f+half*.08f),b1=new V(half*.45f,half*.05f,b0.Z-mid);
            V c0=new V(half*.78f,half*.03f,b0.Z-half*.1f),c1=new V(half*.74f,half*.03f,b1.Z-half*.02f),end=new V(half,0,b1.Z-half*.08f);
            Sheet(Paint.Wing,a0,b0,b1,a1);Sheet(Paint.Wing,b0,c0,c1,b1);
            Tri(Wing,WingPaint,Paint.Tip,c0,end,c1);Tri(Wing,WingPaint,Paint.Tip,c1,end,c0);
        }
        static float Lerp(float a,float b,float t)=>a+(b-a)*t;
        // Both faces of a flat part of the wing: its own color above, the lighter one below.
        void Sheet(Paint top,V a,V b,V c,V d){Quad(Wing,WingPaint,top,a,b,c,d);Quad(Wing,WingPaint,Paint.Under,d,c,b,a);}
        static void Quad(List<V> to,List<Paint> paints,Paint paint,V a,V b,V c,V d){Tri(to,paints,paint,a,b,c);Tri(to,paints,paint,a,c,d);}
        static void Tri(List<V> to,List<Paint> paints,Paint paint,V a,V b,V c)
        {
            to.Add(a);to.Add(b);to.Add(c);
            for(int i=0;i<3;i++)paints.Add(paint);
        }
    }
}
