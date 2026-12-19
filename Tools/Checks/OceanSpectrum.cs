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
        var stock=new[]{Rms(13,.8,.34,.2448),Rms(32,.8,.68,.4896),Rms(57,.8,1,.72)};
        var tuned=new[]{Rms(54,.51,.10,.17),Rms(54,.51,.35,.44),Rms(54,.51,.90,.90)};
        if(!(stock[0]<tuned[0] && tuned[0]<stock[1] && stock[1]<tuned[1] && tuned[1]<tuned[2]))
            throw new Exception("Wave energy progression");
        for(int i=0;i<3;i++)
            Console.WriteLine($"PASS  Sea {i+1} expected vertical RMS {stock[i]:F3} -> {tuned[i]:F3} m (spectral estimate)");
    }
}
