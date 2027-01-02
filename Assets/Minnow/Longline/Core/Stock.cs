using System;
using V=System.Numerics.Vector3;
namespace Minnow.Longline
{
    public enum Species : byte { None, Cod, Halibut }
    public struct Sample
    {
        public int Group, Index, Tick;
        public int Size;       // Size number, see FishMark.
        public Species Kind;
        public long Operation;
    }
    public interface IStock
    {
        bool Find(V point, int tick, out Sample sample);
        bool Reserve(ref Sample sample);
        bool Close(Sample sample,bool landed);
    }

    // Production bridge is opt-in. The caller maps only approved species and owns
    // the operation sequence for the current Population, across all sets.
    public sealed class GroundsBridge : IStock
    {
        readonly Population day;
        readonly Watch watch;
        readonly Func<StockKind,Species> identify;
        readonly Func<long> next;
        readonly FishSample[] fish=new FishSample[32];
        public GroundsBridge(Watch host,Func<StockKind,Species> identify,Func<long> next)
        {
            watch=host;day=host.Grounds??throw new InvalidOperationException("Depart first");
            this.identify=identify;this.next=next;
        }
        public bool Find(V point,int tick,out Sample result)
        {
            result=default;
            if(watch.Grounds!=day || tick!=day.Tick)return false;
            float best=9;
            for(int group=1;group<day.Groups.Length;group++)
            {
                var kind=identify(day.Groups[group].Species);
                if(kind==Species.None || !NetHaul.Near(day.Groups[group],point,3))continue; // 3: metres a hook draws fish from, the root of best.
                int count=day.Query(group,tick,fish,out _);
                for(int i=0;i<count;i++)
                {
                    var p=fish[i].Point;p.Y=-fish[i].Depth;
                    float d=V.DistanceSquared(point,p);
                    if(Math.Abs(point.Y-p.Y)>1.2f || d>=best)continue;
                    best=d;
                    result=new Sample{Group=group,Index=fish[i].Index,Size=day.Groups[group].Size(fish[i].Index),Tick=tick,Kind=kind};
                }
            }
            return result.Kind!=Species.None;
        }
        public bool Reserve(ref Sample s)
        {
            if(day!=watch.Grounds || s.Tick!=day.Tick || s.Kind==0 || s.Index<0 || s.Index>31 ||
               s.Group<=0 || s.Group>=day.Groups.Length || identify(day.Groups[s.Group].Species)!=s.Kind)return false;
            s.Operation=next();
            return s.Operation>0 && s.Operation<(1L<<48) && day.Reserve(s.Operation,s.Group,s.Tick,1u<<s.Index,1)!=0;
        }
        public bool Close(Sample s,bool landed)=>day.Close(s.Operation,landed)==1;
    }

    public sealed class PracticeBank : IStock
    {
        readonly long[] claims=new long[64];
        long serial;
        public int Held, Captures, Releases;
        public bool Find(V point,int tick,out Sample s)
        {
            s=default;float best=16;
            for(int i=0;i<claims.Length;i++)
            {
                if(claims[i]!=0)continue;
                float x=2.8f*MathF.Sin(i*87+tick*.00085f);
                var p=new V(x,0,2*i+1.8f*MathF.Cos(i+tick*.0006f));
                p.Y=-Set.Depth(p)+.45f;
                float d=V.DistanceSquared(point,p);
                if(Math.Abs(point.Y-p.Y)>1.4f || d>=best)continue;
                best=d;s=new Sample{Index=i,Group=1,Size=FishMark.Roll(1,i),Tick=tick,Kind=i%3==0?Species.Halibut:Species.Cod};
            }
            return s.Kind!=0;
        }
        public bool Reserve(ref Sample s)
        {
            if(s.Index<0||s.Index>=claims.Length||claims[s.Index]!=0)return false;
            claims[s.Index]=s.Operation=++serial;Held++;return true;
        }
        public bool Close(Sample s,bool landed)
        {
            if(s.Operation<=0||claims[s.Index]!=s.Operation)return false;
            claims[s.Index]=landed?-1:0;Held--;
            if(landed)Captures++;else Releases++;
            return true;
        }
    }
}
