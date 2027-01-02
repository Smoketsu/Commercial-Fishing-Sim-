using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>A place where the fish of a job really gather.</summary>
    public readonly struct JobSpot
    {
        public readonly string Name; // Shown on the chart.
        public readonly V Point;     // Middle of the ground, world metres.
        public readonly float Fish;  // Fish to expect within 60 m of the middle on a normal day.
        public JobSpot(string name,V point,float fish){Name=name;Point=point;Fish=fish;}
    }

    /// <summary>
    /// The sea chart of a job, behind the papers of the desk and on the stamp of its postcard. It draws the game's own coast and depths, and marks the grounds the schools are placed on.
    /// No Unity here, so it can be drawn on another thread and tested. SeaTrial.Jobs.cs shows it. Guide: Docs/Menus.md.
    /// </summary>
    public sealed class JobChart
    {
        const int Choices=3;      // A job names one of this many good grounds, so not every job goes to the same place.
        const float LineTrip=1600; // Metres from the dock beyond which no job names a cod or halibut ground. Sailing there and back leaves too little of the day for a longline.
        const float Good=.75f;    // A good ground has at least this share of the fish of the best one.

        /// <summary>Every ground for the fish of a job, nearest to the dock first.</summary>
        public static JobSpot[] Spots(Contract job)
        {
            var water=Region.WaterOf(job.Region); // Null in Gull Inlet.
            IEnumerable<JobSpot> found=job.Fish switch
            {
                MarketFish.Mackerel or MarketFish.Pollock=>(water?.Banks??Banks.Gull).Select((b,i)=>new JobSpot(b.Name,b.Point,RodFish(water,b,i)))
                    .Where((s,i)=>water!=null || Banks.PollockBank(i)==(job.Fish==MarketFish.Pollock)),
                MarketFish.Herring=>(water?.Herring??HerringGround.Gull).Select(g=>new JobSpot(g.Name,g.Point,g.Stock)),
                MarketFish.Salmon=>water is SoundingMap?SalmonRun.Spots:Array.Empty<JobSpot>(),
                MarketFish.Skipjack=>water is NoioBay?NoioFish.Sea:Array.Empty<JobSpot>(),
                MarketFish.KingCrab or MarketFish.JonahCrab=>(water==null?CrabGround.Gull:water is WhiteShelf?WhiteShelf.Crab:Array.Empty<CrabGround>()).Select(g=>new JobSpot(g.Name,g.Point,g.Stock)),
                MarketFish.Shrimp=>(water==null?ShrimpGround.All:Array.Empty<ShrimpGround>()).Select(g=>new JobSpot(g.Name,g.Point,g.Stock)),
                MarketFish.Scallop=>ScallopGround.In(job.Region).Where((g,i)=>i%ScallopGround.Patches==0).Select(g=>new JobSpot(g.Name,g.Point,g.Stock*ScallopGround.Patches)),
                MarketFish.Squid=>(water==null?SquidGround.All:Array.Empty<SquidGround>()).Select(g=>new JobSpot(g.Name,g.Point,g.Stock)),
                MarketFish.Tuna=>(water==null?TunaGround.All:Array.Empty<TunaGround>()).Select(g=>new JobSpot(g.Name,g.Point,g.Stock)),
                _=>(water?.Bottom??BottomGround.Gull).Where(g=>g.Species==(job.Fish==MarketFish.Halibut?StockKind.Halibut:StockKind.Cod))
                    .Select(g=>new JobSpot(g.Name,g.Point,g.Stock))
            };
            return found.OrderBy(s=>Inlet.Range(s.Point,Harbor.Berth)).ToArray();
        }
        // Rod fish to expect near a bank. water: its region, null in Gull Inlet. index: place of the bank in its list.
        static float RodFish(IPracticeWater water,Bank b,int index)
        {
            if(water!=null)return ChartedWater.RodStock(b.Point); // One school keeps to each bank.
            int schools=index<Banks.Inshore?(Population.PerDay-1-index)/Banks.Inshore+1:Population.Apiece; // Schools are dealt to the first banks in turn.
            return 30*schools*Math.Min(1,3600/(b.Width*b.Width));         // About 30 fish each, anywhere in the bank.
        }
        /// <summary>The good grounds for a job, nearest first, at most three.</summary>
        static JobSpot[] Best(Contract job)
        {
            var all=Spots(job);              // Those it may name.
            if(job.Fish is MarketFish.Cod or MarketFish.Halibut)all=all.Where(s=>Inlet.Range(s.Point,Harbor.Berth)<=LineTrip).ToArray();
            float most=all.Take(Choices).Select(s=>s.Fish).DefaultIfEmpty().Max(); // Fish at the best of the nearest grounds. Richer ones far out must not push these off the list.
            return all.Where(s=>s.Fish>=Good*most).Take(Choices).ToArray();
        }
        /// <summary>
        /// The ground a job sends the crew to, or null when its fish has none. The same job always gives the same ground. The money is
        /// left out of the choice, because the first contract only gets its target when the crew signs.
        /// </summary>
        public static JobSpot? Pick(Contract job)
        {
            var best=Best(job);
            return best.Length==0?(JobSpot?)null:best[(job.Days+(int)job.Weather+(int)job.Threat)%best.Length];
        }

        /// <summary>A depth printed on the chart.</summary>
        public readonly struct Sounding
        {
            public readonly float X,Y;  // Middle of the number, page units from the top left.
            public readonly int Metres; // Depth there.
            public Sounding(float x,float y,int metres){X=x;Y=y;Metres=metres;}
        }
        public readonly float Wide,High;     // Size of the page the chart fills, page units.
        public readonly int W,H;             // Size of the picture, pixels.
        public readonly byte[] Pixels;       // RGBA, bottom row first, as Unity wants it.
        public readonly List<Sounding> Depths=new List<Sounding>(); // The numbers, already drawn into Pixels. Empty for a chart without them.
        public readonly float Zoom;          // Page units to a metre.
        readonly V middle;                   // World position in the middle of the page.
        readonly Func<V,float> depth;        // Depth of the region at a world position.

        /// <summary>Where a world position is on the page, page units from the top left.</summary>
        public (float X,float Y) At(V p)=>(Wide/2+(p.X-middle.X)*Zoom,High/2-(p.Z-middle.Z)*Zoom);
        /// <summary>Whether a boat can go straight from the dock to a place with room on both sides.</summary>
        public bool Straight(V to)
        {
            float far=Inlet.Range(Harbor.Berth,to); // Length of the course, metres.
            var side=(to-Harbor.Berth)/far*10;     // Ten metres along the course. Turned, it is the room a boat needs beside her.
            side=new V(-side.Z,0,side.X);
            for(float d=20;d<far;d+=4)             // Leaves out the berth itself.
                for(int i=-1;i<=1;i++)if(depth(V.Lerp(Harbor.Berth,to,d/far)+i*side)<3)return false;
            return true;
        }
        V World(float x,float y)=>new V(middle.X+(x-Wide/2)/Zoom,0,middle.Z-(y-High/2)/Zoom);

        /// <summary>
        /// Draws the chart of a job. wide, high: size of the page, page units. top, right: how much of it the menu covers there.
        /// fine: pixels to a page unit. numbers: whether the depths are written on it.
        /// </summary>
        public JobChart(Contract job,float wide,float high,float top,float right,float fine,bool numbers=true)
        {
            Wide=wide;High=high;W=(int)(wide*fine);H=(int)(high*fine);Pixels=new byte[W*H*4];
            var water=Region.WaterOf(job.Region);
            if(water==null)depth=Soundings.GullDepth;else depth=water.Depth;
            // The window holds the dock and every good ground, in the part of the page the menu leaves free.
            const float edge=95;             // Page units kept free around them, for the ring and the names.
            var show=Best(job).Select(s=>s.Point).Append(Harbor.Berth).ToArray(); // What has to be in view.
            float x0=show.Min(p=>p.X),x1=show.Max(p=>p.X),z0=show.Min(p=>p.Z),z1=show.Max(p=>p.Z);
            float freeW=wide-right,freeH=high-top; // Size of the free part.
            Zoom=Math.Min(2,Math.Min((freeW-2*edge)/Math.Max(1,x1-x0),(freeH-2*edge)/Math.Max(1,z1-z0)));
            middle=new V((x0+x1)/2+right/2/Zoom,0,(z0+z1)/2+top/2/Zoom);
            Paint(fine);
            if(!numbers)return;
            // Numbers on a loose grid, moved a little so they do not stand in rows.
            var dice=new Random(5);
            for(float y=34;y<high;y+=78)for(float x=34;x<wide;x+=92)
            {
                float u=x+dice.Next(-18,19),v=y+dice.Next(-16,17),d=depth(World(u,v));
                if(d<=2)continue;
                var spot=new Sounding(u,v,(int)Math.Round(d));
                Depths.Add(spot);Write(spot,fine);
            }
        }
        // Lines of each digit on a grid 4 wide and 8 high, from the top left: x, y, x, y and so on along one stroke.
        // Drawn into the picture, because some 170 labels in the menu cost time every frame.
        static readonly float[][] digits=
        {
            new[]{1,0,3,0,4,1.5f,4,6.5f,3,8,1,8,0,6.5f,0,1.5f,1,0},
            new[]{.6f,1.6f,2.2f,0,2.2f,8},
            new[]{0,1.6f,1,0,3,0,4,1.4f,4,2.8f,0,8,4,8},
            new[]{0,1,1,0,3,0,4,1.2f,4,2.7f,3,3.8f,1.6f,3.8f,3,3.8f,4,5,4,6.7f,3,8,1,8,0,7},
            new[]{3,8,3,0,0,5.6f,4.2f,5.6f},
            new[]{3.8f,0,.5f,0,.3f,3.6f,1.2f,3,3,3,4,4.2f,4,6.6f,3,8,1,8,0,7},
            new[]{3.8f,1,3,0,1,0,0,1.5f,0,6.5f,1,8,3,8,4,6.5f,4,4.7f,3,3.5f,1,3.5f,0,4.7f},
            new[]{0,0,4,0,1.4f,8},
            new[]{1,3.8f,0,2.7f,0,1.2f,1,0,3,0,4,1.2f,4,2.7f,3,3.8f,1,3.8f,0,5,0,6.7f,1,8,3,8,4,6.7f,4,5,3,3.8f},
            new[]{.2f,7,1,8,3,8,4,6.5f,4,1.5f,3,0,1,0,0,1.5f,0,3.3f,1,4.5f,3,4.5f,4,3.3f}
        };
        // Draws one depth into the picture. fine: pixels to a page unit.
        void Write(Sounding spot,float fine)
        {
            const int ink=0x4C5F66;                                  // Colour of the numbers.
            float unit=1.45f*fine,step=5.7f*unit,half=.95f*fine;     // One square of the digits' grid, from one digit to the next, and half a stroke's width. Pixels.
            string text=spot.Metres.ToString(System.Globalization.CultureInfo.InvariantCulture);
            float left=spot.X*fine-((text.Length-1)*step+4*unit)/2,up=spot.Y*fine-4*unit; // Top left of the first digit, pixels.
            for(int k=0;k<text.Length;k++,left+=step)
            {
                var way=digits[text[k]-'0'];
                for(int y=Math.Max(0,(int)(up-half-1));y<Math.Min(H,up+8*unit+half+2);y++)
                for(int x=Math.Max(0,(int)(left-half-1));x<Math.Min(W,left+4.2f*unit+half+2);x++)
                {
                    float near=float.MaxValue;                       // Square of the distance to the nearest stroke, pixels.
                    for(int i=0;i+3<way.Length;i+=2)
                    {
                        float ax=left+way[i]*unit,ay=up+way[i+1]*unit,bx=left+way[i+2]*unit-ax,by=up+way[i+3]*unit-ay; // One line: its start, and the way to its end.
                        float along=Math.Clamp(((x-ax)*bx+(y-ay)*by)/(bx*bx+by*by),0,1),dx=x-ax-along*bx,dy=y-ay-along*by;
                        near=Math.Min(near,dx*dx+dy*dy);
                    }
                    float share=Math.Min(1,half+.5f-(float)Math.Sqrt(near)); // How much ink this pixel gets.
                    if(share<=0)continue;
                    int to=4*((H-1-y)*W+x);
                    int mixed=Mix(Pixels[to]<<16|Pixels[to+1]<<8|Pixels[to+2],ink,share);
                    Pixels[to]=(byte)(mixed>>16);Pixels[to+1]=(byte)(mixed>>8);Pixels[to+2]=(byte)mixed;
                }
            }
        }
        const int Paper=0xF7F4E8,Mid=0xD6E8E8,Near=0xB2D5DC,Shoal=0x92C3D0,Ground=0xE8CD8F,Contour=0x749EAC,Shore=0x3A342C; // Colours of the picture.
        void Paint(float fine)
        {
            const int cell=4;                          // Pixels between two measured depths. Between them it is a straight line.
            int cols=W/cell+2,rows=H/cell+2;           // Measured depths across and down.
            var d=new float[cols*rows];
            for(int r=0;r<rows;r++)for(int c=0;c<cols;c++)d[r*cols+c]=depth(World(c*cell/fine,r*cell/fine));
            float thin=.75f*fine,thick=2*fine;         // Half the width of a depth line and of the coast, pixels.
            for(int y=0;y<H;y++)for(int x=0;x<W;x++)
            {
                int i=y/cell*cols+x/cell;              // The measured depth to the top left.
                float s=x%cell/(float)cell,t=y%cell/(float)cell,a=d[i],b=d[i+1],e=d[i+cols],f=d[i+cols+1];
                float z=(a+(b-a)*s)*(1-t)+(e+(f-e)*s)*t;
                float gx=((b-a)*(1-t)+(f-e)*t)/cell,gy=((e-a)*(1-s)+(f-b)*s)/cell; // How fast it changes, metres a pixel.
                float slope=(float)Math.Sqrt(gx*gx+gy*gy);
                int color=z<=.25f?Ground:z<5?Shoal:z<10?Near:z<20?Mid:Paper;
                if(slope>1e-5f)
                {
                    float line=Math.Max(5,(float)Math.Round(z/5)*5),far=Math.Abs(z-line)/slope; // The nearest depth line and how far off it is, pixels.
                    if(z>.25f && far<thin+.5f)color=Mix(color,Contour,Math.Min(1,thin+.5f-far));
                    far=Math.Abs(z-.25f)/slope;
                    if(far<thick+.5f)color=Mix(color,Shore,Math.Min(1,thick+.5f-far));
                }
                int grain=(unchecked((x*73856093)^(y*19349663))>>8&15)-8; // Paper is not quite even.
                int to=4*((H-1-y)*W+x);
                Pixels[to]=Tone((color>>16)+grain);Pixels[to+1]=Tone((color>>8&255)+grain);Pixels[to+2]=Tone((color&255)+grain);Pixels[to+3]=255;
            }
        }
        static byte Tone(int c)=>(byte)Math.Clamp(c,0,255);
        // share: how much of b, 0 to 1.
        static int Mix(int a,int b,float share)
        {
            int Part(int shift)=>(int)((a>>shift&255)+((b>>shift&255)-(a>>shift&255))*share)<<shift;
            return Part(16)|Part(8)|Part(0);
        }
    }
}
