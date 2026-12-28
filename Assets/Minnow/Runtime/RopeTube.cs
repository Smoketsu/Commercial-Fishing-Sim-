using UnityEngine;

namespace Minnow
{
    /// <summary>
    /// A round, bending rope drawn through points that may move every frame. Cosmetic only.
    /// Its surface is the repeating LaidRope picture, made by Tools/Quay/rope.py.
    /// </summary>
    public sealed class RopeTube
    {
        public const float Radius=.027f;                         // Half the thickness of a mooring line, metres.
        const float Tile=.28f;                                   // Length of rope that one LaidRope picture covers, metres.
        readonly int faces;                                      // Flat faces round it.
        readonly GameObject drawn;
        readonly Mesh mesh;
        readonly float radius;                                   // Half its thickness, metres.
        readonly Vector3[] verts,normals;                        // One ring of faces+1 for each point. The last repeats the first, for the picture's edge.
        readonly Vector4[] tangents;                             // Along the rope, for the bumps.
        readonly Vector2[] uv;                                   // Along and around the picture.

        /// <summary>parent: the points are in its metres. material: LaidRope's. points: how many each Draw gets. radius: half its thickness, metres. sides: flat faces round it.</summary>
        public RopeTube(Transform parent,Material material,int points,float radius=Radius,int sides=10)
        {
            this.radius=radius;faces=sides;
            int count=points*(faces+1);
            verts=new Vector3[count];normals=new Vector3[count];tangents=new Vector4[count];uv=new Vector2[count];
            var triangles=new int[(points-1)*faces*6];
            for(int i=0,k=0;i<points-1;i++)for(int j=0;j<faces;j++)
            {
                int a=i*(faces+1)+j,b=a+faces+1;                 // The same corner of this ring and of the next.
                triangles[k++]=a;triangles[k++]=a+1;triangles[k++]=b;
                triangles[k++]=b;triangles[k++]=a+1;triangles[k++]=b+1;
            }
            mesh=new Mesh{name="Rope"};mesh.MarkDynamic();
            mesh.vertices=verts;mesh.triangles=triangles;
            drawn=new GameObject("Rope");
            drawn.transform.SetParent(parent,false);
            drawn.AddComponent<MeshFilter>().sharedMesh=mesh;
            drawn.AddComponent<MeshRenderer>().sharedMaterial=material;
        }
        public void Show(bool on){if(drawn.activeSelf!=on)drawn.SetActive(on);}
        /// <summary>Frees the mesh, which Unity keeps otherwise.</summary>
        public void Dispose(){Object.Destroy(mesh);if(drawn)Object.Destroy(drawn);}
        /// <summary>Lays it through path. paid: how far the rope has run toward the path's end since the start, metres.
        /// along: metres of rope from the first point to each. Null takes the distances between the points.
        /// thick: half the thickness at each point, metres. Null keeps the same thickness everywhere.</summary>
        public void Draw(Vector3[] path,float paid=0,float[] along=null,float[] thick=null)
        {
            float run=-Mathf.Repeat(paid,Tile);                  // Metres of rope up to this point.
            Vector3 side=default;                                // From the rope's middle to the first corner of a ring.
            for(int i=0;i<path.Length;i++)
            {
                if(i>0)run+=along==null?Vector3.Distance(path[i],path[i-1]):along[i]-along[i-1];
                var way=(path[Mathf.Min(i+1,path.Length-1)]-path[Mathf.Max(i-1,0)]).normalized; // Along the rope here.
                if(i==0)side=Mathf.Abs(way.y)<.9f?Vector3.up:Vector3.right;
                side=Vector3.ProjectOnPlane(side,way).normalized; // Carried from ring to ring, so the rope never twists.
                var other=Vector3.Cross(way,side);
                for(int j=0;j<=faces;j++)
                {
                    float a=j*2*Mathf.PI/faces;
                    int k=i*(faces+1)+j;
                    normals[k]=side*Mathf.Cos(a)+other*Mathf.Sin(a);
                    verts[k]=path[i]+normals[k]*(thick==null?radius:thick[i]);
                    tangents[k]=new Vector4(way.x,way.y,way.z,-1); // -1: the picture's up is cross(way, out), the way j counts.
                    uv[k]=new Vector2(run/Tile,(float)j/faces);
                }
            }
            mesh.vertices=verts;mesh.normals=normals;mesh.tangents=tangents;mesh.uv=uv;
            mesh.RecalculateBounds();
        }
    }
}
