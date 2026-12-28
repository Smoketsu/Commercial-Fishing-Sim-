using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum HandSign : byte { None, Rock, Paper, Scissors }
    // Asked: waiting for a yes. Choosing: both pick in secret. Counting: "rock, paper, scissors". Shown: both hands are out.
    public enum SlapPhase : byte { None, Asked, Choosing, Counting, Shown, Slapping }

    // One round of rock paper scissors. The host owns it. Guide: Docs/Rock-Paper-Scissors.md.
    public struct SlapRound
    {
        public const ushort Ask=400,Choose=400,Count=75,Show=90,Slap=50; // Length of each phase, ticks of 1/50 second.
        public const ushort After=38;                // Ticks left of Slapping when the hand lands.
        public const float Reach=2,Apart=3;          // Metres between the players to start a round, and to stay in it.
        public const float Away=7,Up=5.5f;           // Speed the loser leaves with, metres a second.

        public ulong A,B,Winner;                     // Who asked, who was asked, and who won. Winner is 0 until Shown, and on a draw.
        public SlapPhase Phase;
        public HandSign SignA,SignB;                 // Their picks.
        public byte Ready;                           // Who has picked: 1 for A, 2 for B, 3 for both.
        public ushort Left;                          // Ticks left of this phase.

        public bool Has(ulong id)=>id!=0 && Phase!=SlapPhase.None && (id==A || id==B);
        public ulong Loser=>Winner==0 ? 0:Winner==A ? B:A;
        public HandSign Sign(ulong id)=>id==A ? SignA:id==B ? SignB:HandSign.None;
        public bool Picked(ulong id)=>(Ready&(id==A ? 1:id==B ? 2:0))!=0;
        // Both stand still from the count until the slap, so nobody outruns it.
        public bool Planted=>Phase>=SlapPhase.Counting;
        // What everybody may know. The picks stay with the host until both hands are out.
        public SlapRound Seen
        {
            get
            {
                var seen=this;
                if(Phase<SlapPhase.Shown)seen.SignA=seen.SignB=HandSign.None;
                return seen;
            }
        }
        public static bool Beats(HandSign a,HandSign b)=>a!=HandSign.None && b!=HandSign.None && ((int)a-(int)b+3)%3==1;
        // Hands free and on their feet, at sea or in port. The wheel, a rod, a tote or a crewmate in the arms all say no.
        public static bool Free(Sailor s,Fishery fish,ulong tote,ulong ring)=>
            s.Mode==Mode.Ashore ? s.Id!=0 && s.Thrown==0:CrewRules.Available(s,tote,ring) && !fish.Busy(s.Id);
        public static bool Near(Sailor a,Sailor b,float metres)=>a.Mode==b.Mode && V.Distance(a.Pos,b.Pos)<=metres;
        // How well actor is placed to ask target. Lower is better, MaxValue is not at all.
        public static float Score(Sailor actor,Sailor target)
        {
            if(target.Id==0 || target.Id==actor.Id || !Near(actor,target,Reach))return float.MaxValue;
            var way=target.Pos-actor.Pos;way.Y=0;
            float d=way.Length();
            float facing=d<.05f ? 1:V.Dot(way/d,Motor.Wish(new Command{Yaw=actor.Yaw,Z=1}));
            return facing<.62f ? float.MaxValue:d+(1-facing);
        }
        // Takes a player's own movement away. at: the opponent, whom everybody sees them face.
        public static void Hold(ref Command input,V from,V at)
        {
            input.X=input.Z=0;input.Keys=0;
            input.Yaw=MathF.Atan2(at.X-from.X,at.Z-from.Z)*57.29578f;
        }
    }

    // Where the right arm goes in each phase. Shared by the modelled crew and the player's own sleeves.
    public static class SlapMotion
    {
        const float Beat=.5f;                        // Seconds for one pump of the fist.
        // t: seconds into the phase. reach: hand from shoulder, in arm lengths, x right and z forward.
        // way: along the fingers. palm: out of the palm. False when the arm is not in the game.
        public static bool Arm(SlapPhase phase,bool winner,float t,out V reach,out V way,out V palm)
        {
            reach=way=palm=V.Zero;
            if(phase==SlapPhase.Counting || phase==SlapPhase.Shown)
            {
                float lift=phase==SlapPhase.Shown ? 0:MathF.Abs(MathF.Sin(MathF.PI*t/Beat)); // 0 hand down, 1 raised.
                reach=new V(-.05f,-.2f+.35f*lift,.82f);way=new V(0,.45f,.893f);palm=new V(0,-.893f,.45f); // Fingers a little up, so both players can read them.
                return true;
            }
            if(phase!=SlapPhase.Slapping || !winner)return false;
            const float hit=(SlapRound.Slap-SlapRound.After)*Motor.Dt; // Seconds until the hand lands.
            // Out to the right for half that time, then across the face and past it.
            float wind=SeaMotion.Ease(t/(hit*.5f)),swing=SeaMotion.Ease((t-hit*.5f)/hit);
            float angle=1.75f*wind-3.2f*swing;       // Radians to the right of straight ahead.
            way=new V(MathF.Sin(angle),.12f,MathF.Cos(angle));way=V.Normalize(way);
            reach=way*.9f;palm=V.Normalize(V.Cross(way,V.UnitY));
            return true;
        }
        // The player's own two sleeves, in the frame of the eye. sign: what the right hand shows.
        public static void Sleeves(Oilskins suit,HandSign sign,V reach,V way,V palm)
        {
            suit.Begin();
            for(int side=-1;side<=1;side+=2)
            {
                var hand=side<0 ? SeaMotion.Swing(side,0,0,0,0):
                    new SeaMotion.Palm(new V(.17f,-.12f,0)+reach*.6f,way,-palm,sign==HandSign.Paper ? 0:1);
                var elbow=SeaMotion.Bend(side,hand.Wrist,0,out var shoulder);
                suit.Arm(side,shoulder,elbow,hand,side>0 && sign==HandSign.Scissors);
            }
            suit.FinishPair();
        }
    }

    public sealed partial class Watch
    {
        // shortcut: one round at a time for the whole crew. Keep one for each pair if six players ever queue for it.
        public SlapRound Slap;
        bool SlapFree(int i)=>i>=0 && SlapRound.Free(Crew[i],Fishing,Box.Owner,Line.User) && !Harpooning(Crew[i].Id);

        // id asks target for a round, or says yes to target's own question.
        public bool AskSlap(ulong id,ulong target)
        {
            int i=Find(id),j=Find(target);
            if(id==0 || target==0 || i==j || !Pranks || !SlapFree(i) || !SlapFree(j))return false;
            if(Slap.Phase==SlapPhase.Asked && Slap.A==target && Slap.B==id)
            {
                Slap.Phase=SlapPhase.Choosing;Slap.Left=SlapRound.Choose;
                return true;
            }
            // Whoever asked may ask somebody else instead. Nobody can push into another pair's round.
            if(Slap.Phase!=SlapPhase.None && (Slap.Phase!=SlapPhase.Asked || Slap.A!=id || Slap.B==target))return false;
            if(!SlapRound.Near(Crew[i],Crew[j],SlapRound.Reach))return false;
            Slap=new SlapRound{A=id,B=target,Phase=SlapPhase.Asked,Left=SlapRound.Ask};
            return true;
        }
        // The first pick counts.
        public bool PickSlap(ulong id,HandSign sign)
        {
            if(Slap.Phase!=SlapPhase.Choosing || !Slap.Has(id) || Slap.Picked(id) || sign<HandSign.Rock || sign>HandSign.Scissors)return false;
            if(id==Slap.A){Slap.SignA=sign;Slap.Ready|=1;}
            else{Slap.SignB=sign;Slap.Ready|=2;}
            if(Slap.Ready==3){Slap.Phase=SlapPhase.Counting;Slap.Left=SlapRound.Count;}
            return true;
        }
        // Host, once per tick before the crew move, at sea and in port. inputs: this tick's commands, by crew slot.
        public void StepSlap(Command[] inputs,Frame hull)
        {
            if(Slap.Phase==SlapPhase.None)return;
            int a=Find(Slap.A),b=Find(Slap.B);
            bool struck=Slap.Phase==SlapPhase.Slapping && Slap.Left<=SlapRound.After; // The loser is already flying.
            if(!struck)
            {
                // Somebody left, fell, was grabbed or walked off. Nobody is slapped.
                if(!Pranks || !SlapFree(a) || !SlapFree(b) || !SlapRound.Near(Crew[a],Crew[b],SlapRound.Apart)){Slap=default;return;}
                if(Slap.Planted)
                {
                    SlapRound.Hold(ref inputs[a],Crew[a].Pos,Crew[b].Pos);
                    SlapRound.Hold(ref inputs[b],Crew[b].Pos,Crew[a].Pos);
                }
            }
            Slap.Left--;
            if(Slap.Phase==SlapPhase.Slapping && Slap.Left==SlapRound.After)
            {
                bool first=Slap.Winner==Slap.A;
                Strike(ref Crew[first ? b:a],Crew[first ? a:b],hull);
            }
            if(Slap.Left>0)return;
            switch(Slap.Phase)
            {
                case SlapPhase.Counting:
                    Slap.Phase=SlapPhase.Shown;Slap.Left=SlapRound.Show;
                    Slap.Winner=SlapRound.Beats(Slap.SignA,Slap.SignB) ? Slap.A:SlapRound.Beats(Slap.SignB,Slap.SignA) ? Slap.B:0;
                    break;
                case SlapPhase.Shown when Slap.Winner!=0:
                    Slap.Phase=SlapPhase.Slapping;Slap.Left=SlapRound.Slap;
                    break;
                case SlapPhase.Shown: // A draw. Both pick again.
                    Slap=new SlapRound{A=Slap.A,B=Slap.B,Phase=SlapPhase.Choosing,Left=SlapRound.Choose};
                    break;
                default:Slap=default;break; // No answer, no pick in time, or all done.
            }
        }
        void Strike(ref Sailor loser,Sailor winner,Frame hull)
        {
            var away=Fishery.Flat(loser.Pos-winner.Pos);
            away=away.LengthSquared()<.001f ? Motor.Wish(new Command{Yaw=winner.Yaw,Z=1}):V.Normalize(away);
            var speed=away*SlapRound.Away+V.UnitY*SlapRound.Up;
            Release(loser.Id);
            loser.Revision++;loser.Thrown=1;loser.Duck=loser.Braced=0;
            if(loser.Mode==Mode.Ashore){loser.Velocity=speed;return;} // Quayside.Step flies them in port.
            loser.Pos=hull.World(loser.Pos);
            loser.Velocity=hull.At(loser.Pos)+hull.Direction(speed);
            loser.Mode=Mode.Air;
        }
    }
}
