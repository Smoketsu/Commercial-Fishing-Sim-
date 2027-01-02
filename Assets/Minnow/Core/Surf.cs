using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Where the sea breaks white along a region's coasts, stacks and bergs. Runtime/SurfView.cs draws it.
    // Only for looks: boats, swimmers and the rules never ask for it. See Docs/Water-Techniques.md.
    public static class Surf
    {
        // One place on the waterline. Rows that follow each other are joined into a strip.
        public readonly struct Row
        {
            public readonly V At;            // Point on the waterline, world metres, at height 0.
            public readonly V Out;           // Way to open water, one metre long.
            public readonly float Along;     // Metres walked along the coast so far. Keeps the pattern even round corners. Below 0 on an open reef, which has no rock to hide the foam's inner edge. Round an island it runs up to the far side and back.
            public readonly float Strength;  // 0 at the end of a strip and 1 on an open coast.
            public readonly bool First;      // A new strip starts here, so it isn't joined to the row before.
            public Row(V at,V outward,float along,float strength,bool first){At=at;Out=outward;Along=along;Strength=strength;First=first;}
        }
        public const float Step=2;           // Metres between rows, at most. Up to a quarter more round an iceberg.
        const float Harbour=60,Calm=.3f;     // Metres round the berth where the surf is down to this share. It is back in full after as many metres again.

        const float Taper=12;                // Metres over which a breaker on an outer reef thins out towards each end.

        // Every row of a region. Takes up to a second for the largest one, so ask for it off the main thread.
        // Reads only fixed data of that region, also while the game is in another one.
        public static List<Row> Rows(RegionId id)
        {
            var rows=new List<Row>();
            var water=Region.WaterOf(id);    // Null in Gull Inlet.
            float along=0;
            if(water==null)
            {
                var line=new V[InletMainland.Count];
                for(int i=0;i<line.Length;i++)line[i]=InletMainland.Point(i);
                Trace(line,false);
                for(int i=0;i<6;i++)         // The last four are the slip, Lantern Row's pier and boards, and the company's own fender, all behind the quay's face.
                {
                    var s=InletShore.Land[i];
                    if(s.Round)Ring(s.Center,s.X);
                    else Trace(new[]{s.Center+new V(-s.X,0,-s.Z),s.Center+new V(s.X,0,-s.Z),s.Center+new V(s.X,0,s.Z),s.Center+new V(-s.X,0,s.Z)},true);
                }
            }
            else
            {
                var land=water switch{NoioBay=>NoioBay.Surfed,BellWater=>BellWater.Land,IceStrait=>IceStrait.Land,SoundingMap=>SoundingWater.Land,ChartedWater map=>map.Land,_=>Array.Empty<V[]>()};
                foreach(var shore in land)Trace(shore,true);
                if(water is NoioBay)foreach(var reef in NoioBay.Breakers) // Waves break on her outer reefs, far from any shore.
                {
                    int from=rows.Count;Trace(reef,false); // from: this breaker's first row.
                    float start=rows[from].Along,end=rows[^1].Along;
                    for(int k=from;k<rows.Count;k++) // Thins out over its last metres, or it would look cut off.
                    {
                        var r=rows[k];
                        rows[k]=new Row(r.At,r.Out,-1-r.Along,r.Strength*Min(1,Min(r.Along-start,end-r.Along)/Taper),r.First);
                    }
                }
                if(water is IceStrait)
                    for(int i=0;i<IceStrait.Bergs.Length;i++)
                    {
                        var b=IceStrait.Bergs[i];int from=rows.Count; // from: this berg's first row.
                        Ring(b.Point,b.Radius);
                        for(int k=from;k<rows.Count;k++)     // From the charted circle in to the ice.
                        {
                            var r=rows[k];V way=(r.At-b.Point)/b.Radius;
                            rows[k]=new Row(b.Point+way*IceStrait.BergReach(i,way),r.Out,r.Along,r.Strength,r.First);
                        }
                    }
                else if(water is ChartedWater chart && !(water is SoundingMap))foreach(var s in chart.Stacks)Ring(s.Point,s.Radius); // The Sounding's are harbor piles.
            }
            return rows;

            // Open water with pad metres to spare.
            bool Wet(V p,float pad)=>water!=null?water.Clearance(p)>=pad:InletShore.Home(p,true,pad);
            void Ring(V middle,float radius)
            {
                var line=new V[(int)Max(12,Ceiling(2*PI*radius/Step))];
                for(int i=0;i<line.Length;i++){float a=2*PI*i/line.Length;line[i]=middle+radius*new V(Cos(a),0,Sin(a));}
                Trace(line,true);
            }
            // line: corners of a coast, in order. closed: the last one is joined to the first. An open one has the sea on its right.
            void Trace(V[] line,bool closed)
            {
                int n=line.Length,edges=closed?n:n-1;
                float area=0;                // Twice the area inside. Its sign tells which way round the corners go.
                for(int i=0;i<n && closed;i++){V a=line[i],b=line[(i+1)%n];area+=a.X*b.Z-b.X*a.Z;}
                V Side(int i)                // Way to the sea from edge i.
                {
                    V d=line[(i+1)%n]-line[i];
                    return d.LengthSquared()<1e-6f?V.Zero:V.Normalize(area<0?new V(-d.Z,0,d.X):new V(d.Z,0,-d.X));
                }
                V Corner(int i)              // Way to the sea at corner i, halfway between both edges, so the strip turns without a gap.
                {
                    V on=Side(closed||i<edges?i%n:edges-1),back=Side(i>0?i-1:closed?n-1:0),sum=on+back;
                    return sum.LengthSquared()>.05f?V.Normalize(sum):on==V.Zero?back:on; // The edges fold back on each other when the sum is nearly 0.
                }
                int from=rows.Count,all=0;   // from: this coast's first row. all: rows it would have if none were on land.
                bool joined=false;           // The row before this one was kept.
                for(int i=0;i<edges;i++)
                {
                    V a=line[i],b=line[(i+1)%n],side=Side(i);
                    float length=V.Distance(a,b);
                    if(length<.001f)continue;
                    int parts=(int)Ceiling(length/Step);
                    for(int k=0;k<parts;k++)Add(V.Lerp(a,b,(float)k/parts),k==0?Corner(i):side,along+length*k/parts);
                    along+=length;
                }
                Add(line[edges%n],Corner(edges),along); // The last corner, or the first again.
                if(rows.Count-from==all && closed) // Water all round, so it has no ends. Count the metres up to the far side and down again, or the pattern would jump where it closes.
                {
                    float start=rows[from].Along,total=rows[^1].Along-start; // Metres before this coast, and round it.
                    for(int i=from;i<rows.Count;i++){var r=rows[i];float gone=r.Along-start;rows[i]=new Row(r.At,r.Out,start+Min(gone,total-gone),r.Strength,r.First);}
                    return;
                }
                for(int i=from;i<rows.Count;i++)
                    if(rows[i].First || i+1==rows.Count || rows[i+1].First)rows[i]=new Row(rows[i].At,rows[i].Out,rows[i].Along,0,rows[i].First);

                void Add(V at,V outward,float metres)
                {
                    all++;
                    bool wet=Wet(at+outward,.5f); // False where two outlines touch, or at the edge of the chart.
                    if(wet)rows.Add(new Row(at,outward,metres,Power(at,outward),!joined));
                    joined=wet;
                }
            }
            // How hard the sea can hit this place: looks three ways for how much open water lies in front.
            float Power(V at,V outward)
            {
                float open=0;                // Marks reached, out of 12.
                for(int way=-1;way<=1;way++)
                {
                    float sin=Sin(way*.87f),cos=Cos(way*.87f); // 50 degrees to each side.
                    var ray=new V(outward.X*cos-outward.Z*sin,0,outward.X*sin+outward.Z*cos);
                    foreach(float far in reach)
                    {
                        V p=at+ray*far;
                        V c=BellWater.EN(p); // Every chart but Gull Inlet's has the same size. Past its edge lies open sea.
                        bool off=water!=null && (c.X<0 || c.Z<0 || c.X>BellWater.Width || c.Z>BellWater.Height);
                        if(!off && !Wet(p,1))break;
                        open++;
                    }
                }
                float berth=V.Distance(at,Harbor.Berth);
                return (.3f+.7f*open/12)*(Calm+(1-Calm)*Math.Clamp((berth-Harbour)/Harbour,0,1));
            }
        }
        static readonly float[] reach={20,60,150,300}; // Marks in front of the coast, metres.
    }
}
