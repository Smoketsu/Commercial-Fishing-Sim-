using System;
using System.Collections.Generic;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>
    /// What a screen shows of one caught fish: how large it is and how fresh, in one byte. The host sends that byte, so everybody sees the same.
    /// Guide: Docs/Fish-Size.md.
    /// </summary>
    public readonly struct FishMark
    {
        public const float Least=.5f,Most=1.5f;       // Smallest and largest fish, against the usual length of its kind. Nate's limits.
        public const int Steps=62,Usual=Steps/2;      // Number of the largest size, and of a fish of the usual length. Number 0 is the smallest.
        public const int GradeTicks=12000;            // Four minutes out of the water without ice cost one grade.
        public readonly byte Bits;                    // Size number in the low 6 bits, grade in the high 2.
        public FishMark(byte bits){Bits=bits;}
        // size: 0 to Steps. grade: 0 fresh, 1 and 2 older.
        public FishMark(int size,int grade){Bits=(byte)(Math.Clamp(size,0,Steps)|grade<<6);}
        public int Size=>Math.Min(Bits&63,Steps);
        public int Grade=>Math.Min(Bits>>6,2);
        /// <summary>Length against the usual one, Least to Most.</summary>
        public float Scale=>ScaleOf(Size);
        public static float ScaleOf(int size)=>Least+(Most-Least)*size/Steps;

        // The size of one fish, always the same one. Most are near the usual size and very few near either limit, as with the sum of two dice.
        // group: its school, or the trip for a rod. index: its place there, or its number on the trip.
        public static int Roll(int group,int index)
        {
            uint n=unchecked((uint)(group*19349663^index*83492791)); // n: scrambled identity of this fish.
            n^=n>>16;n*=0x7feb352d;n^=n>>15;
            return (int)(n&31)+(int)(n>>8&31);
        }
        // Grade after so many ticks out of the water and not on ice.
        public static int GradeOf(int age)=>age>=2*GradeTicks?2:age>=GradeTicks?1:0;
        /// <summary>Share of the full price that a grade pays, percent.</summary>
        public static int Percent(int grade)=>grade==0?100:grade==1?80:50;
        // air, ice: tick it left the water and tick it was iced. Below 0 when that has not happened yet. now: tick.
        public static int GradeAt(int air,int ice,int now)=>air<0?0:GradeOf((ice<0?now:ice)-air);

        /// <summary>Usual length in centimetres from snout to tail, or 0 for a kind whose size does not vary.</summary>
        public static int Length(MarketFish kind)=>kind switch {
            MarketFish.Mackerel=>36,MarketFish.Herring=>26,MarketFish.Pollock=>48,MarketFish.Salmon=>60,MarketFish.Cod=>72,MarketFish.Halibut=>110,_=>0};
        // Weight in grams of a fish of this size. usual: weight at the usual length. A fish twice as long is eight times as heavy.
        public static int Grams(int usual,int size){float s=ScaleOf(size);return (int)MathF.Round(usual*s*s*s);}

        /// <summary>What a fish's painted colours are multiplied by, linear red, green and blue. (1,1,1) leaves them as they are.</summary>
        // region: the water it came from. Sources: Docs/Fish-Size.md, "Colours".
        // shortcut: the colour follows from the size number, so two fish of the very same size look alike. Send a byte of its own if a kind needs more colours.
        public V Tint(MarketFish kind,RegionId region)
        {
            int draw=Size*17%Steps;                                   // Mixed number of this size, 0 to Steps-1. Neighbouring sizes get far apart ones.
            if(kind==MarketFish.Halibut)return V.One*(.6f+.75f*draw/Steps); // Dark to pale brown, like the bottom it lay on.
            if(kind!=MarketFish.Cod)return V.One;
            if(region is RegionId.IceStrait or RegionId.TheSounding)return new V(.58f,.62f,.78f); // Pacific cod: darker and greyer.
            bool red=draw<(Size<Usual?28:12);                         // Red cod grow slower, so more of the small ones are red.
            return red?new V(1,.7f,.55f):V.One;                  // The model is painted as an olive one.
        }

        /// <summary>The words over a fish: size, kind, length and what its freshness pays.</summary>
        public string Label(MarketFish kind)
        {
            string name=MenuWords.Fish(kind),size=Scale<.8f?"Small ":Scale>1.2f?"Large ":"";
            if(size!="")name=size+name.ToLowerInvariant();
            return name+(Length(kind)==0?"":$" · {MathF.Round(Length(kind)*Scale):F0} cm")+" · "+Condition(Grade);
        }
        // The same for an armful of one kind: how many, from the shortest to the longest, and the worst freshness.
        public static string Label(MarketFish kind,IReadOnlyList<FishMark> marks)
        {
            if(marks.Count==1)return marks[0].Label(kind);
            int least=Steps,most=0,grade=0; // Smallest and largest size number, and the worst grade.
            foreach(var m in marks){least=Math.Min(least,m.Size);most=Math.Max(most,m.Size);grade=Math.Max(grade,m.Grade);}
            float cm=Length(kind);
            return $"{marks.Count} {MenuWords.Fish(kind).ToLowerInvariant()} · {MathF.Round(cm*ScaleOf(least)):F0} to {MathF.Round(cm*ScaleOf(most)):F0} cm · {Condition(grade)}";
        }
        public static string Condition(int grade)=>grade==0?"Fresh":(grade==1?"Fading":"Stale")+$", pays {Percent(grade)}%";

        // How far the look passes a fish, metres, or a number below 0 when the fish is out of reach or behind.
        // eye, look: the camera and the way it points, length 1. nose, tail: ends of the fish. reach: farthest it can be read, metres.
        public static float Miss(V eye,V look,V nose,V tail,float reach)
        {
            float best=-1;
            for(int i=0;i<=4;i++)
            {
                V d=V.Lerp(nose,tail,i*.25f)-eye;     // From the eye to one of five points along the fish.
                float along=V.Dot(d,look);
                if(along<.1f || along>reach)continue;
                float off=(d-look*along).Length();
                if(best<0 || off<best)best=off;
            }
            return best;
        }
    }
}
