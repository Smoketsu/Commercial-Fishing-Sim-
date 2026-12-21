using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Minnow.Marine.Hauler;

namespace Minnow.Marine
{
    public enum Method { Rod, Net, Longline }
    public enum Fate { Reserved, Gear, Table, Iced, Sold, Bait, Lost, Released }
    public readonly struct Specimen
    {
        public readonly StockKind Kind;
        public readonly Waters Area;
        public readonly Season Season;
        public bool Atlantic=>Regional.Atlantic(Area);
        public readonly int Group,Index,Millimetres,Grams,Percentile;
        public float Length=>Millimetres*.001f;
        public bool Heavy=>Kind==StockKind.Halibut || Grams>8000;
        public bool Trophy(int cutoff=9900)=>Percentile>=cutoff;
        public static int Typical(StockKind k)=>k switch {
            StockKind.Mackerel=>340,StockKind.Pollock=>510,StockKind.Herring=>222,
            StockKind.Cod=>660,StockKind.Halibut=>1070,_=>throw new ArgumentException()};
        public Specimen(StockKind k,int seed,int group,int index,Waters area=Waters.Unspecified,Season season=Season.Summer)
        {
            Kind=k;Group=group;Index=index;Area=area;Season=season;
            uint x=unchecked((uint)(seed*73856093^group*19349663^index*83492791^(int)k*317));
            unchecked{x^=x>>16;x*=0x7feb352d;x^=x>>15;x*=0x846ca68b;x^=x>>16;}
            Percentile=(int)(x%10000);
            var (lo,hi,mass)=k switch {
                StockKind.Mackerel=>(220,550,410),StockKind.Herring=>(155,330,110),
                StockKind.Pollock=>(320,820,1100),StockKind.Cod=>(410,1040,3050),
                StockKind.Halibut=>(720,1790,13300),_=>throw new ArgumentException()};
            int mid=Regional.Typical(k,Regional.Atlantic(area));
            float u=Percentile/5000f-1;
            Millimetres=(int)Round(mid+(u<0?mid-lo:hi-mid)*u*(.62f+.38f*Pow(Abs(u),5)));
            Grams=(int)Round(mass*Pow((float)Millimetres/Typical(k),3)*(.94f+.12f*(x>>16)/65535f));
        }
    }
    // A shallow oval observed in bed coordinates. Bottom study modes only.
    // Distance along each track determines heading even during a stationary hold.
    public static class BottomSwim
    {
        public static float Bend(StockKind kind,int j,float phase,float effort){
            float rear=Max(0,j-1);
            float degrees=kind==StockKind.Cod ? .16f+.32f*rear+.26f*rear*rear
                : .07f+.16f*rear+.14f*rear*rear;
            return degrees*effort*Sin(phase-j*(kind==StockKind.Cod?.76f:.68f));
        }
        public static Pose At(Specimen fish,float t){
            int i=fish.Index;
            bool atl=fish.Atlantic;
            bool flat=fish.Kind==StockKind.Halibut;
            float a,y,dy,beat,bank;
            if(flat){
                // Travel a quarter of the oval, rest on the bottom, repeat.
                float duration=atl?12:10;
                float leg=Floor(t/duration),u=Math.Clamp((t-duration*leg-(atl?2.3f:1.25f))/(atl?5.1f:6.25f),0,1);
                float s=u*u*(3-2*u),lift=Sin(PI*s);
                a=PI*(.25f+.5f*(leg+s));
                y=.055f*fish.Length+.001f+(atl?.11f:.165f)*lift*lift;
                // Flatfish lift nearly level, pitching only after clearing the bed.
                dy=.095f*Sin(2*PI*s)*lift*lift;
                beat=4*u*(1-u)*Min(1,6*lift)*(.2f+1.4f*(1-u)*(1-u));
                bank=2*lift*lift*Cos(a);
            }else{
                float tempo=1.18f+.13f*i,cycle=t*tempo+2.3f*i;
                float rate=(atl?.178f:.216f)-.023f*i;
                a=.67f+i*.43f+rate*(t+(atl?.82f:.39f)*Sin(cycle)/tempo);
                y=.24f+.275f*i+.052f*Cos(3*a+i);
                dy=-.156f*Sin(3*a+i);
                beat=atl?.47f+.43f*Cos(cycle+.5f):.55f+.31f*Cos(cycle+.5f);
                bank=3.4f*Cos(a);
            }
            float rx=flat?1.36f:1.49f,rz=flat?.72f:.61f;
            V point=new V(rx*Cos(a),y,rz*Sin(a)+(flat?0:.59f*(i-1)));
            V tangent=new V(-rx*Sin(a),dy,rz*Cos(a));
            return new Pose{Kind=fish.Kind,Length=fish.Length,P=point,Forward=V.Normalize(tangent),Beat=beat,Bank=bank};
        }
    }

    public static class Signature
    {
        public static (float Side,float Newtons) Lead(Species k,int tick,bool snag,bool cross,bool atlantic=false)
        {
            if(snag)return (0,0);
            if(cross)return (.04f,310);
            float t=tick*.02f;
            if(k==Species.Cod){
                if(atlantic){
                    float thump=Pow(Max(0,Sin(t*2.58f)),4);
                    return (.37f*thump*Sin(t*17),238+thump*(505+130*Sin(t*17)));
                }
                float knock=Pow(Max(0,Sin(t*3.5f)),3);
                return (knock*.54f*Sin(t*25),210+knock*(430+195*Sin(t*25)));
            }
            if(k!=Species.Halibut)return default;
            if(atlantic){
                float hold=Pow(Max(0,Sin(t*1.24f)),2);
                return (.56f*Sin(t*.94f),390+870*hold);
            }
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
