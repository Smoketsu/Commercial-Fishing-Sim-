using System;
using System.Numerics;
using Minnow;

// Reduced heave/roll check for the lift curve. Fixed heading, sinusoidal water,
// no pitch, no PhysX solver. Useful for detecting a reversed torque or unstable damping.
static class ProbeBench
{
    public static void Run()
    {
        double calm=RunCase(.03f,0), swell=RunCase(.26f,0), rough=RunCase(.72f,0);
        double port=RunCase(0,-1),starboard=RunCase(0,1);
        if (!(calm<swell && swell<rough && port>0 && starboard<0 && Math.Abs(port+starboard)<.01))
            throw new Exception("Probe response or list symmetry");
    }
    static double RunCase(float amplitude,int slot)
    {
        const float dt=Motor.Dt,dry=6400;
        float load=slot==0 ? 0 : 750, mass=dry+load;
        Vector3 centre=Hydro.Centre(dry,load,slot);
        float y=.8f+centre.Y,vy=0,roll=0,rate=0;
        double sum=0;
        for(int t=0;t<6000;t++)
        {
            float force=-9.81f*mass,torque=0;
            var q=Quaternion.CreateFromAxisAngle(Vector3.UnitZ,roll);
            for(int i=0;i<Hydro.Points;i++)
            {
                Vector3 arm=Vector3.Transform(Hydro.Sample(i)-centre,q);
                float water=amplitude*MathF.Sin(t*dt*1.48f+arm.X*.38f+arm.Z*.11f);
                float lift=Hydro.Lift(water-y-arm.Y,vy+rate*arm.X,dry,.68f,4.6f);
                force+=lift;torque+=arm.X*lift;
            }
            vy+=force/mass*dt;y+=vy*dt;
            rate=(rate+torque/(2.5f*mass)*dt)*(1-.6f*dt);roll+=rate*dt;
            if (!(MathF.Abs(roll)<.75f && MathF.Abs(y)<2)) throw new Exception("Unstable probe");
            if (t>=1000) sum+=roll*roll;
        }
        double rms=Math.Sqrt(sum/5000)*180/Math.PI, degrees=roll*180/Math.PI;
        Console.WriteLine($"PASS  Probe model  amplitude {amplitude:F2} m, slot {slot}, RMS roll {rms:F2} deg, end {degrees:F2} deg");
        return slot==0 ? rms : degrees;
    }
}
