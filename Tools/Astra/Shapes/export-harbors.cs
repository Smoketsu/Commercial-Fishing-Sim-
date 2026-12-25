// Cuts the harbors, the old dory and the tug out of the game's drawing code, one OBJ per piece.
//
//     export-harbors.sh <repository> <output folder>        (needs the .NET 8 SDK; takes about a minute)
//
// The harbors are drawn by methods. export-harbors.sh copies the code and adds a call to Trace.Add where each harbor adds a corner,
// so every triangle is known by the methods that drew it. "cuts" below says which methods make which piece.
// Metres: x east, y up from the sea, z north. A piece's origin is the middle of its box at sea level; index.csv has where that is on the chart.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Minnow;
using Minnow.Editor;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static class Trace
    {
        public static readonly List<V> Points=new List<V>();       // Three corners a triangle, on the chart.
        public static readonly List<string> Makers=new List<string>(); // Of each triangle: the methods that drew it, outermost first.

        // p: the next corner. Called from the copied code.
        public static void Add(V p)
        {
            if(Points.Count%3==0)
            {
                var names=new List<string>();
                foreach(var frame in new System.Diagnostics.StackTrace(1,false).GetFrames())
                {
                    string name=frame.GetMethod()?.Name??"";
                    if(name==".ctor")break;
                    if(name.StartsWith("<")&&name.Contains("g__"))name=name.Substring(name.IndexOf("g__")+3).Split('|')[0]; // A local function.
                    names.Add(name);
                }
                names.Reverse();
                Makers.Add(string.Join("/",names)+"/");
            }
            Points.Add(p);
        }
    }
}

class Program
{
    static string folder;                                          // Where the files go.
    static readonly List<string> index=new List<string>{"file,east,north,wide_x,long_z,low_y,high_y,triangles,also_at"};

    // Middle of the box around the corners, at sea level, and its two ends.
    static (V middle,V low,V high) Bounds(List<V> points)
    {
        V low=points.Aggregate(V.Min),high=points.Aggregate(V.Max);
        return (new V((low.X+high.X)/2,0,(low.Z+high.Z)/2),low,high);
    }

    // name: file without .obj. points: three corners a triangle. origin: what becomes zero. also: other places of the same shape.
    static void Write(string name,List<V> points,V origin,string also="")
    {
        var (_,low,high)=Bounds(points);
        string path=Path.Combine(folder,name+".obj");
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        var numbers=new Dictionary<V,int>();                       // Corner, rounded to a tenth of a millimetre -> its number in the file.
        using var file=new StreamWriter(path);
        var faces=new List<string>();
        for(int i=0;i<points.Count;i+=3)
        {
            var n=new int[3];
            for(int k=0;k<3;k++)
            {
                V p=points[i+k]-origin;
                p=new V(MathF.Round(p.X,4),MathF.Round(p.Y,4),MathF.Round(p.Z,4));
                if(!numbers.TryGetValue(p,out n[k])){numbers[p]=n[k]=numbers.Count+1;file.Write(FormattableString.Invariant($"v {p.X} {p.Y} {p.Z}\n"));}
            }
            if(n[0]!=n[1]&&n[1]!=n[2]&&n[0]!=n[2])faces.Add($"f {n[0]} {n[1]} {n[2]}\n");
        }
        foreach(var f in faces)file.Write(f);
        index.Add(FormattableString.Invariant($"{name},{origin.X:F2},{origin.Z:F2},{high.X-low.X:F2},{high.Z-low.Z:F2},{low.Y:F2},{high.Y:F2},{points.Count/3},{also}"));
    }

    // Groups of triangles more than gap metres apart, seen from above.
    static List<List<V>> Split(List<V> points,float gap)
    {
        var parent=new Dictionary<(int,int),(int,int)>();          // Square of the ground, gap/2 wide -> a square of the same group.
        (int,int) Root((int,int) c){while(parent[c]!=c)c=parent[c]=parent[parent[c]];return c;}
        (int,int) Cell(float x,float z)=>((int)MathF.Floor(x*2/gap),(int)MathF.Floor(z*2/gap));
        void Join((int,int) a,(int,int) b){parent[Root(a)]=Root(b);}
        for(int i=0;i<points.Count;i+=3)
        {
            var first=Cell(points[i].X,points[i].Z);
            for(int u=0;u<=12;u++)for(int v=0;v<=12-u;v++)         // Points spread over the triangle.
            {
                V p=points[i]+(points[i+1]-points[i])*(u/12f)+(points[i+2]-points[i])*(v/12f);
                var c=Cell(p.X,p.Z);
                parent.TryAdd(c,c);Join(c,first);
            }
        }
        foreach(var c in parent.Keys.ToList())
            for(int x=-1;x<=1;x++)for(int z=-1;z<=1;z++)if(parent.ContainsKey((c.Item1+x,c.Item2+z)))Join(c,(c.Item1+x,c.Item2+z));
        var groups=new Dictionary<(int,int),List<V>>();
        for(int i=0;i<points.Count;i+=3)
        {
            var root=Root(Cell(points[i].X,points[i].Z));
            if(!groups.TryGetValue(root,out var g))groups[root]=g=new List<V>();
            g.AddRange(points.GetRange(i,3));
        }
        return groups.Values.ToList();
    }

    // Draws one harbor and writes its pieces.
    // place: folder. draw: makes it. cuts: file, start of the methods' names, and the gap that parts copies from each other, 0 for one piece.
    static void Harbor(string place,Action draw,params (string file,string makers,float gap)[] cuts)
    {
        Trace.Points.Clear();Trace.Makers.Clear();
        draw();
        foreach(var (file,makers,gap) in cuts)
        {
            var starts=makers.Split(' ');
            var points=new List<V>();
            for(int i=0;i<Trace.Makers.Count;i++)
                if(starts.Any(s=>Trace.Makers[i].StartsWith(s+"/")))points.AddRange(Trace.Points.GetRange(i*3,3));
            if(points.Count==0)throw new Exception($"{place}/{file}: nothing is drawn by {makers}");
            if(gap==0){Write(place+"/"+file,points,Bounds(points).middle);continue;}
            var kinds=new List<List<List<V>>>();                   // Groups with the same shape, turned or not.
            foreach(var group in Split(points,gap))
            {
                if(group.Count<150)continue;                       // Loose ends.
                string Kind(List<V> g){var (_,l,h)=Bounds(g);var s=h-l;return $"{g.Count} {MathF.Round(MathF.Min(s.X,s.Z)*2)} {MathF.Round(MathF.Max(s.X,s.Z)*2)} {MathF.Round(s.Y*2)}";}
                var same=kinds.Find(k=>Kind(k[0])==Kind(group));
                if(same==null)kinds.Add(new List<List<V>>{group});else same.Add(group);
            }
            int number=0;
            foreach(var k in kinds.OrderByDescending(k=>k.Count))
                Write($"{place}/{file}-{++number:00}",k[0],Bounds(k[0]).middle,string.Join(" ",k.Skip(1).Select(g=>{V m=Bounds(g).middle;return FormattableString.Invariant($"({m.X:F1} {m.Z:F1})");})));
        }
        Console.WriteLine(place);
    }

    static void Main(string[] args)
    {
        folder=args[0];

        // The old dory on the Kettle's beach. It is drawn at (-13.5, 1.57, 6) from the beach's origin, turned .34 about y.
        var beach=new InletArt().Parts.Find(p=>p.Name=="Kettle • beach");
        var turn=System.Numerics.Quaternion.CreateFromAxisAngle(V.UnitY,-.34f);
        var local=beach.Points.ConvertAll(p=>V.Transform(p-new V(-13.5f,1.57f,6),turn)); // The dory's own axes: bow toward +z.
        var dory=new List<V>();
        for(int i=0;i<local.Count;i+=3)
            if(local.GetRange(i,3).All(p=>MathF.Abs(p.X)<1&&p.Y>-.3f&&p.Y<1&&MathF.Abs(p.Z)<2.9f))dory.AddRange(local.GetRange(i,3));
        Write("gull-inlet/dory",dory,V.Zero);

        // The tug that brings a dead boat home, in her own metres.
        Write("tug/tug",Loft.HarborTug().Parts["Pier 07"].Faces.Values.SelectMany(f=>f).ToList(),V.Zero);

        Harbor("bell-bank",()=>new BellArt(),
            ("works-building","Works/Building",.3f),("chimney","Works/Chimney",0),("ice-conveyor","Works/Conveyor",0),("tanks","Works/Spin",.3f),
            ("house","Town/House",.3f),("lighthouse","Tower",0),("quay","Quay Stubs",0));
        Harbor("bell-bank-yard",()=>BellPort.Gear(),("all","Apron Slip Details Yard",.15f));
        var cart=new List<V>();                                    // The ice cart, at rest.
        var rig=new BellShift.Piece[BellShift.Limit];
        int count=BellShift.Sample(0,rig);
        for(int i=0;i<count;i++)
        {
            var r=rig[i];
            if(r.Who!=0||MathF.Abs(r.Center.X-BellShift.Cart(0))>1.6f||MathF.Abs(r.Center.Z-306)>1||r.Center.Y>2.6f)continue;
            V[] a={r.Right/2,r.Up/2,r.Forward/2};
            for(int k=0;k<3;k++)foreach(int s in new[]{-1,1})      // The six sides of a box. Round parts come out square.
            {
                V n=a[k]*s,u=a[(k+1)%3]*s,v=a[(k+2)%3];
                cart.AddRange(new[]{r.Center+n-u-v,r.Center+n+u-v,r.Center+n+u+v,r.Center+n-u-v,r.Center+n+u+v,r.Center+n-u+v});
            }
        }
        Write("bell-bank/ice-cart",cart,new V(BellShift.Cart(0),0,306));

        Harbor("needle-sound",()=>new NeedleArt(),
            ("shed","Build/Works/Building Build/Works/Store",.3f),("house","Build/Works/House",.3f),("lighthouse","Build/Lighthouse",0),
            ("pier","Build/Works/Quay",0),("pier-gear","Build/Works/Crate Build/Works/YardLight Build/Works/Ring Build/Works/Float",.3f));
        Harbor("ice-strait",()=>new IceArt(),
            ("pier","Pier/BoardFloor Pier/UnderDeck Pier/TimberPile Pier/FenderLine Pier/EdgeRail Pier/PierHead",0),
            ("quay","HarbourWorks/Box HarbourWorks/BoardFloor HarbourWorks/FenderLine HarbourWorks/EdgeRail HarbourWorks/BoatSlip",0),
            ("waterfront","HarbourWorks/HarbourHouse HarbourWorks/LeanRoof HarbourWorks/OfficeFront HarbourWorks/QuayStores",.3f),
            ("slip-winch","HarbourWorks/Winch",0),("windsock","HarbourWorks/Windsock",0),
            ("cottage","Settlement/Cottage Settlement/Solid Settlement/Panel",.3f));
        Harbor("white-shelf",()=>new WhiteShelfArt(null),
            ("pier","Landscape/Works/Pier",0),("hall","Landscape/Works/Hall",.3f),("conveyor","Landscape/Works/Conveyor",0),
            ("plant","Landscape/Works/Plant",.3f),("yard","Landscape/Works/YardDetails",.3f),("floodlight","Landscape/Works/Flood",.3f));
        Harbor("the-sounding",()=>new SoundingArt(),
            ("fish-dock","WorkingDocks/Wharf",1),("dock-gear","WorkingDocks/FishGear",.3f),("plant","Architecture/Plant",0),
            ("house","Architecture/HarborHouse",.3f),("boat","Fleet",.3f));

        File.WriteAllLines(Path.Combine(folder,"index.csv"),index);
    }
}
