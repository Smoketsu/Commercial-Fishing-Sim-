using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Marine
{
    // Unspecified keeps the original five-species regression deck. The Pacific coast
    // station is a reference for chub mackerel, never an Alaskan fishing ground.
    public enum Waters:byte { Unspecified, GullInlet, BellBank, NeedleSound, IceStrait, WhiteShelf, PacificCoast }
    public enum Season:byte { Summer, Winter }
    public static class Regional
    {
        public const float HerringRoll=36;
        public static bool Atlantic(Waters w)=>w==Waters.GullInlet||w==Waters.BellBank||w==Waters.NeedleSound;
        public static string Place(Waters w)=>w switch {
            Waters.GullInlet=>"Gull Inlet",Waters.BellBank=>"Bell Bank",Waters.NeedleSound=>"Needle Sound",
            Waters.IceStrait=>"Ice Strait",Waters.WhiteShelf=>"White Shelf",Waters.PacificCoast=>"Pacific coast study",_=>"Legacy trial"};
        public static string Name(Waters w,StockKind k)=>(Atlantic(w)?"Atlantic ":k==StockKind.Pollock?"Alaska ":"Pacific ")+k.ToString().ToLowerInvariant();
        public static bool Has(Waters w,StockKind k)=>w switch {
            Waters.GullInlet=>k==StockKind.Mackerel||k==StockKind.Pollock,
            Waters.BellBank=>k==StockKind.Herring,
            Waters.NeedleSound=>k==StockKind.Cod||k==StockKind.Halibut,
            Waters.IceStrait=>k==StockKind.Herring||k==StockKind.Pollock||k==StockKind.Cod||k==StockKind.Halibut,
            Waters.WhiteShelf=>k==StockKind.Cod||k==StockKind.Halibut||k==StockKind.Pollock,
            Waters.PacificCoast=>k==StockKind.Mackerel,
            Waters.Unspecified=>true,_=>false};
        public static bool Allows(Waters w,int mode)=>mode switch {
            >=0 and <=4=>Has(w,(StockKind)(mode+1)),
            5=>Has(w,StockKind.Mackerel)||Has(w,StockKind.Pollock),
            7 or 8 or 9=>Has(w,StockKind.Herring),
            10=>Has(w,StockKind.Cod)&&Has(w,StockKind.Halibut),
            _=>w==Waters.Unspecified};
        public static int Typical(StockKind k,bool atlantic)=>!atlantic?Specimen.Typical(k):k switch {
            StockKind.Mackerel=>370,StockKind.Herring=>260,StockKind.Pollock=>610,StockKind.Cod=>720,StockKind.Halibut=>1155,
            _=>throw new ArgumentException()};
        public static float Hertz(StockKind k,bool atlantic)=>k switch {
            StockKind.Mackerel=>atlantic?2.42f:2.7f,StockKind.Herring=>atlantic?3.08f:3.4f,
            StockKind.Pollock=>atlantic?1.52f:1.8f,StockKind.Cod=>atlantic?1.21f:1.45f,_=>atlantic?.68f:.83f};
        public static HabitatProfile Route(StockKind k,Waters area,Season season,float radius){
            bool atl=Atlantic(area),winter=season==Season.Winter;
            // Depth in metres on the compressed training chart, speed in m/s.
            var (depth,speed)=k switch {
                StockKind.Mackerel=>(atl?16:14,atl?.84f:.92f),
                StockKind.Herring=>(atl?22:14,atl?.48f:.56f),
                StockKind.Pollock=>(atl?26:31,atl?.47f:.55f),
                StockKind.Cod=>(atl?29:33,atl?.19f:.26f),
                StockKind.Halibut=>(atl?36:38,atl?.08f:.13f),
                _=>throw new ArgumentException()};
            return new HabitatProfile(k,9,58,depth+(winter?9:0),radius,winter?speed*.81f:speed);
        }
        // Seasonal habitat offsets in the compressed practice inlet. Keep a shallow
        // feeding edge for the rod and apply the same samples to sonar and gear.
        public static FishSample Habitat(Population.School s,FishSample input,int tick,Waters w,Season season){
            var f=Signature.Habitat(s,input,tick);
            if(w==Waters.Unspecified)return f;
            bool atl=Atlantic(w),winter=season==Season.Winter;
            var d=f.Point-s.Center;
            float depth=f.Depth,phase=tick*.02f+input.Index*.71f;
            switch(s.Species){
                case StockKind.Mackerel:
                    if(atl){d.Z*=.58f;d.X+=.31f*Sin(phase);depth*=.88f;}break;
                case StockKind.Herring:
                    if(atl){d.X*=1.13f;d.Z*=.70f;depth+=.31f+.14f*Sin(phase);}
                    else depth*=.89f;
                    break;
                case StockKind.Pollock:
                    if(atl){d.X*=.79f;d.Z*=.76f;depth+=input.Index<s.Feeders?-.12f:.75f*Sin(phase*.39f);}
                    break;
                case StockKind.Cod: case StockKind.Halibut:
                    if(!atl&&!winter)return f;
                    var bottomPoint=s.Center+d*(atl?.84f:1);
                    float clearance=s.Species==StockKind.Cod?.91f+.33f*Cos(.4f*phase):.16f+.4f*Pow(Max(0,Sin(phase*.24f)),4);
                    return new FishSample(input.Index,bottomPoint,Max(.3f,Soundings.Depth(bottomPoint)-clearance*(winter?.7f:1)));
            }
            if(winter){d.X*=.81f;depth+=input.Index<2?.18f:s.Species==StockKind.Herring?.95f:1.55f;}
            var p=s.Center+d;
            return new FishSample(input.Index,p,Math.Clamp(depth,.28f,Max(.28f,Soundings.Depth(p)-.14f)));
        }
        // Exercise paths relative to a stationary observation patch. Neighbouring
        // lanes share a migrating arc. The pressure wave reaches the rear last.
        public static Pose Track(Specimen fish,float time,float alarm){
            bool atl=Atlantic(fish.Area),winter=fish.Season==Season.Winter;
            float t=time*(winter?.85f:1);
            if(fish.Kind==StockKind.Cod||fish.Kind==StockKind.Halibut)return BottomSwim.At(fish,t);
            int i=fish.Index;
            bool h=fish.Kind==StockKind.Herring,m=fish.Kind==StockKind.Mackerel;
            float lane=i%4-1.5f,row=i/4-1.5f,seed=2.4f*i;
            float span=m?(atl?.58f:.41f):h?(atl?.43f:.31f):(atl?.5f:.58f);
            float level=m?(atl?.18f:.24f):h?(atl?.13f:.19f):(atl?.38f:.32f);
            float rate=m?(atl?.214f:.257f):h?(atl?.183f:.21f):(atl?.134f:.164f);
            float a=.70f+rate*t;
            float wave=t*(h?2.3f:1.75f)-lane*.59f+row*.18f;
            float scatter=alarm*(atl?.42f:.73f);
            V At(float dt){
                float b=a+rate*dt+.026f*Sin(seed+(t+dt)*1.2f),waveAt=wave+dt*(h?2.3f:1.75f);
                float x=3.05f*Cos(b)+lane*span+.038f*Sin(waveAt)+.085f*row+.04f*Sin(seed);
                float z=1.08f*Sin(b)+.28f*Sin(seed)+scatter*Sign(row);
                float y=-((m?1.2f:h?1.52f:3.4f)+(winter?.76f:0))+row*level+.036f*Sin(seed+waveAt);
                if(m){
                    if(atl)y+=.08f*Sin(waveAt);
                    else z+=.32f*Sin(waveAt*.93f);
                }else if(h){
                    if(atl)y+=.115f*Sin(waveAt);
                    else y+=.21f*Sin(waveAt*.72f+seed*.09f);
                }else{
                    float period=atl?.95f:1.55f;
                    y-=(atl?.52f:.36f)*Pow(.5f+.5f*Sin((t+dt)*period+.22f*lane),2);
                }
                return new V(x,y-1.1f*scatter,z);
            }
            // Peak lean in degrees when a herring flashes its side. Past about 40 a level camera sees the white belly.
            float roll=h?HerringRoll*Pow(Max(0,Sin(wave)),5):m?(atl?9:22)*Sin(wave):6*Cos(wave);
            return new Pose{Kind=fish.Kind,Length=fish.Length,P=At(0),Forward=V.Normalize(At(.025f)-At(-.025f)),
                Bank=roll,Beat=.68f+.21f*Cos(wave)+.46f*alarm};
        }
    }
}
