using System;
using System.Linq;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Noio Bay: Kāneʻohe Bay on Oʻahu, Hawaii, squeezed to one chart. A pier in a quiet lagoon, a sandbar and reefs, and deep blue water outside them.
    // The depths are the real ones, except for the two dredged ways. See Docs/Noio-Bay.md. NoioBay.Data.cs holds the numbers.
    public sealed partial class NoioBay : ChartedWater
    {
        public const string Id="q8.noio-bay.01";
        static readonly byte[] floor=SoundingLand.Bytes(FloorText); // The depths, unpacked.
        public static NoioBay Map=>One.Map;
        // Made when first asked for. The lists of both files are filled by then, whichever file the compiler takes first.
        static class One{internal static readonly NoioBay Map=new NoioBay();}
        // Shore first, then the pier, the boats in their slips and the piles that mark the ways.
        public override V[][] Land {get;}=Coast.Concat(Docks).Concat(NoioLand.Moored()).Concat(NoioLand.Marks()).ToArray();
        public override Stack[] Stacks {get;}={};
        // No fish for rods, lines or Tin Minnow's net. Skipjack and bait are in NoioFish.
        public override Bank[] Banks {get;}={};
        public override BottomGround[] Bottom {get;}={};
        public override HerringGround[] Herring {get;}={};
        const float Quiet=.2f,Inside=750,Outside=1150; // Share of a squall's swell left in the lagoon. Chart metres east where it starts to grow, and where it is full.
        /// <summary>Share of a squall's swell that reaches p, 0 to 1. The outer reef breaks the rest, so the lagoon is the place to wait a squall out.</summary>
        internal static float Lee(V p)=>Quiet+(1-Quiet)*Inlet.Ease(Inside,Outside,EN(p).X);
        // What waves can break on: the natural shore and the pier. Foam round the thin piles and small boats would look like a reef.
        internal static V[][] Surfed=>Coast.Concat(Docks).ToArray();
        // Measured depth, metres, blended between the four nearest numbers. c: chart metres.
        protected override float Floor(V c)
        {
            int rows=floor.Length/Columns;
            float x=Math.Clamp(c.X/Step,0,Columns-1.001f),y=Math.Clamp(c.Z/Step,0,rows-1.001f); // Place in the table.
            int i=(int)x,j=(int)y;float u=x-i,v=y-j; // Whole step, and how far on to the next.
            float At(int a,int b){float root=floor[b*Columns+a]/16f;return root*root;}
            return (At(i,j)*(1-u)+At(i+1,j)*u)*(1-v)+(At(i,j+1)*(1-u)+At(i+1,j+1)*u)*v;
        }
        // Zero inside anything solid. Reefs and the sandbar keep a foot of water, so a boat runs aground there and does not hit a wall.
        public override float Depth(V p)=>Clearance(p)<=0?0:Bed(p);
        // The bottom as it is drawn, metres down. The pier stands on piles and a steep wall, so only the natural shore gets a beach. 0 on land.
        internal float Bed(V p)
        {
            p=Fishery.Flat(p);
            float shore=float.MaxValue;              // Metres to the nearest natural shore.
            foreach(var land in Coast)shore=Min(shore,BellWater.Gap(p,land));
            return shore<=0?0:Min(Shoals.Shelve(p,shore),Floor(EN(p)));
        }
    }
}
