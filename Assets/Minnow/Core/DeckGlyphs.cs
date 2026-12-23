using System;

namespace Minnow
{
    public enum DeckIcon { None,Time,Alert,Speaker,Radio,Check,Box,Arrow }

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
            const float stroke=1.2f;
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
                    if(y<MathF.Min(dy,0)-2 || y>MathF.Max(dy,0)+2)continue;
                    for(int i=0;i<Pixels;i++)
                    {
                        float x=(i+.5f)/scale-Size/2-a;
                        float t=Math.Clamp((x*dx+y*dy)/len2,0,1);
                        float px=x-t*dx,py=y-t*dy;
                        Ink(i,j,MathF.Sqrt(px*px+py*py));
                    }
                }
            }
            switch((DeckIcon)slot)
            {
                case DeckIcon.Time:
                    for(int j=0;j<Pixels;j++)
                    for(int i=0;i<Pixels;i++)
                    {
                        float x=(i+.5f)/scale-Size/2,y=(j+.5f)/scale-Size/2;
                        Ink(i,j,MathF.Abs(MathF.Sqrt(x*x+y*y)-10));
                    }
                    Line(0,-6,0,0);Line(0,0,4,3);break;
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
