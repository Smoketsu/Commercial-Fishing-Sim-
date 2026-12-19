using Minnow;
using System;
using V=System.Numerics.Vector3;

static class DeckBench
{
    public static void Run()
    {
        // Free centres of a 700 mm box, sampled every 10 mm on the aft work deck.
        // The large candidate moves its aft boundary and rails, keeps equipment sizes.
        foreach(int plan in new[]{0,1,2})
        {
            float extra=plan==2 ? .23f:0, extension=plan==2 ? .44f:0;
            V tote=plan==0 ? new V(1.46f,0,-1.16f):Tote.Home;
            int clear=0;
            for(int iz=-540-(int)MathF.Round(extension*100);iz<84;iz++)
            for(int ix=-220-(int)MathF.Round(extra*100);ix<220+(int)MathF.Round(extra*100);ix++)
            {
                float x=(ix+.5f)*.01f,z=(iz+.5f)*.01f;
                bool Near(float cx,float cz,float half,float depth)=>
                    Math.Abs(x-cx)<half+.35f && Math.Abs(z-cz)<depth+.35f;
                if(Math.Abs(x)>1.85f+extra || z< -5.05f-extension || z>.49f ||
                    Near(IceStation.X,IceStation.Z,.425f,.625f) ||
                    Near(tote.X,tote.Z,.28f,.28f) ||
                    Near(.41f,-5.46f-extension,.04f,.25f) || Near(-.41f,-5.46f-extension,.04f,.25f))
                    continue;
                clear++;
            }
            V rail=Deck.Casting(3)+V.UnitX*extra;
            float separation=Math.Max(Math.Abs(tote.X-rail.X),Math.Abs(tote.Z-rail.Z))-.56f;
            Console.WriteLine($"Deck {plan}: {clear*.0001:F3} m2, tote vs rail 4 {separation:F3} m");
            if(plan==1 && separation<0) throw new Exception("Tote occupies casting footprint");
        }
        // A carrier and a stationary worker can pass without sharing a footprint.
        for(int load=-1;load<=1;load++)
        for(int i=0;i<=500;i++)
        {
            var p=new V(0,0,1.5f-i*.012f);
            if(Deck.Blocked(p,1.8f,load,.35f) ||
                V.Distance(p,new V(-.82f,0,IceStation.Z))<.35f+Deck.Radius)
                throw new Exception("Centre carry lane blocked at "+p);
        }
        Console.WriteLine("PASS  1503 carried-box centre probes beside ice worker and over grate");
    }
}
