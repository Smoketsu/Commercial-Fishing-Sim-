using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    // What Gull Inlet's land is made of, and how its textures blend. InletBuilder turns this into normals and vertex colors.
    public sealed partial class InletArt
    {
        // One for each triangle. Plain triangles keep their single paint color: buildings, trees, and the wet foot of the rocks.
        public enum Soil { Plain, Rock, Heath, Turf, Sand, Woods, Fell }
        Soil soil;                                      // What Tri writes down for the triangles it adds. Begin sets it back to Plain.
        // How much grass (X), sand (Y) and forest (Z) lies on each kind of ground, 0 to 1. Bare rock is what is left.
        // Near 0.5 the noise in the blend map decides, so the textures meet in patches.
        static V Share(Soil kind)=>kind switch
        {
            Soil.Rock=>P(.14f,0,0),
            Soil.Heath=>P(.58f,0,0),                    // The strip between the rocks and the grass.
            Soil.Turf=>P(1,0,.3f),
            Soil.Sand=>P(.1f,1,0),
            Soil.Woods=>P(.8f,0,.74f),
            Soil.Fell=>P(.46f,0,.5f),                   // The far ranges, where the forest thins out into rock.
            _=>default
        };
        const float Crease=.64f;                        // Cosine of the sharpest bend that is still shaded round, 50 degrees.
        // Shading directions, and the share of each texture, for the corners of one part's triangles.
        // Corners in the same place get the same share, so the textures run on across the edges of the triangles.
        public static (V[] Normals,V[] Shares) Dress(Part part)
        {
            int count=part.Points.Count;                // Corners, three for each triangle.
            var normals=new V[count];var shares=new V[count];
            var faces=new V[count/3];                   // Direction of each triangle, as long as twice its area.
            var spots=new Dictionary<(int,int,int),List<int>>(); // The land's triangles that meet in one place. Places are rounded to 5 mm.
            (int,int,int) Spot(V p)=>((int)Round(p.X*200),(int)Round(p.Y*200),(int)Round(p.Z*200));
            for(int i=0;i<count;i++)
            {
                int t=i/3;                              // This corner's triangle.
                if(i%3==0)faces[t]=V.Cross(part.Points[i+1]-part.Points[i],part.Points[i+2]-part.Points[i]);
                if(part.Soil[t]==Soil.Plain)continue;
                var key=Spot(part.Points[i]);
                if(!spots.TryGetValue(key,out var list))spots[key]=list=new List<int>();
                list.Add(t);
            }
            for(int i=0;i<count;i++)
            {
                int t=i/3;V own=V.Normalize(faces[t]);  // own: this triangle's direction.
                normals[i]=own;
                if(part.Soil[t]==Soil.Plain)continue;
                V way=default,mix=default;              // Sums over the triangles that meet here.
                var near=spots[Spot(part.Points[i])];
                foreach(int k in near)
                {
                    mix+=Share(part.Soil[k]);
                    if(V.Dot(own,V.Normalize(faces[k]))>Crease)way+=faces[k];
                }
                normals[i]=V.Normalize(way);mix/=near.Count;
                // Grass and sand slide off steep rock. Trees hold on a little longer. The low edge of a beach is sand however steep it is drawn.
                float flat=Inlet.Ease(.54f,.8f,normals[i].Y),held=Inlet.Ease(.3f,.58f,normals[i].Y); // 0 on a cliff, 1 on a gentle slope.
                float edge=Inlet.Ease(1.5f,.9f,part.Points[i].Y);                                    // 0 above the edge of the water, 1 at it.
                shares[i]=P(mix.X*flat,mix.Y*Max(flat,edge),mix.Z*held);
            }
            return (normals,shares);
        }
        // The land's blend map: three independent noises for grass, sand and forest, as RGBA bytes. It repeats without a seam.
        // size: pixels along one side. 128 is the middle, where Share alone decides.
        public static byte[] Patches(int size)
        {
            var map=new byte[size*size*4];
            (int Waves,float Weight)[] layers={(5,.34f),(13,.26f),(41,.2f),(127,.2f)}; // Waves across the map, and how much each counts.
            System.Threading.Tasks.Parallel.For(0,size,y=>
            {
                for(int x=0;x<size;x++)for(int c=0;c<4;c++)
                {
                    float sum=0,u=(x+.5f)/size,v=(y+.5f)/size; // sum: noise, 0 to 1. u, v: place in the map, 0 to 1.
                    foreach(var (waves,weight) in layers)sum+=weight*WhiteShelfArt.Maps.Tile(u,v,waves,waves,811+c);
                    map[(y*size+x)*4+c]=c==3?(byte)255:(byte)(255*System.Math.Clamp(.5f+1.9f*(sum-.5f),0,1)+.5f);
                }
            });
            return map;
        }
        // What the mainland is made of d metres inland from the shore at z. It follows the colors of Strata.
        static Soil Bed(float z,float d)
        {
            if(d<10 && Sand(z)>.49f)return d<6?Soil.Sand:Soil.Heath;
            if(d<9 && Crag(z)>.38f)return Soil.Rock;
            if(d>470 && Relief(z,d)>212+21*Sin(.031f*z))return Soil.Rock; // Above the trees.
            return d<3?Soil.Rock:d<9?Soil.Heath:d<119?Soil.Turf:d<450?Soil.Woods:Soil.Fell;
        }
    }
}
