using System;
using System.Collections.Generic;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2;

namespace Minnow.Heron
{
    // How scallops, rubble and scoops of shrimp look on the Blue Heron's deck: they fall out of the net, tumble, bounce once and lie on each other. FishPour does the same for fish.
    // SpillBed knows where each one is on deck. This works out the rest for each screen, only for the picture, so nothing of it is in the packet.
    // Metres, seconds and radians. A fish model lies on its side with its nose toward +Z.
    public static class DeckPile
    {
        const float G=9.81f;
        const float high=.55f;              // Highest that anything lies over the deck.
        const float deep=.19f;              // Height of a fish from back to belly as a share of its length. Lying on its side, that is its width.
        const float ends=.32f;              // Where the two places are that it rests on, as shares of its length from its middle.

        /// <summary>Length of the model of this kind, metres.</summary>
        public static float Long(StockKind kind)=>kind==ScallopGround.Kind?.17f:kind==PoleRig.Skipjack || kind==(StockKind)(byte)MarketFish.Salmon?.6f:kind==StockKind.Pollock?.48f:kind==StockKind.Herring?.26f:.31f;
        /// <summary>Height of its middle over what it lies on, metres. Scallops and rubble stand on their own origin.</summary>
        public static float Thick(StockKind kind)=>kind==ScallopGround.Kind || kind==Rubble.Kind?0:kind==PoleRig.Skipjack?.06f:kind==(StockKind)(byte)MarketFish.Salmon?.045f:kind==StockKind.Pollock?.036f:kind==StockKind.Herring?.018f:.025f;
        static float Half(StockKind kind)=>kind==ScallopGround.Kind?.018f:kind==Rubble.Kind?.05f:Thick(kind); // Half the room it takes up in a heap, metres.
        static float Wide(in DeckFish f)=>!FishPour.Soft(f.Kind)?.13f:Long(f.Kind)*Scale(f)*deep; // And its width there.
        static float Scale(in DeckFish f)=>f.Kind==ShrimpGround.Kind || f.Kind==Rubble.Kind?1:f.Mark.Scale;

        // How high each piece lies on those that were there before it. fish: the loose catch in the order in which it came. lie: for each of them the height of its
        // middle over where it would be on the bare deck, and how much higher its nose is than its tail.
        public static void Settle(IReadOnlyList<DeckFish> fish,List<(float Up,float Lean)> lie)
        {
            lie.Clear();
            for(int i=0;i<fish.Count;i++)
            {
                var f=fish[i];
                if(f.Fall>0){lie.Add(default);continue;} // On its way down the hatch.
                float arm=Long(f.Kind)*Scale(f)*ends,tail=0,nose=0; // arm: from its middle to each place it rests on. tail, nose: heights there.
                var way=new F(MathF.Sin(f.Yaw),MathF.Cos(f.Yaw));
                for(int j=0;j<i;j++)
                {
                    var g=fish[j];
                    if(g.Fall>0 || F.DistanceSquared(f.At,g.At)>.5f)continue;
                    tail=MathF.Max(tail,Over(g,lie[j],f,f.At-way*arm));nose=MathF.Max(nose,Over(g,lie[j],f,f.At+way*arm));
                }
                lie.Add((MathF.Min(high,(tail+nose)/2),Math.Clamp(nose-tail,-arm,arm)));
            }
        }
        // How high g, which lies as in lie, holds up f at p.
        static float Over(in DeckFish g,(float Up,float Lean) lie,in DeckFish f,F p)
        {
            float arm=Long(g.Kind)*Scale(g)/2;
            var way=new F(MathF.Sin(g.Yaw),MathF.Cos(g.Yaw));
            float along=Math.Clamp(F.Dot(p-g.At,way),-arm,arm),room=(Wide(f)+Wide(g))/2; // along: the nearest place of g, from its middle. room: how close the two must be to touch.
            float off=(p-g.At-way*along).LengthSquared()/(room*room);
            if(off>=1)return 0;
            return MathF.Max(0,lie.Up+lie.Lean*along/(2*ends/.5f*arm)+(Half(f.Kind)*Scale(f)+Half(g.Kind)*Scale(g))*MathF.Sqrt(1-off));
        }

        // The same number from 0 to 1 every time for piece n. k: which of its numbers.
        static float Any(int n,int k){float a=MathF.Sin(n*12.9898f+k*78.233f+1)*43758.5453f;return a-MathF.Floor(a);}
        /// <summary>
        /// How a piece looks at this moment. n: its slot. age: seconds since it came out of the net, large for one that has lain there for long. lie: see Settle. from: height it falls from, metres.
        /// up: how far its middle is above where it would lie on the bare deck. turn: its turn before that of its yaw.
        /// </summary>
        public static void Pose(int n,StockKind kind,float age,(float Up,float Lean) lie,float from,out float up,out Q turn)
        {
            float start=from+.25f*(Any(n,0)-.5f),drop=MathF.Sqrt(MathF.Max(.02f,2*(start-lie.Up)/G)); // Where it leaves the net, and the seconds until it lands.
            float tilt=MathF.Atan2(lie.Lean,2*ends*Long(kind)),roll=0; // Nose up, and about its own length.
            float side=Any(n,3)<.5f?-1:1;
            up=lie.Up;turn=Q.Identity;
            if(age<drop)
            {
                up=MathF.Max(lie.Up,start-G*age*age/2);
                turn=Q.CreateFromYawPitchRoll(side*3*(drop-age),(8+9*Any(n,4))*(drop-age),side*(5+12*Any(n,5))*(drop-age)); // It tumbles, and is flat again when it lands.
            }
            else
            {
                float since=age-drop,hop=.5f+.9f*Any(n,6),bounce=hop*since-G*since*since/2; // Its bounce: how fast it springs up, m/s, and how high it is.
                if(bounce>0){up+=bounce;roll+=side*bounce*14;tilt+=(Any(n,7)-.5f)*bounce*12;}
            }
            turn=turn*Q.CreateFromAxisAngle(V.UnitX,-tilt)*Q.CreateFromAxisAngle(V.UnitZ,roll);
        }
    }
}
