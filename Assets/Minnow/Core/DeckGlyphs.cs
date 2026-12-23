using System;

namespace Minnow
{
    public enum DeckIcon { None,Time,Alert,Speaker,Radio,Check,Box,Net,Home,Fish,Ice,Rock,Paper,Scissors,Hook,Boat,Sun,Wind,Arrow }

    // Panel coordinates use positive Y down. Texture rows start at the bottom.
    public static class DeckGlyphs
    {
        public const int Size=32, Pixels=Size*3, Count=(int)DeckIcon.Arrow+8;
        public const int Centre=23, TextLeft=46;

        public static int Slot(DeckIcon icon,int bearing=0)=>
            (int)icon+(icon==DeckIcon.Arrow ? bearing&7 : 0);

        // Does label end in a clock such as 04:30? Only then can its figures be spaced evenly. Other words beside the clock icon print as usual.
        public static bool EndsInClock(string label)
        {
            int n=label.Length; // The clock is the last five characters.
            bool Figure(int i)=>label[i]>='0' && label[i]<='9';
            return n>=5 && label[n-3]==':' && Figure(n-5) && Figure(n-4) && Figure(n-2) && Figure(n-1);
        }

        // Draw into a white tintable mask once. Never rotate a scaled IMGUI matrix.
        public static byte[] Raster(int slot)
        {
            if(slot<=0 || slot>=Count)throw new ArgumentOutOfRangeException(nameof(slot));
            var mask=new byte[Pixels*Pixels];
            const int scale=Pixels/Size;
            const float stroke=1.9f; // Half the width of a line. Bold, because it is drawn small on a coloured disc.
            void Ink(int i,int j,float distance)
            {
                int at=(Pixels-1-j)*Pixels+i;
                byte coverage=(byte)(255*Math.Clamp(.5f+scale*(stroke-distance),0,1));
                if(coverage>mask[at])mask[at]=coverage;
            }
            void Line(float a,float b,float u,float v)
            {
                float dx=u-a,dy=v-b,len2=dx*dx+dy*dy;
                for(int j=0;j<Pixels;j++)
                {
                    float y=(j+.5f)/scale-Size/2-b;
                    if(y<MathF.Min(dy,0)-3 || y>MathF.Max(dy,0)+3)continue;
                    for(int i=0;i<Pixels;i++)
                    {
                        float x=(i+.5f)/scale-Size/2-a;
                        float t=Math.Clamp((x*dx+y*dy)/len2,0,1);
                        float px=x-t*dx,py=y-t*dy;
                        Ink(i,j,MathF.Sqrt(px*px+py*py));
                    }
                }
            }
            void Ring(float a,float b,float radius)
            {
                for(int j=0;j<Pixels;j++)
                for(int i=0;i<Pixels;i++)
                {
                    float x=(i+.5f)/scale-Size/2-a,y=(j+.5f)/scale-Size/2-b;
                    Ink(i,j,MathF.Abs(MathF.Sqrt(x*x+y*y)-radius));
                }
            }
            switch((DeckIcon)slot)
            {
                case DeckIcon.Time:
                    Ring(0,0,10);Line(0,-6,0,0);Line(0,0,4,3);break;
                case DeckIcon.Alert:
                    Line(-11,9,0,-11);Line(0,-11,11,9);Line(-11,9,11,9);
                    Line(0,-3,0,1);Line(0,5,0,5.4f);break;
                case DeckIcon.Speaker:
                    Line(-8,-3,-2,-8);Line(-2,-8,-2,8);Line(-2,8,-8,3);Line(-8,3,-8,-3);
                    Line(3,-4,5,0);Line(5,0,3,4);Line(7,-7,10,0);Line(10,0,7,7);break;
                case DeckIcon.Radio:
                    Line(-7,-6,-7,10);Line(6,-6,6,10);Line(-7,10,6,10);Line(-7,-6,6,-6);
                    Line(-5,-12,-5,-6);Line(-3,-1,2,-1);Line(-3,3,2,3);break;
                case DeckIcon.Check:
                    Line(-9,0,-3,6);Line(-3,6,9,-7);break;
                case DeckIcon.Box:
                    Line(-10,-7,10,-7);Line(-10,8,10,8);Line(-10,-7,-10,8);Line(10,-7,10,8);
                    Line(-9,-2,9,-2);Line(0,-6,0,6);break;
                case DeckIcon.Net:
                    Line(-11,-8,11,-8);Line(-11,-8,-6,5);Line(11,-8,6,5);Line(-6,5,0,10);Line(6,5,0,10);
                    Line(-4,-8,0,10);Line(4,-8,0,10);Line(-9,-1,9,-1);break;
                case DeckIcon.Home:
                    Line(-11,0,0,-10);Line(0,-10,11,0);Line(-7,0,-7,10);Line(7,0,7,10);Line(-7,10,7,10);break;
                case DeckIcon.Fish:
                    Line(-11,0,-5,-6);Line(-5,-6,2,-5);Line(2,-5,7,0);Line(7,0,2,5);Line(2,5,-5,6);Line(-5,6,-11,0);
                    Line(7,0,11,-6);Line(11,-6,11,6);Line(11,6,7,0);break;
                case DeckIcon.Ice:
                    Line(0,-11,0,11);Line(-9.5f,-5.5f,9.5f,5.5f);Line(-9.5f,5.5f,9.5f,-5.5f);break;
                case DeckIcon.Rock:
                    Line(-12,6,-8,-5);Line(-8,-5,1,-9);Line(1,-9,10,-4);Line(10,-4,12,6);Line(12,6,7,9);
                    Line(7,9,-8,9);Line(-8,9,-12,6);Line(1,-9,-1,-2);Line(-1,-2,4,2);break;
                case DeckIcon.Paper:
                    Line(-8,-11,8,-11);Line(8,-11,8,11);Line(8,11,-8,11);Line(-8,11,-8,-11);
                    Line(-4,-5,4,-5);Line(-4,0,4,0);Line(-4,5,2,5);break;
                case DeckIcon.Scissors:
                    Line(-6,-11,4,5);Line(6,-11,-4,5);Ring(-6,8,3.2f);Ring(6,8,3.2f);break;
                case DeckIcon.Hook:
                    Ring(4,-10,1.4f);Line(4,-8,4,5);Line(4,5,1,9);Line(1,9,-4,9);Line(-4,9,-7,5);Line(-7,5,-7,1);Line(-7,1,-3,4);break;
                case DeckIcon.Boat:
                    Line(-11,3,11,3);Line(-11,3,-8,10);Line(-8,10,8,10);Line(8,10,11,3);
                    Line(-5,3,-5,-5);Line(-5,-5,3,-5);Line(3,-5,5,3);Line(-1,-5,-1,-11);break;
                case DeckIcon.Sun:
                    Ring(0,0,4.5f);
                    for(int ray=0;ray<8;ray++)
                    {
                        float x=MathF.Sin(ray*MathF.PI/4),y=MathF.Cos(ray*MathF.PI/4); // Direction of this ray.
                        Line(8.5f*x,8.5f*y,11*x,11*y);
                    }
                    break;
                case DeckIcon.Wind:
                    Line(-11,-3,4,-3);Line(4,-3,8,-5);Line(8,-5,7,-9);Line(7,-9,3,-9);
                    Line(-11,3,7,3);Line(7,3,10,6);Line(10,6,8,10);Line(8,10,4,9);break;
                default:
                    float angle=(slot-(int)DeckIcon.Arrow)*MathF.PI/4;
                    float xTip=MathF.Sin(angle),yTip=-MathF.Cos(angle);
                    Line(-10*xTip,-10*yTip,10*xTip,10*yTip);
                    for(int side=-1;side<=1;side+=2)
                        Line(2*xTip-8*side*yTip,2*yTip+8*side*xTip,10*xTip,10*yTip);
                    break;
            }
            return mask;
        }
    }
}
