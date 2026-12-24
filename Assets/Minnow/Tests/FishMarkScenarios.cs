using System;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Size and freshness of a caught fish. Guide: Docs/Fish-Size.md.
    public static partial class Scenarios
    {
        static void FishSizes()
        {
            var sizes=Enumerable.Range(0,20000).Select(i=>FishMark.ScaleOf(FishMark.Roll(i/32,i%32))).ToArray(); // Sizes of the fish of many schools.
            Check(sizes.Min()>=.5f && sizes.Max()<=1.5f && FishMark.ScaleOf(0)==.5f && FishMark.ScaleOf(FishMark.Steps)==1.5f && FishMark.ScaleOf(FishMark.Usual)==1,"half to one and a half");
            double Share(Func<float,bool> of)=>sizes.Count(of)/(double)sizes.Length;
            Check(Math.Abs(sizes.Average()-1)<.01 && Share(s=>s>.8f && s<1.2f)>.6 && Share(s=>s<.6f || s>1.4f) is >.005 and <.06,$"most near the usual size: {sizes.Average():F3} {Share(s=>s>.8f && s<1.2f):F2} {Share(s=>s<.6f || s>1.4f):F3}");
            Check(NetHaul.Weigh(MarketFish.Mackerel,3,4)==FishMark.Grams(380,FishMark.Roll(3,4)) && FishMark.Grams(1000,FishMark.Steps)==3375,"a longer fish is heavier");
            for(int size=0;size<=FishMark.Steps;size++)for(int grade=0;grade<3;grade++)
            {
                var m=new FishMark(new FishMark(size,grade).Bits);
                Check(m.Size==size && m.Grade==grade && m.Bits!=255,"one byte holds both");
            }
        }
        static void FishFreshness()
        {
            // The words agree with what the buyer pays, on both sides of every limit.
            foreach(int age in new[]{0,11999,12000,23999,24000,60000})
            {
                var item=new CargoItem(1,0,1,1,MarketFish.Mackerel,100,380,Custody.Table);
                int grade=FishMark.GradeAt(100,-1,100+age);
                Check(item.Cents(100+age)==item.Fresh*FishMark.Percent(grade)/100 && FishMark.Percent(grade)==(age>=24000?50:age>=12000?80:100),"pay at "+age);
            }
            Check(FishMark.GradeAt(-1,-1,50000)==0 && FishMark.GradeAt(100,200,50000)==0,"in the water or on ice it stays fresh");
            Check(new FishMark(FishMark.Usual,0).Label(MarketFish.Mackerel)=="Mackerel · 36 cm · Fresh" && new FishMark(FishMark.Steps,1).Label(MarketFish.Cod)=="Large cod · 108 cm · Fading, pays 80%" &&
                new FishMark(0,2).Label(MarketFish.Herring)=="Small herring · 13 cm · Stale, pays 50%","words over a fish");
            Check(FishMark.Label(MarketFish.Herring,new[]{new FishMark(0,0),new FishMark(FishMark.Steps,1)})=="2 herring · 13 to 39 cm · Fading, pays 80%","words over an armful");
        }
        // Each fish in the tub keeps its size, and icing stops its grade but not its price.
        static void FishTub()
        {
            var hold=new CatchHold{Clock=30000};
            hold.Land(30000-24000,false,0);hold.Land(30000-12000,true,FishMark.Steps);hold.Land(29000,false,40);
            void Same(string when)=>Check(Enumerable.Range(0,3).Select(i=>(hold.Mark(i).Size,hold.Mark(i).Grade)).SequenceEqual(new[]{(0,2),(FishMark.Steps,1),(40,0)}) && hold.CurrentCents==1250+2000+2500,when);
            Same("in the tub");
            hold.Freeze();hold.Clock+=60000;Same("on ice");
            hold.Latch();hold.Land();
            Check(hold.StoredCents==5750 && hold.Mark(0).Size==FishMark.Usual && hold.Mark(0).Grade==0,"the next box starts clean");
        }
        // Red and olive cod in the Atlantic, more red ones among the small, and one grey kind in Alaska.
        static void FishColours()
        {
            var fish=Enumerable.Range(0,20000).Select(i=>new FishMark(FishMark.Roll(i/32,i%32),0)).ToArray(); // Fish of many schools.
            bool Red(FishMark m)=>m.Tint(MarketFish.Cod,RegionId.GullInlet)!=V.One;
            double Share(bool small)=>fish.Where(m=>m.Size<FishMark.Usual==small).Average(m=>Red(m)?1.0:0);
            Check(fish.Average(m=>Red(m)?1.0:0) is >.25 and <.4 && Share(true)>Share(false)+.1,$"red cod: {Share(true):F2} of the small, {Share(false):F2} of the large");
            Check(fish.Select(m=>m.Tint(MarketFish.Cod,RegionId.IceStrait)).Distinct().Count()==1 && fish.All(m=>m.Tint(MarketFish.Mackerel,RegionId.GullInlet)==V.One),"one kind in Alaska, and mackerel as painted");
            var shades=fish.Select(m=>m.Tint(MarketFish.Halibut,RegionId.GullInlet).X).ToArray(); // Brightness of each halibut.
            Check(shades.Min()>=.6f && shades.Max()<=1.35f && shades.Distinct().Count()>40,"halibut from dark to pale");
        }
        // Looking at a fish finds it, and nothing out of reach or behind.
        static void FishLook()
        {
            V eye=new V(0,1.6f,0),nose=new V(-.2f,1.6f,2),tail=new V(.2f,1.6f,2);
            Check(FishMark.Miss(eye,V.UnitZ,nose,tail,3)<.001f && FishMark.Miss(eye,-V.UnitZ,nose,tail,3)<0 && FishMark.Miss(eye,V.UnitZ,nose,tail,1.5f)<0 &&
                Math.Abs(FishMark.Miss(eye,V.UnitZ,nose+V.UnitY,tail+V.UnitY,3)-1)<.001f,"aim");
        }
    }
}
