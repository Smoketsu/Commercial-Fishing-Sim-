using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Minnow.Marine.Hauler;

namespace Minnow.Marine
{
    public enum Method { Rod, Net, Longline }
    public enum Fate { Reserved, Gear, Table, Iced, Sold, Bait, Lost, Released, Consigned }
    public readonly struct Specimen
    {
        public readonly StockKind Kind;
        public readonly int Group,Index,Millimetres,Grams,Percentile;
        public float Length=>Millimetres*.001f;
        public bool Heavy=>Kind==StockKind.Halibut || Grams>8000;
        public bool Trophy(int cutoff=9900)=>Percentile>=cutoff;
        public static int Typical(StockKind k)=>k switch {
            StockKind.Mackerel=>340,StockKind.Pollock=>510,StockKind.Herring=>222,
            StockKind.Cod=>660,StockKind.Halibut=>1070,_=>throw new ArgumentException()};
        public Specimen(StockKind k,int seed,int group,int index)
        {
            Kind=k;Group=group;Index=index;
            uint x=unchecked((uint)(seed*73856093^group*19349663^index*83492791^(int)k*317));
            unchecked{x^=x>>16;x*=0x7feb352d;x^=x>>15;x*=0x846ca68b;x^=x>>16;}
            Percentile=(int)(x%10000);
            var (lo,hi,mass)=k switch {
                StockKind.Mackerel=>(220,550,410),StockKind.Herring=>(155,330,110),
                StockKind.Pollock=>(320,820,1100),StockKind.Cod=>(410,1040,3050),
                StockKind.Halibut=>(720,1790,13300),_=>throw new ArgumentException()};
            int mid=Typical(k);
            float u=Percentile/5000f-1;
            Millimetres=(int)Round(mid+(u<0?mid-lo:hi-mid)*u*(.62f+.38f*Pow(Abs(u),5)));
            Grams=(int)Round(mass*Pow((float)Millimetres/mid,3)*(.94f+.12f*(x>>16)/65535f));
        }
    }
    public static class Signature
    {
        public static (float Side,float Newtons) Lead(Species k,int tick,bool snag,bool cross)
        {
            if(snag)return (0,0);
            if(cross)return (.04f,310);
            float t=tick*.02f;
            if(k==Species.Cod){
                float knock=Pow(Max(0,Sin(t*3.5f)),3);
                return (knock*.54f*Sin(t*25),210+knock*(430+195*Sin(t*25)));
            }
            if(k!=Species.Halibut)return default;
            float bank=Sin(t*1.46f);
            return (Cos(t*1.46f)*.78f,115+1150*bank*bank);
        }

        // The sounder, gear and shoal all sample the same locations.
        public static FishSample Habitat(Population.School s,FishSample original,int tick)
        {
            float t=tick*.02f,i=original.Index,a=i*2.4f+t*.76f;
            V d=original.Point-s.Center;
            float z=original.Depth;
            switch(s.Species){
                case StockKind.Mackerel:
                    d.Z+=Sin(a)*.18f+Sign(Cos(i*2.4f))*s.Alarm*1.2f;break;
                case StockKind.Pollock:
                    d.X*=.83f;z+=i<s.Feeders?.3f:1.2f*Sin(a*.32f)+i%3;break;
                case StockKind.Herring:
                    d.Z*=.40f;d.X*=.96f;z=Max(.45f,z*.80f+.18f*Sin(t*3+d.X));break;
                case StockKind.Cod:
                    d.X+=.18f*Sin(a);d.Z+=.23f*Cos(a);break;
                case StockKind.Halibut:
                    d*=1.18f;d.Z+=.3f*Sin(a*.6f);break;
            }
            V point=s.Center+d;
            float bottom=Soundings.Depth(point);
            if(s.Species==StockKind.Cod)z=bottom-1.1f-.45f*Cos(a);
            if(s.Species==StockKind.Halibut)z=bottom-.22f-.75f*Pow(Max(0,Sin(.57f*a)),4);
            return new FishSample(original.Index,point,Min(bottom-.14f,Max(.28f,z)));
        }
    }
}
