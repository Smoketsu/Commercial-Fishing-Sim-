using UnityEngine;
using System.Collections.Generic;
using V=UnityEngine.Vector3;

namespace Minnow.Heron
{
    // One dynamic mesh per crew member. Role colors match the portable replay.
    // The pose is cosmetic. Only authoritative feet, aim and inventory affect play.
    sealed class HeronSuit
    {
        static readonly int[] Swatch={
            0x345577,0xeac035,0xe76a32,0xb83429,0x248e8b,0x528bcc,
            0xce8861,0x9c5e38,0xe4ac83,0x8f5938,0xbd7e4f,0xc9936a,
            0x152833,0x1c2529,0xecf5d4
        };
        const int Navy=12,Boot=13,Tape=14,Sides=10;
        static readonly float[] Radius={.1f,.8f,1,1,.8f,.1f},Height={-.5f,-.43f,-.3f,.3f,.43f,.5f};
        readonly V[] ring=new V[Sides];
        readonly List<V> vertices=new List<V>(2200),normals=new List<V>(2200);
        readonly List<Vector2> uv=new List<Vector2>(2200);
        readonly List<int> indices=new List<int>(10000);
        readonly Mesh mesh;
        bool built;
        int tick=-1;
        V last;
        float speed;
        public static void Reserve(Color32[] palette)
        {
            for(int i=0;i<Swatch.Length;i++){
                int rgb=Swatch[i];
                palette[65280+i]=new Color32((byte)(rgb>>16),(byte)(rgb>>8),(byte)rgb,255);
            }
        }
        public HeronSuit(Mesh output)
        {
            mesh=output;mesh.MarkDynamic();
            for(int i=0;i<Sides;i++){
                float a=2*Mathf.PI*i/Sides;
                ring[i]=new V(Mathf.Cos(a),0,Mathf.Sin(a));
            }
        }
        void Segment(V a,V b,float width,float depth,int color)
        {
            V d=b-a,axis=d.normalized;
            V right=V.Cross(axis,Mathf.Abs(axis.z)>.97f?V.up:V.forward).normalized;
            V forward=V.Cross(right,axis),center=(a+b)*.5f;
            for(int y=0;y<Height.Length;y++){
                int row=vertices.Count;
                for(int k=0;k<Sides;k++){
                    var unit=ring[k];
                    var spoke=right*(unit.x*width)+forward*(unit.z*depth);
                    vertices.Add(center+Height[y]*d+Radius[y]*spoke);
                    float slope=y==0?-6:y==1?-.8f:y==4?.8f:y==5?6:0;
                    normals.Add((right*unit.x+forward*unit.z+axis*slope).normalized);
                    uv.Add(new Vector2((color+.5f)/256,255.5f/256));
                    if(built||y==0)continue;
                    int i=row+k,j=row+(k+1)%Sides;
                    indices.Add(i-Sides);indices.Add(i);indices.Add(j);
                    indices.Add(i-Sides);indices.Add(j);indices.Add(j-Sides);
                }
            }
        }
        void Round(V p,float x,float y,float z,int color)=>Segment(p-V.up*y,p+V.up*y,x,z,color);
        public void Draw(HeronWatch w,int i)
        {
            if(w.Tick==tick)return;
            var h=w.Crew[i];
            V p=new V(h.Pos.X,h.Pos.Y,h.Pos.Z);
            float dt=(w.Tick-tick)*HeronWatch.Dt;
            float distance=V.Distance(last,p);
            speed=dt>.25f||tick<0||distance>1?0:Mathf.MoveTowards(speed,Mathf.Clamp01(distance/Mathf.Max(.001f,dt*1.5f)),dt*10);
            last=p;tick=w.Tick;
            float t=w.Time,phase=t*9.3f+1.8f*i;
            float bob=.026f*speed*Mathf.Abs(Mathf.Sin(phase))+.008f*Mathf.Sin(t*3+i);
            var job=w.Context(i);
            bool work=h.Box||w.Pilot==i||job==Job.Chart||job==Job.Wind||job==Job.Net&&w.NetTime>0
                ||job==Job.Sort&&w.Raw>0||job==Job.Cut&&w.Sorted>0||job==Job.Pack&&w.Cut>0
                ||job==Job.Take||job==Job.Gate||job==Job.Release;
            float lean=work?.068f:.01f;
            vertices.Clear();normals.Clear();uv.Clear();
            Segment(new V(0,.75f+bob,0),new V(0,1.47f+bob,lean),.237f,.169f,i);
            Round(new V(0,.91f+bob,.003f),.239f,.053f,.176f,Navy);
            Round(new V(0,1.44f+bob,lean),.182f,.085f,.167f,i);
            Round(new V(0,1.573f+bob,lean+.024f),.119f,.155f,.129f,6+i);
            Round(new V(0,1.56f+bob,lean+.147f),.029f,.035f,.029f,6+i);
            Round(new V(0,1.691f+bob,lean),.134f,.092f,.144f,i==0?Tape:i);
            Round(new V(0,1.644f+bob,lean+.032f),.152f,.018f,.179f,i==0?Navy:i);
            for(int side=-1;side<=1;side+=2){
                float x=side*.117f;
                Round(new V(x,1.23f+bob,lean),.119f,.23f,.179f,Navy);
                Round(new V(x,1.31f+bob,lean),.122f,.034f,.189f,Tape);
                Round(new V(x,1.065f+bob,lean),.12f,.045f,.184f,i);
                Round(new V(side*.05f,1.592f+bob,lean+.142f),.012f,.009f,.012f,Navy);
                float z=side*Mathf.Sin(phase)*speed*.265f;
                float lift=Mathf.Max(0,side*Mathf.Cos(phase))*speed*.115f;
                V knee=new V(x,.503f+lift*.5f,.048f+z*.56f+lift);
                Segment(new V(x,.94f+bob,0),knee,.118f,.117f,i);
                Segment(knee,new V(x,.115f+lift,z),.094f,.093f,Navy);
                Round(new V(x,.087f+lift,z+.041f),.097f,.084f,.167f,Boot);
                Round(new V(x,.262f+lift,z*.84f),.097f,.034f,.102f,Tape);
                V shoulder=new V(side*.217f,1.368f+bob,lean);
                float pulse=Mathf.Sin(t*7+side*1.3f);
                V hand=h.Box?new V(side*.275f,1.067f,.598f):work?
                    new V(side*(.192f+.023f*pulse),1.12f+.065f*pulse+(w.Pilot==i?.12f:0),.505f+.06f*Mathf.Cos(t*6+side)):
                    new V(side*.296f,.816f+bob,-z+.11f);
                V elbow=(shoulder+hand)*.5f+new V(side*.085f,-.107f,-.117f);
                Segment(shoulder,elbow,.089f,.088f,i);Segment(elbow,hand,.084f,.08f,i);
                Segment(V.Lerp(shoulder,elbow,.62f),V.Lerp(shoulder,elbow,.78f),.096f,.096f,Tape);
                Round(hand,.068f,.082f,.088f,Navy);
            }
            mesh.SetVertices(vertices);mesh.SetNormals(normals);mesh.SetUVs(0,uv);
            if(!built){mesh.SetTriangles(indices,0);built=true;}
            mesh.RecalculateBounds();
        }
    }
}
