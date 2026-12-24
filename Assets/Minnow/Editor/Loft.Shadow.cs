using System;
using System.Collections.Generic;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        // Parts that never move or hide by themselves. Together they cast one shadow, drawn once instead of once per finish.
        internal static readonly string[] Fixed={"Welded hull","Pilothouse","Bridge fittings","Working deck","Ice station","Bridge keepsakes","Deck stowage"};
        const float Speck=.10f;                                       // Pieces no longer than this, in metres, cast no shadow: bolts, screws and lamps on a panel.
        const float Leaf=.015f,LeafLong=.40f;                         // Nor do pieces thinner than Leaf and no longer than LeafLong: rims of dials, badges and trim lying on something.

        // The shape that casts the shadow of some parts, as triangle corners in boat metres. names: parts in Parts. pivot: subtracted from every corner.
        // It leaves out small pieces and flat lettering. The rest is exactly the drawn shape, so shadows stay in place.
        internal List<V> Shadow(IEnumerable<string> names,V pivot)
        {
            var corners=new List<V>();
            foreach(string name in names)
            {
                var group=Parts[name];
                var all=new List<V>();                                // every triangle of this part
                foreach(var batch in group.Faces)
                    if(batch.Key!=Finishes.Livery && batch.Key!=Finishes.Print)all.AddRange(batch.Value);
                // Join corners at the same place, so that touching triangles count as one piece.
                var at=new Dictionary<(int,int,int),int>();
                var id=new int[all.Count];                            // number of each corner's place
                for(int i=0;i<all.Count;i++)
                {
                    var key=((int)MathF.Round(all[i].X*20000),(int)MathF.Round(all[i].Y*20000),(int)MathF.Round(all[i].Z*20000));
                    if(!at.TryGetValue(key,out id[i]))at[key]=id[i]=at.Count;
                }
                var root=new int[at.Count];                           // a place in the same piece, or itself
                for(int i=0;i<root.Length;i++)root[i]=i;
                int Find(int n){while(root[n]!=n)n=root[n]=root[root[n]];return n;}
                for(int i=0;i<all.Count;i+=3){root[Find(id[i+1])]=Find(id[i]);root[Find(id[i+2])]=Find(id[i]);}
                var low=new Dictionary<int,V>();var high=new Dictionary<int,V>(); // each piece's box
                for(int i=0;i<all.Count;i++)
                {
                    int n=Find(id[i]);
                    low[n]=low.TryGetValue(n,out var a) ? V.Min(a,all[i]) : all[i];
                    high[n]=high.TryGetValue(n,out var b) ? V.Max(b,all[i]) : all[i];
                }
                for(int i=0;i<all.Count;i++)
                {
                    V size=high[Find(id[i])]-low[Find(id[i])];
                    float length=size.Length(),thin=MathF.Min(size.X,MathF.Min(size.Y,size.Z));
                    if(length>Speck && (thin>Leaf || length>LeafLong))corners.Add(all[i]+group.Pivot-pivot);
                }
            }
            return corners;
        }
    }
}
