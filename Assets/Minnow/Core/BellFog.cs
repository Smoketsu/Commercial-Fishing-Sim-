using System;
using static System.MathF;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Local exercise, fixed in chart space so a slower boat spends longer in each bank.
    public static class BellFog
    {
        static float Fade(float x,float a,float b)
        {
            float u=Math.Clamp((x-a)/(b-a),0,1);return u*u*(3-2*u);
        }
        public static float Density(V world)
        {
            float e=EN(world).X;
            float low=.39f*Fade(e,295,380)*(1-Fade(e,490,653));
            float wall=Fade(e,699,728)*(1-.65f*Fade(e,885,975));
            return Max(low,wall);
        }
        // Returns the air profile for a training run. Fog never changes the chart or sonar.
        public static float Range(float bank)=>1/((1-bank)/975+bank/37);
        public static float Contrast(float distance,float bank)=>Exp(-Max(0,distance)/Range(bank));
    }

    // A readback is a snapshot of the mate's instruments, never an instruction to the rudder.
    public struct BellReport
    {
        public const int Lifetime=500;
        int tick,revision;
        string words;
        bool read;
        V target;
        public bool Valid(PlotState state,V position)=>words!=null && state.Revision==revision &&
            state.Tick>=tick && state.Tick-tick<Lifetime && state.Route.Count>0 &&
            state.Route.A==target && Map.Leg(position,target);

        public bool Send(PlotState state,V position)
        {
            this=default;
            var route=state.Route;
            if(route.Count==0 || !BellTrip.Length(position,route,out _))return false;
            target=route.A;revision=state.Revision;tick=state.Tick;
            int bearing=(int)Round(Soundings.Bearing(target-position))%360;
            string next=route.Count==1?"mark":"bend";
            words=$"{bearing:000}°   /   {Inlet.Range(position,target):0} m to {next}   /   Bottom {Map.Depth(position):0.0} m";
            var echo=state.Focus;
            if(echo.Live && echo.Conflict==0 && echo.Progress==100 && echo.Passes>=2 && echo.Seen==tick)
                words+=$"   /   T{echo.Number}   {echo.Layer*.1f:0.0}–{echo.Lower*.1f:0.0} m";
            return true;
        }
        public bool ReadBack(PlotState state,V position)
        {
            if(!Valid(state,position)||read)return false;
            read=true;return true;
        }
        public string Line(PlotState state,V position)
        {
            if(!Valid(state,position))return "";
            return $"{(read?"Confirmed":"Mate")}   {words}   /   {(state.Tick-tick)/50}s ago"+(read?"":"   •   Q  Read back");
        }
    }
}
