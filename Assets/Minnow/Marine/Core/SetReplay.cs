using Minnow.Marine.Seine;
using V=System.Numerics.Vector3;
using System;
namespace Minnow.Marine
{
    // Prescribed approach from the 1.1 bench. All three cases start on the same samples.
    public sealed class SetReplay
    {
        public readonly Voyage Trip;
        public readonly Seine.Swimmer[] School;
        public Net Curtain;
        public long Wet{get;private set;}
        public bool Done{get;private set;}
        readonly V[] aim;
        readonly int start;
        public SetReplay(Voyage v,int mode)
        {
            Trip=v;start=v.Tick;
            var samples=new FishSample[32];
            int n=v.Sea.Query(2,start,samples,out var school);
            n=Math.Min(12,n);
            School=new Seine.Swimmer[n];aim=new V[n];
            for(int i=0;i<n;i++){
                var f=samples[i];var p=f.Point-school.Center+new V(10.25f,-f.Depth,-.48f);
                School[i]=new Seine.Swimmer{Id=f.Index,P=p,Level=p.Y,Velocity=new V(1.25f,0,0),Closest=17};
            }
            Curtain=new Net(0,mode==2?.18f:1.4f,4,mode==1?9:mode==2?3:2);
        }
        public void Step()
        {
            if(Done)return;
            Trip.Advance();var prev=Curtain;
            var g=Curtain=new Net((Trip.Tick-start)/50f,prev.Sink,prev.Wait,prev.Shoot);
            for(int i=0;i<School.Length;i++){
                var f=School[i];V p=f.P,h=f.Velocity,repel=default;int near=1;
                foreach(var other in School){
                    if(other==f||other.Route!=f.Route)continue;
                    V d=f.P-other.P;float len=d.Length();if(len>3.5f)continue;
                    p+=other.P;h+=other.Velocity;near++;
                    if(len<.59f)repel+=d/Math.Max(.01f,len)*(.59f-len)*3;
                }
                aim[i]=f.Aim(prev,p/near,h/near,repel,Regional.Atlantic(Trip.Area));
            }
            for(int i=0;i<School.Length;i++)School[i].Step(prev,g,aim[i],.02f);
            if(g.Foot>0)return;
            uint mask=0;
            foreach(var f in School)if(f.Route==Route.Inside)mask|=1u<<f.Id;
            Wet=Trip.Claim(Method.Net,2,mask,Trip.Tick);
            if(Wet>0)Trip.Resolve(Wet,true);
            Done=true;
        }
    }
}
