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
            float skull=Min(.58f,Max(.42f,.58f-(type.Neck-.1f)*2.2f));                  // The same for the head: long-necked birds have small ones.
            if(sitting){head=neck+.1f*l;level=fat*1.35f+type.Neck*l*.9f;}
            // Rings from tail to head: place along Z, half width, half height, height of the middle, and how far the ring leans back, radians.
            var rings=new[]{
                (tail,fat*.55f,fat*.07f,fat*.1f,0f),(tail+.17f*l,fat*.5f,fat*.35f,0f,0f),(tail+.36f*l,fat*.95f,fat*.9f,-fat*.05f,0f),
                (Lerp(tail+.36f*l,neck,.6f),fat,fat,0f,0f),(neck,fat*.72f,fat*.72f,fat*.15f,sitting?.5f:0),
                sitting?(neck+.055f*l,fat*thin,fat*thin,Lerp(fat*.6f,level,.55f),1.1f):(head-.055f*l,fat*thin,fat*thin,fat*.35f,0f),
                (head,fat*skull,fat*skull*1.04f,level,sitting?.35f:0),(head+.035f*l,fat*skull*.86f,fat*skull*.88f,level-fat*.02f,0f),
                (head+.055f*l,fat*skull*.55f,fat*skull*.55f,level-fat*.06f,0f),(head+.068f*l,fat*skull*.12f,fat*skull*.12f,level-fat*.09f,0f)};
            const int sides=12;                                                         // Corners of each ring.
            V Ring(int i,int k)
            {
                var (z,w,h,y,lean)=rings[i];float a=2*PI*(k%sides+.5f)/sides;
                return new V(w*Sin(a),y+h*Cos(a)*Cos(lean),z-h*Cos(a)*Sin(lean));
            }
            for(int i=0;i+1<rings.Length;i++)for(int k=0;k<sides;k++)
            {
                float side=Abs(((k+1)*360f/sides+180)%360-180);                          // Where this side faces, degrees from straight up.
                bool top=side<=91,crown=side<=61;                                       // The back, and the cap of the head. The face is below the cap.
                var paint=i>=5?(crown?Paint.Head:Paint.Face):i==4?(top?Paint.Head:Paint.Belly):top?Paint.Back:Paint.Belly;
                Quad(Body,BodyPaint,paint,Ring(i,k),Ring(i+1,k),Ring(i+1,k+1),Ring(i,k+1));
            }
            // The bill: four sides to a point that hangs a little.
            float b=head+.045f*l,d=type.Depth*l*.5f,m=level-fat*.08f;
            V tip=new V(0,m-d*.4f,head+.065f*l+type.Bill*l),up=new V(0,m+d,b),low=new V(0,m-d,b),right=new V(d*.5f+.002f,m,b),left=new V(-d*.5f-.002f,m,b);
            if(type.Kind==BirdKind.BrownPelican)                                         // The pouch: skin that hangs under the bill from the throat to near the tip.
            {
                if(sitting)tip+=new V(0,-.16f*l,-.05f*l);                                // It rests its long bill on its neck.
                V Along(float t,float drop)=>V.Lerp(low,tip,t)-drop*l*V.UnitY;            // A place t of the way along the bill's lower edge, and drop of its length below that.
                V sag=Along(.4f,.085f),front=Along(.9f,0);                                // Its lowest point, and where it meets the bill again.
                foreach(var edge in new[]{right,left})                                   // edge: the side of the bill it hangs from.
                    foreach(var (p,q) in new[]{(low,edge),(edge,front),(front,sag),(sag,low)}) // One closed side, as a fan round a point that bulges out.
                    {
                        float x=Sign(edge.X);V bulge=Along(.35f,.04f)+x*(d*.5f+.02f)*V.UnitX;
                        if(x>0)Tri(Body,BodyPaint,Paint.Bill,q,bulge,p);else Tri(Body,BodyPaint,Paint.Bill,p,bulge,q);
                    }
            }
            foreach(var (p,q) in new[]{(up,right),(right,low),(low,left),(left,up)})Tri(Body,BodyPaint,Paint.Bill,q,p,tip);

            Shoulder=new V(fat*.7f,fat*.45f,.08f*l);
            float half=type.Span/2-Shoulder.X,root=Min(.34f*l,half*.55f);               // One wing's length, and its width at the body.
            // Cuts across the wing from shoulder to tip: place along X, front edge along Z, width, height, thickness.
            var cuts=new[]{(0f,root*.5f,root,0f,root*.17f),(half*.45f,root*.5f+half*.08f,root*.82f,half*.05f,root*.1f),
                (half*.76f,root*.5f-half*.02f,root*.56f,half*.03f,root*.05f),(half,-half*.02f-root*.3f,.002f,0f,0f)};
            V Edge(int i,int k)                                                         // k: 0 front, 1 highest line, 2 back, 3 lowest line.
            {
                var (x,z,wide,y,thick)=cuts[i];
                return new V(x,y+(k==1?thick*.65f:k==3?-thick*.35f:0),k==0?z:k==2?z-wide:z-wide*.35f);
            }
            for(int i=0;i+1<cuts.Length;i++)for(int k=0;k<4;k++)
                Quad(Wing,WingPaint,i==2?Paint.Tip:k<2?Paint.Wing:Paint.Under,Edge(i,k),Edge(i+1,k),Edge(i+1,(k+1)%4),Edge(i,(k+1)%4));
        }
        // Shading directions, one for each corner, that round off everything but sharp edges.
        public static V[] Soft(List<V> points)
        {
            var faces=new Dictionary<V,List<V>>();                                      // Sides that meet in each place, as their directions times their areas.
            V Side(int i){i-=i%3;return V.Cross(points[i+1]-points[i],points[i+2]-points[i]);}
            for(int i=0;i<points.Count;i++)
            {
                if(!faces.TryGetValue(points[i],out var list))faces[points[i]]=list=new List<V>();
                list.Add(Side(i));
            }
            var soft=new V[points.Count];
            for(int i=0;i<soft.Length;i++)
            {
                V own=Side(i),sum=V.Zero;                                               // own is in the list too.
                foreach(var side in faces[points[i]])if(V.Dot(side,own)>.3f*side.Length()*own.Length())sum+=side;
                soft[i]=sum.LengthSquared()>0?V.Normalize(sum):V.UnitY;
            }
            return soft;
        }
        static float Lerp(float a,float b,float t)=>a+(b-a)*t;
        static void Quad(List<V> to,List<Paint> paints,Paint paint,V a,V b,V c,V d){Tri(to,paints,paint,a,b,c);Tri(to,paints,paint,a,c,d);}
        static void Tri(List<V> to,List<Paint> paints,Paint paint,V a,V b,V c)
        {
            to.Add(a);to.Add(b);to.Add(c);
            for(int i=0;i<3;i++)paints.Add(paint);
        }
    }
}
