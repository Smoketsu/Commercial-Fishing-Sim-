using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        // No colliders or grab prompts. The mug and the flask are groups of their own, because LooseProps lets them slide and
        // fall in a storm. All other pieces are secured to the boat.
        void PersonalEffects()
        {
            Start("Bridge keepsakes");
            ChartBoard();
            Coffee();
            Start("Deck stowage");
            Kit();
            Lines();
        }

        // Rectangle in top-left pixel coordinates on Marks.png, inset for mip filtering.
        // A cylindrical label can use several consecutive strips of the same rectangle.
        void Print(V p,V right,V up,float x,float y,float w,float h)
        {
            Rect(Finishes.Print,p,right,up,V.Cross(up,right));
            UV bl=new UV(x/1024,1-(y+h)/1024),tr=new UV((x+w)/1024,1-y/1024);
            UV tl=new UV(bl.X,tr.Y),br=new UV(tr.X,bl.Y);
            current.PrintUV.AddRange(new[]{bl,tl,tr,bl,tr,br});
        }

        void ChartBoard()
        {
            // Inclined ledge, braced against the base of the port windscreen.
            V up=V.Normalize(Y+.38f*Z),front=V.Cross(up,X),p=P(-.864f,1.229f,4.146f);
            Beam("845432",p,.329f*X,.18f*up,.012f*front);
            Beam(Dark,p+.012f*front,.316f*X,.167f*up,.003f*front);
            foreach(int s in Sides)
            {
                V foot=p+s*.258f*X;
                Pipe(Steel,foot+.103f*up,foot+P(0,-.168f,.108f),.012f);
            }
            V note=p+.145f*X+.016f*front;
            Print(note,.127f*X,.151f*up,6,6,500,592);
            Beam(Plate,note+.151f*up+.005f*front,.048f*X,.015f*up,.004f*front);
            Pipe(Alloy,note+.161f*up-.048f*X+.009f*front,note+.161f*up+.048f*X+.009f*front,.006f);
            V card=p-.153f*X+.016f*front+.011f*up;
            Print(card,.107f*(X-.071f*up),.126f*(up+.071f*X),518,6,500,592);
            foreach(int s in Sides)
            {
                V pin=card+s*.083f*X+.115f*up;
                Pipe(Red,pin,pin+front*.007f,.009f,12);
            }
            // A dented vacuum flask in its own socket.
            V f=P(-1.18f,1.06f,3.774f);
            void Band(string metal,float a,float b,float r,float end=-1)
                =>Pipe(metal,f+a*Y,f+b*Y,r,32,end);
            Band(Dark,0,.042f,.069f);
            Start("Vacuum flask",f+.042f*Y);
            Band("386458",.042f,.272f,.058f);
            Band("386458",.272f,.294f,.058f,.043f);
            Band(Alloy,.294f,.31f,.044f);
            Band(Steel,.31f,.372f,.053f,.049f);
            Band(Alloy,.372f,.376f,.049f,.046f);
            foreach(float y in new[]{.067f,.222f})
            {
                Band(Steel,y,y+.021f,.06f);
                Pipe(Dark,f+P(.054f,y+.01f,0),f+P(.091f,y+.01f,0),.011f);
            }
            Pipe(Dark,f+P(.091f,.071f,0),f+P(.091f,.238f,0),.014f);
        }

        void Coffee()
        {
            current=Parts["Bridge keepsakes"]; // The mug's pad and ring stay on the console.
            V basePoint=P(-.562f,1.07f,3.567f);
            Pipe(Rubber,basePoint,basePoint+.012f*Y,.07f,32);
            V cup=basePoint+.012f*Y;
            foreach(int s in Sides)
                Pipe(Steel,cup+s*.06f*X,cup+s*.06f*X+.021f*Y,.005f);
            Hoop(Alloy,cup+.021f*Y,X,Z,.06f,.004f);
            Start("Coffee",cup); // Hidden once the mug has fallen over.
            Pipe("391F13",cup+.094f*Y,cup+.095f*Y,.051f,40);
            Start("Coffee mug",cup);
            Pipe(White,cup,cup+.094f*Y,.05f,40,.053f);
            // Thin open lip above the coffee, with a rolled enamel edge.
            V Rim(int k)=>P(Sin(k*PI/20),0,-Cos(k*PI/20));
            for(int k=0;k<40;k++)
            {
                V a=Rim(k),b=Rim(k+1);
                foreach(int s in Sides)
                {
                    float r=.052f+s*.001f;
                    V l=cup+.094f*Y+r*a,t=cup+.094f*Y+r*b;
                    Panel(White,s*(a+b),l,t,t+.018f*Y,l+.018f*Y);
                }
            }
            Hoop(Blue,cup+.112f*Y,X,Z,.052f,.003f,40);
            V Handle(int i)=>cup+P(-.048f-.035f*Sin(i*PI/12),.061f+.031f*Cos(i*PI/12),0);
            for(int i=0;i<12;i++) Pipe(White,Handle(i),Handle(i+1),.006f,8);
            for(int i=0;i<12;i++)
            {
                V a=Rim(i-5),b=Rim(i-4);
                Print(cup+.061f*Y+.02655f*(a+b),.02655f*(b-a),.0315f*Y,
                    518+500f*i/12,610,500f/12,408);
            }
        }

        void Kit()
        {
            // Wall cabinet with a chipped lid, piano hinges and over-centre catches.
            const float x=-1.034f;
            Bevel(Dark,x,.424f,.751f,.638f,.513f,.184f,.023f);
            Bevel(Red,x,.424f,.658f,.614f,.489f,.049f,.019f);
            Bevel(Stripe,x,.424f,.63f,.571f,.447f,.015f,.006f);
            foreach(int side in Sides)
            {
                float h=x+side*.206f;
                Pipe(Alloy,P(h-.051f,.193f,.633f),P(h+.051f,.193f,.633f),.013f);
                Bevel(Steel,h,.633f,.629f,.064f,.095f,.031f,.009f);
                Box(Alloy,h,.642f,.61f,.05f,.043f,.009f);
                Pipe(Dark,P(h,.611f,.614f),P(h,.611f,.607f),.01f,6);
                for(int i=0;i<14;i++)
                {
                    float t=Sin(i*47+side*7);
                    V chip=P(x+.278f*side-.007f*t,.241f+i*.029f,.6219f);
                    Rect(i%3==0 ? Steel : Alloy,chip,X*(.001f+.002f*Abs(t)),Y*(.004f+.012f*Abs(t))+.002f*X,-Z);
                }
            }
            Print(P(x,.490f,.621f),.149f*X,.066f*Y,6,807,500,211);
            Print(P(x+.012f,.330f,.621f),.158f*(X+.061f*Y),.058f*(Y-.061f*X),6,610,500,185);
            // Gloves hung by their cuffs, out of the way of the grab rail.
            Box(Steel,x,.997f,.816f,.641f,.046f,.048f);
            foreach(int side in Sides)
            {
                V peg=P(x-.053f+side*.105f,1.002f,.701f);
                Start(side<0 ? "Outer cuff peg":"Inner cuff peg",peg);
                Pipe(Alloy,peg+.124f*Z,peg,.013f);
                Pipe(Alloy,peg,peg+.037f*Y,.012f);
                Pipe(Steel,peg+.11f*Z,peg+.138f*Z,.022f,8);
                Start(side<0 ? "Port glove":"Starboard glove",peg);
                V down=V.Normalize(-Y+side*.14f*X),across=V.Normalize(X+side*.14f*Y);
                V cuff=peg+.041f*Z+.006f*Y;
                // Oval cross sections narrow at the wrist, then open out to a flat palm.
                V Point(float t,float w,float d,int k)=>cuff+t*down+
                    across*(w*Cos(k*PI/6))+Z*(d*Sin(k*PI/6));
                void Section(string paint,float t,float w,float d,float end,float w2,float d2)
                {
                    for(int k=0;k<12;k++)
                    {
                        V a=Point(t,w,d,k),b=Point(t,w,d,k+1);
                        Panel(paint,a+b-2*(cuff+t*down),a,b,Point(end,w2,d2,k+1),Point(end,w2,d2,k));
                    }
                }
                Section(Dark,0,.07f,.036f,.014f,.07f,.036f);
                Section(Rubber,.003f,.063f,.031f,.051f,.05f,.023f);
                Section(Light,.014f,.071f,.037f,.023f,.069f,.036f);
                Section(Gold,.014f,.07f,.036f,.075f,.048f,.028f);
                Section(Gold,.075f,.048f,.028f,.083f,.054f,.032f);
                Section(Gold,.083f,.054f,.032f,.099f,.044f,.026f);
                Section(Gold,.099f,.044f,.026f,.132f,.055f,.03f);
                Section(Stripe,.132f,.055f,.03f,.176f,.055f,.023f);
                for(int k=0;k<12;k++)
                    Tri(Stripe,down,cuff+.176f*down,Point(.176f,.055f,.023f,k),Point(.176f,.055f,.023f,k+1));
                V palm=cuff+.106f*down;
                V knuckle=palm+side*.068f*across+.043f*down-.016f*Z;
                Pipe(Gold,palm+side*.032f*across,knuckle,.021f,10,.017f);
                Pipe(Stripe,knuckle,knuckle+side*.009f*across+.035f*down-.019f*Z,.017f,10,.012f);
                for(int i=0;i<4;i++)
                {
                    V root=palm+down*.062f+side*(1.5f-i)*.025f*across;
                    V tip=root+down*(.069f-.011f*Abs(1-i))-.007f*Z;
                    Pipe(Stripe,root,tip,.015f,8,.012f);
                    Pipe(Rubber,tip,tip+.022f*down-.014f*Z,.012f,8,.009f);
                }
            }
            // Shackles beside the gloves.
            V pin=P(-.808f,1,.729f);
            Start("Spare shackles",pin);
            Pipe(Alloy,pin,pin+.091f*Z,.012f);
            Pipe(Steel,pin,pin+.025f*Y,.01f);
            for(int i=0;i<2;i++)
            {
                V link=pin+Z*(.018f+.032f*i)-.048f*Y;
                Pipe(Gold,link-.069f*X-.04f*Y,link-.056f*X-.04f*Y,.016f,6);
                Hoop(Alloy,link,X,1.45f*Y,.043f,.009f,16);
                Pipe(Dark,link-.062f*X-.04f*Y,link+.062f*X-.04f*Y,.011f,8);
            }
        }

        void Lines()
        {
            // Spare hawser with a whipping at the crown and two sealed ends.
            V hook=P(1.023f,1.014f,.671f);
            Start("Whipped spare line",hook);
            Bevel(Plate,hook.X,.997f,.827f,.181f,.101f,.038f,.01f);
            Pipe(Steel,hook+.179f*Z,hook,.022f);
            Pipe(Alloy,hook,hook+.069f*Y,.019f);
            for(int i=0;i<5;i++)
            {
                float r=.22f+.005f*Sin(i*2.1f);
                V c=hook+P(.007f*Sin(i*3.7f),-.329f,.134f-i*.027f);
                Hoop(i%2==0 ? "BE883B" : "DCAD5A",c,X,(1.57f+.04f*Cos(i))*Y,r,.016f,26);
            }
            for(int i=-3;i<=3;i++)
                Hoop(Dark,hook+P(.012f*i,.019f,.078f),Z,.66f*Y,.081f,.007f,14);
            foreach(int side in Sides)
            {
                V a=hook+P(.022f*side,.034f,.001f);
                for(int i=1;i<=9;i++)
                {
                    float t=i*.111f;
                    V b=hook+P(side*(.022f+.072f*t+.037f*Sin(6*t)),.034f-(.48f+.09f*side)*t,.01f-.025f*Sin(PI*t));
                    if(i==9) b=hook+P(.18f*side,-.509f,.035f);
                    Pipe(i==9 ? Teal : "BE883B",a,b,.014f,8);
                    a=b;
                }
            }
        }
    }
}
