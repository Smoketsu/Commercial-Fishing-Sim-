using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // One mesh of thin strands that is built again every frame: the twine and ropes of a net. The ring net and the gillnet use it.
    // Call Begin, then Thread for every strand, then Show.
    sealed class StrandMesh
    {
        readonly Mesh cloth;                  // What the owner's MeshFilter shows.
        readonly Vector3[] points,facing;     // Corners of every strand, six each, and the direction each faces.
        readonly int[] indices;               // Triangles of all strands that fit: three sides of two triangles each.
        int used,shown;                       // Corners filled this frame, and corners that the triangles cover.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up;

        // owner: gets the filter and the renderer. mat: its look. most: strands that fit.
        public StrandMesh(Transform owner,Material mat,string name,int most)
        {
            cloth=new Mesh{name=name};cloth.MarkDynamic();
            owner.gameObject.AddComponent<MeshFilter>().sharedMesh=cloth;
            var web=owner.gameObject.AddComponent<MeshRenderer>();
            web.sharedMaterial=mat;web.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            points=new Vector3[most*6];facing=new Vector3[most*6];indices=new int[most*18];
            int n=0;
            for(int start=0;start<points.Length;start+=6)
            for(int k=0;k<3;k++)
            {
                int p=start+2*k,q=start+2*((k+1)%3);  // First corner of this edge and of the next.
                indices[n++]=p;indices[n++]=q;indices[n++]=p+1;
                indices[n++]=q;indices[n++]=q+1;indices[n++]=p+1;
            }
        }
        public void Begin()=>used=0;
        // A three-sided tube from a to b, in the owner's metres. One of no length draws nothing. A strand too many is left out.
        public void Thread(Vector3 a,Vector3 b,float radius)
        {
            if(used==points.Length)return;
            Vector3 dir=(b-a).normalized;     // Zero for a strand of no length.
            Vector3 u=Vector3.Cross(dir,Mathf.Abs(dir.y)<.92f ? Y:X).normalized;
            Vector3 v=Vector3.Cross(dir,u)*.8660254f;
            Edge(a,b,u,radius);Edge(a,b,v-.5f*u,radius);Edge(a,b,-.5f*u-v,radius);
        }
        // One long edge of a strand. way: unit direction from its middle.
        void Edge(Vector3 a,Vector3 b,Vector3 way,float radius)
        {
            points[used]=a+way*radius;facing[used++]=way;
            points[used]=b+way*radius;facing[used++]=way;
        }
        // Crossed twine of one piece of net. a, b: upper and lower corner of one end. c, d: of the other. across, down: diamonds each way.
        public void Web(Vector3 a,Vector3 b,Vector3 c,Vector3 d,int across,int down,float radius)
        {
            for(int j=0;j<across;j++)
            {
                float left=j/(float)across,right=(j+1f)/across; // Shares of the way along.
                Vector3 a0=Vector3.Lerp(a,c,left),a1=Vector3.Lerp(a,c,right);
                Vector3 b0=Vector3.Lerp(b,d,left),b1=Vector3.Lerp(b,d,right);
                for(int k=0;k<down;k++)
                {
                    float t=k/(float)down,r=(k+1f)/down;        // Shares of the way down.
                    Thread(Vector3.Lerp(a0,b0,t),Vector3.Lerp(a1,b1,r),radius);
                    Thread(Vector3.Lerp(a1,b1,t),Vector3.Lerp(a0,b0,r),radius);
                }
            }
        }
        public void Show()
        {
            if(used!=shown)cloth.Clear();
            cloth.SetVertices(points,0,used);cloth.SetNormals(facing,0,used);
            if(used!=shown)cloth.SetTriangles(indices,0,used*3,0,false); // The triangles only depend on the number of strands.
            shown=used;
            cloth.RecalculateBounds();
        }
        // Draws only the first ones of what Show was given. strands: how many.
        public void Cut(int strands)
        {
            int ends=Mathf.Min(strands*6,used); // Corners of those strands. Three times as many make their triangles.
            cloth.SetSubMesh(0,new UnityEngine.Rendering.SubMeshDescriptor(0,ends*3){bounds=cloth.bounds,vertexCount=ends},UnityEngine.Rendering.MeshUpdateFlags.DontRecalculateBounds); // The bounds of all of it do, and the range is given here, so Unity need not look at every corner.
        }
        public void Dispose()=>Object.Destroy(cloth);
    }

    // One mesh of soft tubes that is built again every frame: gathered netting, and the inside of a full bag. See HeronNets.Cloth.
    sealed class ClothMesh
    {
        readonly Mesh cloth;                  // What the owner's MeshFilter shows.
        readonly System.Collections.Generic.List<Vector3> points=new System.Collections.Generic.List<Vector3>(); // Corners of all rings.
        readonly System.Collections.Generic.List<int> faces=new System.Collections.Generic.List<int>(),shown=new System.Collections.Generic.List<int>(); // Triangles, and the rings of each tube that they were made for.
        readonly GameObject owner;            // Hidden while there is no cloth.

        // owner: gets the filter and the renderer. mat: its look.
        public ClothMesh(Transform owner,Material mat,string name)
        {
            cloth=new Mesh{name=name};cloth.MarkDynamic();this.owner=owner.gameObject;
            this.owner.AddComponent<MeshFilter>().sharedMesh=cloth;this.owner.AddComponent<MeshRenderer>().sharedMaterial=mat;
        }
        public void Show(Minnow.Heron.HeronNets.Cloth now)
        {
            owner.SetActive(now.Points.Count>0);
            if(now.Points.Count==0)return;
            points.Clear();foreach(var p in now.Points)points.Add(p.U());
            bool same=shown.Count==now.Ends.Count;
            for(int i=0;same && i<shown.Count;i++)same=shown[i]==now.Ends[i];
            if(!same)
            {
                const int round=Minnow.Heron.HeronNets.Sides;
                shown.Clear();shown.AddRange(now.Ends);faces.Clear();
                int first=0;                  // First corner of this tube.
                foreach(int rings in now.Ends)
                {
                    for(int n=0;n<rings-1;n++)for(int k=0;k<round;k++)
                    {
                        int a=first+n*round+k,b=first+n*round+(k+1)%round; // Two neighbours in one ring. The same two in the next ring are round farther on.
                        faces.Add(a);faces.Add(b);faces.Add(a+round);
                        faces.Add(b);faces.Add(b+round);faces.Add(a+round);
                    }
                    first+=rings*round;
                }
                cloth.Clear();
            }
            cloth.SetVertices(points);
            if(!same)cloth.SetTriangles(faces,0,false);
            cloth.RecalculateNormals();cloth.RecalculateBounds();
        }
        // Draws only the first rings of the one tube that Show was given. rings: how many.
        public void Cut(int rings)
        {
            owner.SetActive(rings>1);
            const int round=Minnow.Heron.HeronNets.Sides;
            int ends=Mathf.Min(rings*round,points.Count); // Corners of those rings.
            if(rings>1)cloth.SetSubMesh(0,new UnityEngine.Rendering.SubMeshDescriptor(0,(ends-round)*6){bounds=cloth.bounds,vertexCount=ends},UnityEngine.Rendering.MeshUpdateFlags.DontRecalculateBounds); // As in StrandMesh.Cut.
        }
        public void Dispose()=>Object.Destroy(cloth);
    }
}
