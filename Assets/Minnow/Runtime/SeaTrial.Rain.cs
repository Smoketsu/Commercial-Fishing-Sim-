using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        public MeshFilter streaks;
        const int Drops=840;
        Mesh rainMesh;
        readonly Vector3[] vertices=new Vector3[Drops*3];
        readonly Vector3[] seeds=new Vector3[Drops];

        // One dynamic mesh. Wrap a deterministic world-space field around the eye
        // so the spray follows the incoming wind even when the player turns.
        // amount: 0 to 1. direction: way the wind blows, -1 or 1. cabin: the camera is indoors. snow: slow flakes instead of streaks.
        void Rain(float amount,int direction,bool cabin=false,bool snow=false)
        {
            bool active=amount>.1f;
            if(streaks.gameObject.activeSelf!=active) streaks.gameObject.SetActive(active);
            if(!active) return;
            if(!rainMesh)
            {
                var random=new System.Random(715);
                var indices=new int[vertices.Length];
                for(int i=0;i<indices.Length;i++) indices[i]=i;
                for(int i=0;i<Drops;i++)
                    seeds[i]=new Vector3((float)random.NextDouble()*16,(float)random.NextDouble()*16,
                        (float)random.NextDouble()*16);
                rainMesh=new Mesh{name="Squall"};
                rainMesh.MarkDynamic();
                rainMesh.vertices=vertices;
                rainMesh.triangles=indices;
                rainMesh.bounds=new Bounds(Vector3.zero,Vector3.one*18);
                streaks.sharedMesh=rainMesh;
            }
            var eye=eyes.transform;
            var anchor=streaks.transform.position=eye.position;
            var travel=snow?new Vector3(direction*.022f,-.014f,.004f):new Vector3(direction*.14f,-.32f,.014f); // One streak, metres.
            float pace=snow?90:32;    // Streak lengths fallen each second.
            float time=Time.time;
            int count=(int)(amount*Drops);
            var edge=Vector3.Cross(eye.forward,travel).normalized*(snow?.012f:.008f);
            for(int i=0;i<Drops;i++)
            {
                int j=3*i;
                var p=seeds[i]+travel*(time*(pace+i%9))-anchor;
                p=new Vector3(Mathf.Repeat(p.x+8,16)-8,Mathf.Repeat(p.y+8,16)-8,Mathf.Repeat(p.z+8,16)-8);
                if(i>=count || Vector3.Dot(p,eye.forward)<.8f || anchor.y+p.y<0)
                {
                    vertices[j]=vertices[j+1]=vertices[j+2]=Vector3.zero;
                    continue;
                }
                // In the wheelhouse, keep the exterior streaks visible through
                // the windows. Reject the whole segment inside the cabin.
                if(cabin)
                {
                    var q=display.Hull.Local((anchor+p).N());
                    if(Mathf.Abs(q.X)<1.84f && q.Z>.55f && q.Z<4.87f)
                    {
                        vertices[j]=vertices[j+1]=vertices[j+2]=Vector3.zero;
                        continue;
                    }
                }
                vertices[j]=p-edge;
                vertices[j+1]=p+edge;
                vertices[j+2]=p+travel;
            }
            rainMesh.vertices=vertices;
            rainMesh.RecalculateNormals();
        }
    }
}
