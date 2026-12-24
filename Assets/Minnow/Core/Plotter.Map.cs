using System;
using System.Threading.Tasks;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The sea floor under the chart. Kept between frames, so dragging the chart only draws the strip that comes into view.
    public sealed partial class Plotter
    {
        const int Wide=R-X,High=B-Y; // Size of the chart, pixels.
        const int Cell=4;            // Depth is worked out every Cell pixels and blended between, except along a shore.
        V root;                      // World point of sea floor pixel 0,0. Set when the whole floor is drawn.
        int ox,oy;                   // Sea floor pixel at the chart's top left corner.
        float scale;                 // Zoom the floor was drawn for, pixels a metre.
        Region drawn;                // Region the floor was drawn for.
        int[] floor=new int[Wide*High],spare=new int[Wide*High]; // Colours, row by row from the top. spare: for moving them.
        readonly float[] deep=new float[(Wide+1)*(High+1)];      // Depths being drawn, with one extra row and column.
        readonly float[] corner=new float[(Wide/Cell+4)*(High/Cell+4)]; // Depths at the corners of the cells, row by row from the top.
        static readonly float[] angles=Angles(); // Degrees off the bow for each sonar pixel, by row ahead then column out.
        static float[] Angles()
        {
            var a=new float[215*215];
            for(int j=1;j<215;j++)for(int i=0;i<215;i++)a[j*215+i]=Atan2(i,j)*180/PI;
            return a;
        }
        // Remainder that is never negative. a: any number. n: above zero.
        static int Wrap(int a,int n)=>((a%n)+n)%n;
        float Sound(int u,int v) // Depth at a sea floor pixel, metres. 0 on land.
        {
            var p=root+new V(u/scale,0,-v/scale);
            return bankMap?BellWater.Map.Depth(p):Soundings.Depth(p);
        }
        // Puts the chart, without anything that moves, into Pixels.
        void Chart()
        {
            bool all=scale!=Zoom || drawn!=Region.Now; // The whole floor has to be drawn again.
            int x=(int)Round((Center.X-root.X)*Zoom)-(CX-X),y=(int)Round((root.Z-Center.Z)*Zoom)-(CY-Y); // Corner wanted now.
            all|=Math.Abs((long)x-ox)>=Wide || Math.Abs((long)y-oy)>=High;
            if(!all && x==ox && y==oy){Buffer.BlockCopy(baseMap,0,Pixels,0,Pixels.Length);return;}
            if(drawn!=Region.Now)Casing();
            else Buffer.BlockCopy(baseMap,0,Pixels,0,Pixels.Length);
            drawn=Region.Now;
            if(all)
            {
                scale=Zoom;ox=oy=0;root=new V(Center.X-(CX-X)/Zoom,0,Center.Z+(CY-Y)/Zoom);
                Floor(0,0,Wide,High);
            }
            else
            {
                int dx=x-ox,dy=y-oy;ox=x;oy=y;
                int w=Wide-Math.Abs(dx),h=High-Math.Abs(dy); // Part that stays in view.
                for(int j=0;j<h;j++)
                    Array.Copy(floor,(j+Math.Max(dy,0))*Wide+Math.Max(dx,0),spare,(j+Math.Max(-dy,0))*Wide+Math.Max(-dx,0),w);
                (floor,spare)=(spare,floor);
                if(dx!=0)Floor(dx>0?w:0,0,Wide-w,High);
                if(dy!=0)Floor(0,dy>0?h:0,Wide,High-h);
            }
            for(int j=0;j<High;j++)
            {
                int to=4*((H-1-Y-j)*W+X);
                for(int i=j*Wide;i<(j+1)*Wide;i++,to+=4)
                {
                    int c=floor[i];
                    unchecked{Pixels[to]=(byte)(c>>16);Pixels[to+1]=(byte)(c>>8);Pixels[to+2]=(byte)c;}
                }
            }
            Marks();
            Buffer.BlockCopy(Pixels,0,baseMap,0,Pixels.Length);
        }
        // Draws part of the sea floor. left, top: chart pixels from its corner. w, h: size in pixels.
        void Floor(int left,int top,int w,int h)
        {
            int u=left+ox-1,v=top+oy-1; // One pixel more to the left and above, to see where the depth steps.
            int wide=w+1,high=h+1;
            int c0=(u-Wrap(u,Cell))/Cell,r0=(v-Wrap(v,Cell))/Cell;
            int cells=(u+wide-1-Wrap(u+wide-1,Cell))/Cell-c0+1,rows=(v+high-1-Wrap(v+high-1,Cell))/Cell-r0+1;
            int across=cells+1; // Corners in a row.
            // Every core takes rows. A whole new chart of a harbor full of docks held the game up for over a second otherwise.
            Parallel.For(0,rows+1,r=>
            {
                for(int i=0;i<across;i++)corner[r*across+i]=Sound((c0+i)*Cell,(r0+r)*Cell);
            });
            Parallel.For(0,rows,r=>
            {
                int y0=(r0+r)*Cell;
                for(int c=0;c<cells;c++)
                {
                    int n=r*across+c; // The cell's first corner.
                    float a=corner[n],b=corner[n+1],d=corner[n+across],e=corner[n+across+1]; // All four.
                    int x0=(c0+c)*Cell;
                    bool wet=a>0 || b>0 || d>0 || e>0,shore=wet && !(a>0 && b>0 && d>0 && e>0);
                    for(int y=Math.Max(y0,v);y<Math.Min(y0+Cell,v+high);y++)for(int x=Math.Max(x0,u);x<Math.Min(x0+Cell,u+wide);x++)
                    {
                        float s=(x-x0)/(float)Cell,t=(y-y0)/(float)Cell;
                        deep[(y-v)*wide+x-u]=!wet?0:shore?Sound(x,y):(a+(b-a)*s)*(1-t)+(d+(e-d)*s)*t;
                    }
                }
            });
            for(int j=1;j<high;j++)for(int i=1;i<wide;i++)
            {
                float z=deep[j*wide+i],west=deep[j*wide+i-1],north=deep[(j-1)*wide+i];
                int level=z==0?-1:(int)(z/5),before=west==0?-1:(int)(west/5),last=north==0?-1:(int)(north/5);
                int x=u+i,y=v+j;
                int color=z==0?Land:Mix(0x347987,0x092036,(int)Min(255,z*7));
                if(z<=0 && Wrap(x+y,10)==0)color=0xA79F81;
                if(z>0 && (level!=before || level!=last))color=before==-1||last==-1?0xC7DFCC:0x57919A;
                if(z==0 && (before>=0 || last>=0))color=0xE6DBAE;
                int grain=unchecked((x*73856093)^(y*19349663));
                floor[(top+j-1)*Wide+left+i-1]=Mix(color,Ink,((grain>>8)&255)*12/256);
            }
        }
    }
}
