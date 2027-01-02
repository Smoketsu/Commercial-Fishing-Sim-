using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        public MeshFilter streaks;
        const int Drops=1400;            // Most pieces drawn at once.
        const int Downpour=840;          // Pieces at an amount of 1, the heaviest rain.
        float rainShown,rainWay=1;       // Amount and direction of the last call of Rain.
        float blown;                     // Seconds of ordinary wind that have carried the pieces so far. Runs faster in a gale.
        Mesh rainMesh;
        readonly Vector3[] vertices=new Vector3[Drops*3];
        readonly Vector3[] seeds=new Vector3[Drops];

        // One dynamic mesh. Wrap a deterministic world-space field around the eye
        // so the spray follows the incoming wind even when the player turns.
        // amount: 0 to 1, and up to 1.6 for snow in a gale. direction: way the wind blows, -1 or 1. cabin: the camera is indoors. snow: slow flakes instead of streaks.
        void Rain(float amount,int direction,bool cabin=false,bool snow=false)
        {
            rainShown=amount;if(amount>0)rainWay=direction;
            blown+=Time.deltaTime*(snow?1+3*windy:1);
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
            var travel=snow?new Vector3(direction*.022f,-.014f,-.008f):new Vector3(direction*.14f,-.32f,.014f); // One streak, metres.
            float pace=snow?90:32;    // Streak lengths fallen each second.
            float time=Time.time;
            int count=(int)(amount*Downpour);
            var streak=snow?new Vector3(travel.x*(1+2*windy),travel.y,travel.z*(1+2*windy)):travel; // A flake in a gale is drawn as a short streak.
            var edge=Vector3.Cross(eye.forward,travel).normalized*(snow?.012f:.008f);
            for(int i=0;i<Drops;i++)
            {
                int j=3*i;
                var p=seeds[i]+new Vector3(travel.x*blown,travel.y*time,travel.z*blown)*(pace+i%9)-anchor;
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
                vertices[j+2]=p+streak;
            }
            rainMesh.vertices=vertices;
            rainMesh.RecalculateNormals();
        }
    }
}
