using System;

namespace Minnow
{
    public enum CatchKind : byte { Rod, Grab, Lure, Shark } // On a rod, by hand from the water ski, on a trailed lure, or with the flamingo.

    // The trophy from the sea junk. Whoever has the day's heaviest catch wears it, until somebody beats that. The host owns it.
    // It is only for show: the fish on the rods are paid as before, whatever they weigh here. Guide: Docs/Sea-Junk.md.
    public struct Cup
    {
        public const int Roof=(int)JunkPrize.Trophy; // Its place in the row on the roof, and its bit in Junk.Kept.
        public ulong User;           // Who wears it, or 0 while it stands on the roof.
        public ushort Best;          // The day's heaviest catch, in units of 0.1 kg.
        public CatchKind Kind;       // How that one was caught.

        // Least and most that each CatchKind weighs, 0.1 kg. A shark beats every fish, so then it takes a bigger shark.
        static readonly (int Least,int Most)[] Range={(6,70),(8,85),(5,60),(320,1150)};
        // luck: 0 to 1. Heavy ones are rare.
        public static ushort Weigh(CatchKind kind,double luck)=>(ushort)(Range[(int)kind].Least+(Range[(int)kind].Most-Range[(int)kind].Least)*luck*luck);
        public string Words=>FormattableString.Invariant($"{Best*.1f:0.0} kg {(Kind==CatchKind.Shark?"shark":"fish")}");
    }

    public sealed partial class Watch
    {
        public Cup Cup;
        readonly byte[] cupLift=new byte[6];         // Fish that each crew place had grabbed or caught in the last tick,
        readonly bool[] cupHeld=new bool[6];         // and whether they held up something from the lure then.

        // Player id has caught something. True when it is the heaviest today.
        public bool Claim(ulong id,CatchKind kind)
        {
            if(id==0 || Find(id)<0)return false;
            ushort heavy=Cup.Weigh(kind,junkLuck.NextDouble()); // 0.1 kg.
            if(heavy<=Cup.Best)return false;
            Cup=new Cup{User=id,Best=heavy,Kind=kind};JunkChange++;
            return true;
        }
        // Host, once per tick at sea. The rods tell of their own fish, see Watch.Swing.
        void StepCup()
        {
            if(Cup.User!=0 && Find(Cup.User)<0){Cup.User=0;JunkChange++;} // They left. It takes a heavier one to get it down again.
            for(int i=0;i<6;i++)
            {
                var s=Crew[i];
                bool held=s.Id!=0 && Trail.Holding(s);
                if(held && !cupHeld[i] && Trail.Prize(s) is Haul.Fish or Haul.Shark)Claim(s.Id,Trail.Pink(s)?CatchKind.Shark:CatchKind.Lure);
                byte lift=s.Id!=0 && s.Mode==Mode.Ski?s.Lift:(byte)0;
                if(lift>cupLift[i])Claim(s.Id,CatchKind.Grab);
                cupHeld[i]=held;cupLift[i]=lift;
            }
        }
    }
}
