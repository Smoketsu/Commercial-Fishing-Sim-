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
        float direct=float.MaxValue; // Sunlight as the camera shows it, at the last step.
        float prev=0,noon=0,dusk=0; // Camera stops, then sky EV with the sun high and low, all at the last step.
        for(int j=0;j<=1000;j++)
        {
            float front=j/1000f;
            float stops=Minnow.StormLight.Stops(front);
            float ev=10-1.8f*front;
            float sky=Minnow.StormLight.Overcast(ev);
            if(stops<prev || stops-prev>.007f || stops>2.101f || sky<ev || (j==0 && stops!=0))
                throw new Exception("Storm light discontinuity");
            float shown=(72000-60500*front)*MathF.Pow(2,stops);
            if(shown>direct)throw new Exception("The light on deck gets darker while a storm clears");
            direct=shown;
            float high=Minnow.StormLight.SkyLift(sky,.8f),low=Minnow.StormLight.SkyLift(sky,.1f);
            if(j==0 ? high!=0 || low!=0:Abs(high-noon)>.005f || Abs(low-dusk)>.005f)
                throw new Exception("The clear sky changed, or the sky jumps while a storm clears");
            noon=high;dusk=low;prev=stops;
        }
        if(Abs(prev-2.1f)>.001f || Abs(Minnow.StormLight.Overcast(8.2f)-9)>.001f)
            throw new Exception("Storm light endpoint");
        // The middle weather must look brighter than the storm, and darker than clear by day, on deck and in the sky, with the sun high or low.
        // Shown: camera light in stops, from the sun's lux, the sky's EV and the camera's stops.
        // Haze in the light: a beam must show in clear air and grow with the haze, but far less than the haze itself, by day and on a dim squid night.
        foreach(var (candela,ev) in new[]{(315000f,12.6f),(17500f,9.4f)}) // The deck lamp's strength and the camera's setting, by day and on a squid night.
        {
            float white=1.2f*MathF.Pow(2,ev);          // What the camera shows as white, nits.
            float Beam(float sight)=>Minnow.StormLight.LampHaze(sight,candela,white)*candela/(4*sight)/white; // Brightness one metre from the lamp, as a share of white.
            if(!(Beam(2100)>.03f && Beam(370)>Beam(2100) && Beam(85)>Beam(370) && Beam(85)<.35f))
                throw new Exception($"Lamp beams {Beam(2100)} {Beam(370)} {Beam(85)}");
        }
        if(Minnow.StormLight.SunHaze(1)>=Minnow.StormLight.SunHaze(0) || Minnow.StormLight.SunHaze(1)<=0)
            throw new Exception("light in the haze");
        float Shown(float lux,float ev,float strength,float sunY)=>MathF.Log2(lux)+Minnow.StormLight.Stops(strength)+
            (float.IsNaN(sunY) ? 0:Minnow.StormLight.SkyLift(Minnow.StormLight.Overcast(ev),sunY));
        foreach(float sunY in new[]{float.NaN,.8f,.3f,.1f}) // NaN: the direct sun, without the sky.
            // At dusk SkyLift makes a covered sky about as bright as a clear one, so clear need only lead by day.
            if((!(sunY<.5f) && Shown(72000,10,0,sunY)<=Shown(30000,9.4f,Minnow.StormLight.Middle,sunY)) ||
                !(Shown(30000,9.4f,Minnow.StormLight.Middle,sunY)>Shown(11500,8.2f,1,sunY)))
                throw new Exception("The middle weather is out of order at sun height "+sunY);
        // Under the middle weather the sun's climb must not change the sky every frame.
        float cloud=Minnow.StormLight.Overcast(9.4f),was=float.NaN; // The sky's EV, and its setting one frame earlier.
        int changes=0;                                             // Frames of a whole day that change it.
        for(int frame=0;frame<Minnow.InletSun.Span*60;frame++)
        {
            float lift=Minnow.StormLight.SkyLift(cloud,Minnow.InletSun.Direction(frame/60f).Y),now=Minnow.StormLight.Steady(lift);
            if(Abs(now-lift)>.0101f)throw new Exception("A sky step is large enough to see");
            if(now!=was)changes++;
            was=now;
        }
        if(changes>100)throw new Exception($"The overcast sky changes {changes} times a day");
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
