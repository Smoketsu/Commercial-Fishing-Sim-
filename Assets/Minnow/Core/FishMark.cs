using System;
using System.Collections.Generic;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>
    /// What a screen shows of one caught fish: how large it is and how fresh, in two bytes. The host sends them, so everybody sees the same.
    /// Guide: Docs/Fish-Size.md.
    /// </summary>
    public readonly struct FishMark
    {
        public const float Least=.5f,Most=1.5f;       // Smallest and largest fish, against the usual length of its kind. Nate's limits.
        public const int Steps=62,Usual=Steps/2;      // Number of the largest size, and of a fish of the usual length. Number 0 is the smallest.
        public const int GradeTicks=12000;            // Four minutes out of the water without ice cost one grade.
        public readonly ushort Bits;                  // Size number in the low byte, freshness in the high one.
        public FishMark(ushort bits){Bits=bits;}
        // size: 0 to Steps. fresh: freshness, 100 to 0 percent.
        public FishMark(int size,int fresh){Bits=(ushort)(Math.Clamp(size,0,Steps)|Math.Clamp(fresh,0,100)<<8);}
        public int Size=>Math.Min(Bits&255,Steps);
        /// <summary>Freshness in percent. Above 50 it is fresh, from 50 down it starts to spoil.</summary>
        public int Fresh=>Math.Min(Bits>>8,100);
        /// <summary>The grade the buyer pays by at this freshness: 0 above 50%, 1 from 50% down, 2 at 0%.</summary>
        public int Grade=>Fresh>50?0:Fresh>0?1:2;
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
        public const float Near=200,Fifth=1000,Remote=1600; // Metres from the berth where fish start to grow larger, where a usual one is a fifth longer, and where they stop growing.
        // Fish that live far from the dock are larger: few small ones are left out there. The limits stay the same.
        // size: from Roll. metres: from the berth to the water the fish keeps to.
        public static int Grown(int size,float metres)
        {
            float far=(Math.Clamp(metres,Near,Remote)-Near)/(Fifth-Near); // 0 by the dock, 1 at Fifth, 1.75 at Remote.
            return (int)MathF.Round(Steps*MathF.Pow(size/(float)Steps,1/(1+far)));
        }
        public const int Trophy=56;                   // Smallest size number of a trophy, 1.4 times the usual length. One fish in forty near the dock, one in eleven at Fifth and one in seven at Remote.
        // What a fresh fish of this size sells for, cents, to the nearest 50. A trophy pays double.
        // price: for the usual size. size: 0 to Steps, or below 0 for what is sold at one price. power: of its length, see Prices.Power. 3 pays by weight.
        public static int Worth(int price,int size,int power)
        {
            if(size<0)return price;
            float s=ScaleOf(size);              // Length against the usual one.
            return (int)MathF.Round(price*(power==3?s*s*s:s)*(size>=Trophy?2:1)/50)*50;
        }
        // Grade after so many ticks out of the water and not on ice.
        public static int GradeOf(int age)=>age>=2*GradeTicks?2:age>=GradeTicks?1:0;
        /// <summary>Share of the full price that a grade pays, percent.</summary>
        public static int Percent(int grade)=>grade==0?100:grade==1?80:50;
        // What a fish of this size and grade sells for, cents. One with a size goes to the nearest 50, the unit a box of rod fish is stored in. price, size, power: as in Worth.
        public static int Pay(int price,int size,int grade,int power)
        {
            int cents=Worth(price,size,power)*Percent(grade)/100;
            return size<0?cents:(cents+25)/50*50;
        }
        // Freshness after so many ticks out of the water and not on ice, percent. It reaches 50 and 0 exactly when the grade, and so the pay, drops.
        public static int FreshOf(int age)=>Math.Clamp(100-age/(GradeTicks/50),0,100);
        // The same between two ticks, see GradeAt.
        public static int FreshAt(int air,int ice,int now)=>air<0?100:FreshOf((ice<0?now:ice)-air);
        // air, ice: tick it left the water and tick it was iced. Below 0 when that has not happened yet. now: tick.
        public static int GradeAt(int air,int ice,int now)=>air<0?0:GradeOf((ice<0?now:ice)-air);

        /// <summary>Usual length in centimetres from snout to tail, or 0 for a kind whose size does not vary.</summary>
        public static int Length(MarketFish kind)=>kind switch {
            MarketFish.Mackerel=>36,MarketFish.Herring=>26,MarketFish.Pollock=>48,MarketFish.Salmon=>60,MarketFish.Cod=>72,MarketFish.Halibut=>110,MarketFish.Skipjack=>60,MarketFish.Scallop=>13, // A scallop across its shell.
            MarketFish.Haddock=>48,MarketFish.StripedBass=>55,MarketFish.ArcticChar=>40,MarketFish.Redfish=>25,MarketFish.Sculpin=>28,MarketFish.Wolffish=>48, // Those that sell are 48 at most, or four large ones don't fit the ice chest's tray.
            MarketFish.ShorthornSculpin=>25,MarketFish.BlackRockfish=>42,MarketFish.KelpGreenling=>38,MarketFish.AtkaMackerel=>40,MarketFish.Lingcod=>55,MarketFish.IrishLord=>34,_=>0};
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

        /// <summary>What stands over a piece of the catch: how many fish it is, their name, length, its freshness and what it brings today. Gutting a cod adds to that. A kind nobody buys has no price.</summary>
        public string Label(MarketFish kind)
        {
            int price=kind>MarketFish.Scallop?Prices.Rod(Prices.At):Prices.Of(kind,Prices.At); // Cents for a fresh one of the usual size. The kinds only a rod takes all pay alike.
            string worth=RodFish.Sells(kind)?$" · ${Harbor.Price(Pay(price,Size,Grade,Prices.Power(kind,Prices.At)),false)}":"";
            string name=MenuWords.Fish(kind);
            if(Size>=Trophy)name="Trophy "+name.ToLowerInvariant();
            if(Prices.Pack(kind,Prices.At)>1)name=Prices.Count(kind,1)+" "+name.ToLowerInvariant();
            return $"{name} · {MathF.Round(Length(kind)*Scale):F0} cm · {Fresh}%{worth}";
        }
        // The same for an armful of one kind: how many, from the shortest to the longest, and the lowest freshness.
        public static string Label(MarketFish kind,IReadOnlyList<FishMark> marks)
        {
            if(marks.Count==1)return marks[0].Label(kind);
            int least=Steps,most=0,fresh=100; // Smallest and largest size number, and the lowest freshness.
            foreach(var m in marks){least=Math.Min(least,m.Size);most=Math.Max(most,m.Size);fresh=Math.Min(fresh,m.Fresh);}
            float cm=Length(kind);
            return $"{Prices.Count(kind,marks.Count)} {MenuWords.Fish(kind).ToLowerInvariant()} · {MathF.Round(cm*ScaleOf(least)):F0}-{MathF.Round(cm*ScaleOf(most)):F0} cm · {fresh}%";
        }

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
