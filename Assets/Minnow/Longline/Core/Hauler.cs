using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    // Three public instrument channels, sampled once per physics step. No catch IDs,
    // fish state, future decisions or seabed flags are inputs to the instrument.
    public struct Hauler
    {
        public float LoadN, Deflection, Knock;
        public float Dial=>Math.Clamp(Log(1+LoadN/260)/Log(1+8000f/260),0,1);
        public float Pressure=>Math.Clamp(LoadN/1220,0,1);
        public float Sag(float slack)=>Min(.23f,.014f+.087f*(1-Pressure)+.14f*slack);
        public float Motor(float feed)=>Abs(feed)<.001f?0:Min(.66f,.09f+Abs(feed)*.132f+Pressure*.18f);
        public float Pitch(float feed)=>.82f+.205f*Abs(feed)-.245f*Pressure-.067f*Knock;
        public float Rope(float feed)=>Abs(feed)<.001f?0:.025f+Pressure*.24f+Knock*.21f;
        public void Sample(float load,float transverse)
        {
            float old=LoadN;
            LoadN+=.28f*(load-LoadN);
            Deflection+=.245f*(Math.Clamp(transverse/410,-1,1)-Deflection);
            // Let a short impact survive a 4-tick snapshot period. Steady pressure
            // produces a sustained tone, not a train of repeated impacts.
            Knock=Max(Knock*.868f,Math.Clamp((LoadN-old-6)/85,0,1));
        }
    }
    public sealed partial class Set
    {
        public Hauler Meter;
        public bool Priority,Boost;
        public int HoldSeat,HoldUntil;
        public bool Requesting=>HoldSeat!=0&&Tick<HoldUntil;
        public static readonly V Selector=new V(-1.53f,1.12f,5.85f);
        public string ReadLine()
        {
            if(Overboard!=0)return "Rescue   /   Brake on";
            if(Estop||!NetIsolated)return "Drive isolated";
            if(SwitchedOff||Call==Call.Power&&Drive==Drive.Brake)return "Power lost   /   Check supply";
            if(Requesting)return $"Seat {HoldSeat} calls HOLD   /   RMB brake";
            if(Snagged)
            {
                if(Drive==Drive.Ease)return Eased>=1.2f?"RMB brake   /   Check the lead":"Paying out   /   Ease to 1.2 m";
                if(Eased<1.2f)return "Pinned   /   4 ease to 1.2 m";
                if(Side>.34f)return "Brake set   /   Helm align below 34%";
                return Load>4400?"Still loaded   /   Move closer":"Lead clear   /   E test";
            }
            if(Drive==Drive.Brake)return "Brake set   /   Line held";
            if(Drive==Drive.Ease)return "Paying out";
            if(Drive==Drive.Neutral)return "Neutral";
            if(Slack>.18f)return "Slack   /   Taking up line";
            if(Meter.Knock>.31f)return "Sharp pull";
            if(Meter.Pressure>.56f)return "Heavy draw";
            return "Hauling";
        }
        void SampleGuide()
        {
            if(Recovering||PhysicalDeployment&&Stage==Stage.Setting){Meter.Sample(Load,V.Dot(Reaction,Hull.Direction(V.UnitX)));return;}
            if(Stage!=Stage.Haul){Meter=default;return;}
            var force=Current.Branch.Pull;
            // Remove the component parallel to the working span. The remainder
            // twists the fairlead fore/aft only when that span is under load.
            var along=Reaction/Max(.001f,Load);
            var across=force-along*V.Dot(along,force);
            float side=Load>0&&!Snagged?V.Dot(across,Hull.Direction(V.UnitZ))*Min(1,Load/230):0;
            Meter.Sample(Load,side);
        }
    }
}
