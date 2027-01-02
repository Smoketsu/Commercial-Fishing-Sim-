using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The wind's spray off the sea, Core/SeaSpray.cs.
    public static partial class Scenarios
    {
        static void SpindriftGrowsOffshore()
        {
            try
            {
                foreach(var region in Region.All)
                {
                    Region.Use(region.Id);
                    if(Banks.All.Length==0)continue; // Noio Bay lists none.
                    Check(SeaSpray.Open(Harbor.Berth)<.05f,region.Name+" has spray at the pier: "+SeaSpray.Open(Harbor.Berth));
                    float least=1,most=0; // Openness of the most sheltered and the most open fishing ground.
                    string list="";
                    foreach(var bank in Banks.All)
                    {
                        float open=SeaSpray.Open(bank.Point);
                        least=MathF.Min(least,open);most=MathF.Max(most,open);list+=$"  {bank.Name} {open:F2}";
                    }
                    Console.WriteLine($"  {region.Name}:{list}");
                    Check(most>.6f && least<most-.3f,$"{region.Name} is as open everywhere: {least:F2} to {most:F2}");
                }
            }
            finally{Region.Use(RegionId.GullInlet);}
            Check(SeaSpray.Strength(0,0,true)==0,"no spray in shelter on a calm day");
            Check(SeaSpray.Strength(1,0,false)>.3f && SeaSpray.Strength(1,0,true)>SeaSpray.Strength(1,0,false),"open water has spray, and freezing open water more");
            Check(SeaSpray.Strength(1,1,false)==1 && SeaSpray.Strength(0,1,false)<.4f,"a storm far out is the worst, and land takes most of it away");
        }
        static void SpindriftFlies()
        {
            var spray=new SeaSpray();V eye=new V(300,2,-50),way=V.Normalize(new V(1,0,2)); // Camera, and way of the wind.
            void Run(float seconds,float amount,ISea water){for(float t=0;t<seconds;t+=.02f)spray.Step(.02f,eye,way,amount,water);}
            Run(5,.3f,sea);int breeze=spray.Count;
            Run(5,1,sea);int storm=spray.Count;
            Check(breeze>40 && storm>2*breeze && storm<=SeaSpray.Most,$"{breeze} puffs in a breeze, {storm} in a storm");
            for(int i=0;i<spray.Count;i++)
            {
                var p=spray.Puffs[i];
                Check(V.Dot(p.Velocity,way)>10 && p.At.Y>-1 && p.At.Y<5 && V.Distance(p.At,eye)<90,"a puff strays: "+p.At);
                Check(p.Show>=0 && p.Show<=1 && p.Size>0,"a puff can't be drawn");
            }
            Run(3,0,sea);Check(spray.Count==0,"the last puffs never fade");
            Run(1,1,new MissingStrip());
            for(int i=0;i<spray.Count;i++)Check(!float.IsNaN(spray.Puffs[i].At.Y),"a puff without a sea under it");
            spray.Clear();Check(spray.Count==0,"cleared");
        }
        static void HornAtTheWheel()
        {
            var w=new Watch{Bed=p=>24};var keys=new Command[6];
            var h=new Keelboat(V.Zero,0,0){Bottom=p=>24,Wall=false};
            w.Join(1);w.Join(2);
            keys[0].Keys=keys[1].Keys=Buttons.Work;Sail(w,h,keys);Check(!w.Horn,"nobody is at the wheel");
            w.Crew[1].Mode=Mode.Helm;w.Pilot=2;Sail(w,h,keys);Check(w.Horn,"the captain sounds it, also a guest");
            keys[1].Keys=0;Sail(w,h,keys);Check(!w.Horn,"it stops when they let go, whatever the others hold");
        }
    }
}
