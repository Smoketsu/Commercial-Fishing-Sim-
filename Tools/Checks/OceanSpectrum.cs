using System;
using static System.Math;

// Expected vertical RMS of independent Phillips modes from HDRP 17.0.4's
// CPU spectrum. No random realization, horizontal displacement, fades,
// readback delay, phase, interaction ripples or local deformation.
static class OceanSpectrum
{
    static double Rms(double kmh,double chaos,double swell,double shortBand)
    {
        double sum=0,length=Pow(kmh/3.6,2)/9.81;
        double ratio=5+45*(500-250)/4750.0;
        foreach(var (patch,gain) in new[]{(500.0,swell),(500/ratio,shortBand)})
        for(int x=-128;x<128;x++)
        for(int z=-128;z<128;z++)
        {
            if(x==0 && z==0)continue;
            double r2=x*x+z*z,k2=4*PI*PI*r2/(patch*patch);
            double projection=-(x*Cos(32*PI/180)+z*Sin(32*PI/180))/Sqrt(r2);
            double d=projection*(1-chaos)+.5*chaos;
            double power=Exp(-1/(k2*length*length))*d*d/(k2*k2);
            sum+=.1*power*(d<0?chaos:1)*gain*gain/(patch*patch);
        }
        return Sqrt(sum);
    }
    public static void Run()
    {
        float prev=0;
        for(int j=0;j<=1000;j++)
        {
            float front=j/1000f;
            float stops=Minnow.StormLight.Stops(front);
            float ev=10-1.8f*front;
            float sky=Minnow.StormLight.Overcast(ev);
            if(stops<prev || stops-prev>.005f || stops>2.101f || sky<ev ||
               (sky<9.55f)!=(ev<9.55f) || (j<=350 && stops!=0))
                throw new Exception("Storm light discontinuity or changed sky type");
            prev=stops;
        }
        if(Abs(prev-2.1f)>.001f || Abs(Minnow.StormLight.Overcast(8.2f)-9)>.001f)
            throw new Exception("Storm light endpoint");
        Console.WriteLine("PASS  1001 storm light steps, clear baseline, full rain and sky transition");
        var stock=new[]{Rms(13,.8,.34,.2448),Rms(32,.8,.68,.4896),Rms(57,.8,1,.72)};
        var tuned=new[]{Rms(54,.51,.10,.17),Rms(54,.51,.35,.44),Rms(54,.51,1,.98)};
        if(!(stock[0]<tuned[0] && tuned[0]<stock[1] && stock[1]<tuned[1] && tuned[1]<tuned[2]))
            throw new Exception("Wave energy progression");
        double longPower=Pow(Rms(54,.51,1,0),2),shortPower=Pow(Rms(54,.51,0,1),2);
        double[] large={.10,.35,1},small={.17,.44,.98};
        for(int i=0;i<3;i++)
        {
            double total=0;
            for(int n=0;n<30000;n++)
            {
                Minnow.SeaEncounter.Groups(n*Minnow.Motor.Dt,i,out float a,out float b);
                total+=longPower*Pow(Min(1,large[i]*a),2)+shortPower*Pow(Min(1,small[i]*b),2);
            }
            double grouped=Sqrt(total/30000);
            if(Abs(grouped/tuned[i]-1)>.055)throw new Exception("Excess change to mean wave energy");
            Console.WriteLine($"PASS  Sea {i+1} expected vertical RMS {stock[i]:F3} -> {tuned[i]:F3} -> {grouped:F3} m (stock, nominal, grouped spectral estimate)");
        }
    }
}
