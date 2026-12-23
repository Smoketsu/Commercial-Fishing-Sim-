using System;

namespace Minnow
{
    /// <summary>
    /// A crew member's look as one number: small enough to save on this computer and to send to every player.
    /// Pure arithmetic, so it is tested without Unity.
    /// </summary>
    public static class CrewLook
    {
        const int Bits=5;                                        // Room for 32 choices in a slot, and 12 slots.
        const ulong Chosen=1UL<<63;                              // Set in every real look, so 0 means nobody has chosen.

        // worn: index of the chosen item in each slot, in the wardrobe's order.
        public static ulong Pack(int[] worn)
        {
            ulong look=Chosen;
            for(int i=0;i<worn.Length;i++)look|=(ulong)(worn[i]&31)<<(Bits*i);
            return look;
        }
        // counts: how many items each slot has. usual: the look to use when nobody has chosen.
        // Another player or an older version may have sent anything, so a choice that does not exist falls back to the first item.
        public static int[] Unpack(ulong look,int[] counts,int[] usual)
        {
            if((look&Chosen)==0)return (int[])usual.Clone();
            var worn=new int[counts.Length];
            for(int i=0;i<worn.Length;i++)
            {
                int pick=(int)(look>>(Bits*i))&31;               // The item asked for.
                worn[i]=pick<counts[i] ? pick:0;
            }
            return worn;
        }
    }
}
