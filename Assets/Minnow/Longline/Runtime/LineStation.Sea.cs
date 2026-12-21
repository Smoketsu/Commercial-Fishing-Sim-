using UnityEngine;
using U=UnityEngine.Vector3;
using V=System.Numerics.Vector3;
namespace Minnow.Longline
{
    public sealed partial class LineStation
    {
        const int Grid=65;
        Mesh waves,bottom;
        readonly U[] surface=new U[Grid*Grid],floor=new U[Grid*Grid];
        readonly Transform[] motes=new Transform[54],spray=new Transform[18];
        readonly SoundSea sampler=new SoundSea();
        Transform bed;
        int lastSurface=-1;
        void MakeSea()
        {
            int[] indices=new int[(Grid-1)*(Grid-1)*6];int k=0;
            var uv=new Vector2[Grid*Grid];
            for(int i=0;i<surface.Length;i++)
            {
                int x=i%Grid,z=i/Grid;
                var v=new U(x-32,0,z-32);surface[i]=floor[i]=v;
                uv[i]=new Vector2(x*.28f,z*.28f);
                if(x>=Grid-1||z>=Grid-1)continue;
                indices[k++]=i;indices[k++]=i+Grid;indices[k++]=i+1;
                indices[k++]=i+1;indices[k++]=i+Grid;indices[k++]=i+Grid+1;
            }
            Mesh Build(string label)
            {
                var m=new Mesh{name=label};m.MarkDynamic();m.vertices=surface;m.uv=uv;
                m.triangles=indices;m.RecalculateNormals();return m;
            }
            SeaTile.localScale=U.one;
            SeaTile.GetComponent<MeshFilter>().sharedMesh=waves=Build("Sampled sea");
            bed=Group(null,"Needle Sound depth break");bed.gameObject.AddComponent<MeshFilter>().sharedMesh=bottom=Build("Bottom");
            bed.gameObject.AddComponent<MeshRenderer>().sharedMaterial=Green;
            for(int i=0;i<motes.Length;i++)motes[i]=Ball(bed,U.zero,U.one*.014f,Metal);
            for(int i=0;i<spray.Length;i++)spray[i]=Ball(null,U.zero,new U(.014f,.033f,.014f),Light);
        }
        void Surface(float t,U guide)
        {
            SeaTile.gameObject.SetActive(!under);bed.gameObject.SetActive(under);
            if(S.Tick!=lastSurface)
            {
                sampler.Time=t;lastSurface=S.Tick;
                U center=under?Eyes.transform.position:DeckRoot.position;
                center.x=Mathf.Round(center.x);center.z=Mathf.Round(center.z);center.y=0;
                for(int i=0;i<surface.Length;i++)
                {
                    float Offset(float x)=>x*(1+Mathf.Pow(Mathf.Abs(x)/32,5)*5);
                    var p=new V(center.x+Offset(i%Grid-32),0,center.z+Offset(i/Grid-32));
                    surface[i]=new U(p.X,sampler.Height(p),p.Z);
                    floor[i]=new U(p.X,view.Mode==Drill.Seabed?-BottomWatch.Depth:-Set.Depth(p),p.Z);
                }
                waves.vertices=surface;waves.RecalculateNormals();waves.RecalculateBounds();
                if(under){bottom.vertices=floor;bottom.RecalculateNormals();bottom.RecalculateBounds();}
            }
            if(under)for(int i=0;i<motes.Length;i++)
                motes[i].position=Eyes.transform.position+new U(Mathf.Repeat(i*3.7f+t*.16f,6)-3,
                    Mathf.Repeat(i*1.37f+t*.08f,3)-1.5f,Mathf.Sin(i*19)*3);
            for(int i=0;i<spray.Length;i++)
            {
                float u=Mathf.Repeat(t*2.4f+i*.147f,1);
                float age=(S.Tick-S.PhaseTick)*Set.Dt;
                bool hit=S.PhysicalDeployment&&age<.58f&&(S.Phase==EndPhase.FloatA||S.Phase==EndPhase.Complete);
                spray[i].gameObject.SetActive(hit||S.Stage==Stage.Haul&&S.Feed>.02f);
                if(hit)
                {
                    var center=U3(S.Phase==EndPhase.FloatA?S.A:S.B);
                    float a=i*2.4f;
                    spray[i].position=center+new U(Mathf.Cos(a)*age,(2.4f+.44f*Mathf.Sin(i))*age-4.9f*age*age,Mathf.Sin(a)*age);
                    continue;
                }
                spray[i].position=guide+new U(Mathf.Sin(i*11)*u*.22f,-1.74f*u*u,Mathf.Cos(i*16)*u*.23f);
            }
        }
    }
}
