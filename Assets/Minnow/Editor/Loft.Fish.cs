using System;
using System.Collections.Generic;
using static System.MathF;
using UV=System.Numerics.Vector2;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    /// <summary>Cuts a whole fish into parts that turn about their front end, for FishBake. The fish has its nose toward +Z and its back toward +Y.</summary>
    static class FishCut
    {
        // Radians that a joint's rounded end reaches round. More than the largest bend: CatchPose turns a tail stalk .91 and a tail fin 1.16.
        public const float Reach=1.25f;

        // The part between two distances behind the nose. Its front end, unless that is the nose itself, goes on forward inside the part before it,
        // round the joint's upright axis, so a bend slides that skin out and opens no gap.
        // A fin of a pair, which is a piece of its own on one side of the fish, is never cut: it is whole on the part that has its middle.
        // points, normals, uv: place, direction and skin position of each point of the fish. triangles: three of them for each face.
        // from, to: the two distances, in the unit of points. steps: rows of faces round the joint, fewer for a simple shape.
        public static (V[] Points,V[] Normals,UV[] Uv,int[] Triangles) Part(V[] points,V[] normals,UV[] uv,int[] triangles,float from,float to,int steps)
        {
            var at=new List<V>(points);var facing=new List<V>(normals);var skin=new List<UV>(uv); // The fish's own points, then the new ones.
            var made=new Dictionary<(int,int,float),int>();                                      // New point on the edge between two points, at a cut.
            var faces=new List<int>();                                                           // The part's triangles, in those points.
            var lip=new List<(int,int)>();                                                       // Edges round the front cut, in the direction of their face.
            int Add(V p,V n,UV s){at.Add(p);facing.Add(n);skin.Add(s);return at.Count-1;}
            // What is left of a face on one side of a cut. cut: distance behind the nose. behind: keeps the side away from the nose.
            List<int> Clip(List<int> face,float cut,bool behind)
            {
                var left=new List<int>();
                for(int i=0;i<face.Count;i++)
                {
                    int a=face[i],b=face[(i+1)%face.Count];              // Ends of this edge.
                    float da=-at[a].Z-cut,db=-at[b].Z-cut;               // How far behind the cut they are.
                    if(!behind){da=-da;db=-db;}
                    if(da>=0)left.Add(a);
                    if(da*db>=0)continue;
                    var key=(Math.Min(a,b),Math.Max(a,b),cut);
                    if(!made.TryGetValue(key,out int mid))
                    {
                        var (p,q,_)=key;
                        float t=(-cut-at[p].Z)/(at[q].Z-at[p].Z);        // Share of the way from p to q.
                        var place=V.Lerp(at[p],at[q],t);place.Z=-cut;
                        made[key]=mid=Add(place,V.Normalize(V.Lerp(facing[p],facing[q],t)),UV.Lerp(skin[p],skin[q],t));
                    }
                    left.Add(mid);
                }
                return left;
            }
            var extent=Pieces(points,triangles);
            for(int i=0;i<triangles.Length;i+=3)
            {
                var piece=extent[triangles[i]];
                if(piece.Left>0 || piece.Right<0)
                {
                    float middle=(piece.Near+piece.Far)/2;               // How far behind the nose.
                    if(middle>=from && middle<to)for(int j=0;j<3;j++)faces.Add(triangles[i+j]);
                    continue;
                }
                var face=Clip(Clip(new List<int>{triangles[i],triangles[i+1],triangles[i+2]},to,false),from,true);
                if(face.Count<3 || face.TrueForAll(k=>at[k].Z==-from))continue;
                for(int j=2;j<face.Count;j++){faces.Add(face[0]);faces.Add(face[j-1]);faces.Add(face[j]);}
                for(int j=0;j<face.Count;j++)
                {
                    int a=face[j],b=face[(j+1)%face.Count];
                    if(at[a].Z==-from && at[b].Z==-from)lip.Add((a,b));
                }
            }
            var turned=new Dictionary<(int,int),int>();                  // A point of the front cut and a row, to its point there.
            int Turn(int k,int row)
            {
                if(row==0)return k;
                if(turned.TryGetValue((k,row),out int there))return there;
                var p=at[k];var n=facing[k];
                float angle=Reach*row/steps*(p.X<0?-1:1),c=Cos(angle),s=Sin(angle); // Radians, each side toward the nose.
                return turned[(k,row)]=Add(new V(p.X*c,p.Y,p.Z+p.X*s),new V(n.X*c-n.Z*s,n.Y,n.X*s+n.Z*c),skin[k]);
            }
            foreach(var (a,b) in lip)
                for(int row=0;row<steps;row++)
                {
                    int c=Turn(a,row),d=Turn(b,row),e=Turn(a,row+1),f=Turn(b,row+1); // This row's edge, then the next one's.
                    faces.AddRange(new[]{d,c,e,d,e,f});
                }
            // Only the points in use, so that the bounds fit the part.
            var now=new Dictionary<int,int>();                           // Point number until now to its number in the part.
            var used=new List<int>();
            for(int i=0;i<faces.Count;i++)
            {
                if(!now.TryGetValue(faces[i],out int k)){k=now[faces[i]]=used.Count;used.Add(faces[i]);}
                faces[i]=k;
            }
            return (used.ConvertAll(k=>at[k]).ToArray(),used.ConvertAll(k=>facing[k]).ToArray(),used.ConvertAll(k=>skin[k]).ToArray(),faces.ToArray());
        }

        // How far the piece that each point belongs to reaches. Left, Right: its least and most X. Near, Far: distances behind the nose.
        // Faces that share a place are one piece, because the skin's seams have two points in one place.
        static (float Left,float Right,float Near,float Far)[] Pieces(V[] points,int[] triangles)
        {
            var first=new Dictionary<V,int>();                           // Place to the first point there.
            var next=new int[points.Length];                             // Each point's way to the one that stands for its piece, which leads to itself.
            for(int i=0;i<points.Length;i++)if(!first.TryGetValue(points[i],out next[i]))first[points[i]]=next[i]=i;
            int Root(int k){while(next[k]!=k)k=next[k]=next[next[k]];return k;}
            for(int i=0;i<triangles.Length;i++)next[Root(triangles[i])]=Root(triangles[i-i%3]);
            var reach=new Dictionary<int,(float Left,float Right,float Near,float Far)>(); // By the point that stands for the piece.
            for(int i=0;i<points.Length;i++)
            {
                var p=points[i];
                if(!reach.TryGetValue(Root(i),out var r))r=(p.X,p.X,-p.Z,-p.Z);
                reach[Root(i)]=(Min(r.Left,p.X),Max(r.Right,p.X),Min(r.Near,-p.Z),Max(r.Far,-p.Z));
            }
            var each=new (float Left,float Right,float Near,float Far)[points.Length];
            for(int i=0;i<each.Length;i++)each[i]=reach[Root(i)];
            return each;
        }
    }
}
