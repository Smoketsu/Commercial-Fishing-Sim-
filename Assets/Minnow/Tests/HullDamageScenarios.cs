using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;
using V2=System.Numerics.Vector2;

namespace Minnow
{
    // Dents in hull plating, checked on two flat plates that meet amidships.
    public static partial class Scenarios
    {
        static void HullDents()
        {
            const float side=4.5f;                       // Starboard side of the test hull, deck metres.
            const float tons=1000;                       // Kilograms in a ton.
            var amid=new V(side,0,0);                    // Where every blow lands, on the seam between the plates.
            // One plate from aft to fore, 6 m high, in two triangles. Its forward plate has a cut edge at the seam, as the model's do.
            HullSkin Plate(float aft,float fore)
            {
                var s=new HullSkin{Parts=new[]{new List<int>{0,1,2,1,3,2}}};
                foreach(var p in new[]{new V(side,-3,aft),new V(side,3,aft),new V(side,-3,fore),new V(side,3,fore)})
                {
                    s.Points.Add(p);s.Normals.Add(V.UnitX);s.Uv.Add(new V2(p.Z,p.Y));
                }
                return s;
            }
            // Dents both plates. knots: how fast ice comes at the plating, way: the direction it moves, mass: kilograms behind it.
            HullDent Strike(float knots,V way,float mass,out HullSkin[] skins)
            {
                skins=new[]{Plate(-8,0),Plate(0,8)};
                var dent=new HullDent(HullHit.From(amid+V.UnitX*.7f,V.Normalize(way)*knots*.5144f,V.UnitX,mass),skins);
                foreach(var s in skins)dent.Apply(s);
                return dent;
            }
            static float Deepest(HullSkin[] skins)=>skins.Max(s=>s.Points.Max(p=>side-p.X)); // Metres pushed in at the worst place.

            float last=0; // Depth at the speed before.
            foreach(float knots in new[]{3f,6f,10f})
            {
                var dent=Strike(knots,new V(-1,0,-1),380*tons,out var skins);
                Check(V.Distance(dent.Middle,amid)<.01f && dent.Out.X>.999f,"Dent is off the nearest plate");
                float deep=Deepest(skins);
                Check(deep>last+.03f && deep<.8f,"Faster must dent deeper, and never reach the cabins");
                last=deep;
                // Both plates must follow the same line along the seam, or the sea shows through it.
                var seam=skins.Select(s=>new HashSet<V>(s.Points.Where(p=>System.Math.Abs(p.Z)<.0001f))).ToArray();
                Check(seam[0].Count>10 && seam[0].SetEquals(seam[1]),"Gap opened between two plates");
                foreach(var s in skins)
                {
                    Check(s.Points.Count==s.Normals.Count && s.Points.Count==s.Uv.Count && s.Parts[0].All(i=>i<s.Points.Count),"Mesh lists differ");
                    Check(s.Normals.All(n=>System.Math.Abs(n.Length()-1)<.001f),"Broken shading");
                    Check(s.Points.Where(p=>System.Math.Abs(p.Z)>7.9f).All(p=>p.X==side),"Plating far away moved");
                }
                var scar=dent.Scar(skins);
                Check(scar.Parts[0].Count>0 && scar.Uv.All(u=>u.X>=0 && u.X<=1 && u.Y>=0 && u.Y<=1),"Scar leaves its picture");
            }
            Strike(6,-V.UnitX,380*tons,out var square);Strike(6,new V(-.3f,0,-1),380*tons,out var glancing);
            Check(Deepest(square)>Deepest(glancing)+.05f,"A square blow must dent deeper than a glancing one");
            Strike(40,-V.UnitX,3800*tons,out var worst);
            Check(Deepest(worst)<.8f,"The worst blow must stop short of the cabins");
            Strike(6,-V.UnitX,20*tons,out var log);
            Check(Deepest(log)<Deepest(square)*.6f,"A light thing must dent less");
            Strike(6,-V.UnitX,380*tons,out var again);
            Check(square[0].Points.SequenceEqual(again[0].Points),"Two computers would draw different dents");
        }
    }
}
