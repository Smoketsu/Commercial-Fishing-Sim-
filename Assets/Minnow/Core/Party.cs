using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Miss: out of time, so they trip. The rest get bolder the longer somebody keeps the beat.
    public enum DanceMove : byte { Miss, Clap, Point, Twirl, Flip }

    // The disco ball from the sea junk, switched on. The host owns it. Guide: Docs/Sea-Junk.md.
    public struct Party
    {
        public byte On;              // 1 while the disco ball's music plays, Rave.On while the rave does, see Rave.cs.
        public int Since;            // Ticks since the music began, so everybody hears the same beat.
        public ulong User;           // Who switched it last.
        public ulong Moves;          // One byte for each crew place: their last DanceMove in the low 3 bits, and a count above that.
        public DanceMove Move(int i)=>(DanceMove)(Moves>>(i*8)&7);
        public byte Step(int i)=>(byte)(Moves>>(i*8)); // Changes with every move of crew place i.
    }

    public static class Disco
    {
        public const int Roof=(int)JunkPrize.Disco;  // Its place in the row on the roof, and its bit in Junk.Kept.
        public const float High=6.5f;                // Metres from the eyes to the ball to switch it.
        public const float Beat=.5f;                 // Seconds from beat to beat. The recording has exactly 120 a minute, the first one at its start.
        public const float Early=.11f,Late=.16f;     // Seconds before and after a beat that still count. Late has more, for the way from the speaker to the finger.
        public const float Pause=2.7f;               // Seconds without a move after which the row starts over.
        public const int Again=10,Switch=25;         // Least ticks between two moves of one person, and between two uses of the switch.
        static readonly DanceMove[] Routine={DanceMove.Clap,DanceMove.Clap,DanceMove.Point,DanceMove.Point,DanceMove.Twirl,DanceMove.Twirl,DanceMove.Flip};

        // Whether a press at this time in the music, seconds, is on the beat.
        public static bool OnBeat(float time){float t=time-MathF.Floor(time/Beat)*Beat;return t<Late || t>Beat-Early;}
        // The move for the n-th beat in a row that somebody hits, from 1.
        public static DanceMove Next(int n)=>Routine[(n-1)%Routine.Length];
        // free: on their feet with empty hands.
        public static bool Offer(Junk j,Sailor s,Frame hull,bool free)=>
            (j.Kept>>Roof&1)!=0 && free && s.Mode==Mode.Deck && !(j.Phase==JunkPhase.Opened && j.Prize==JunkPrize.Disco) && SeaJunk.Facing(Roof,s,hull,High)>SeaJunk.Aim;
        public static bool CanDance(Party p,Sailor s,bool free)=>p.On!=0 && free && s.Mode==Mode.Deck;
    }

    // Keeps the party off one player's screen after a break in the news from the host. If it came straight back,
    // a bad connection would blink the whole lighting. The wait also leaves time to hear that somebody stopped it.
    public struct PartyGate
    {
        public const float Settle=2;                 // Seconds of steady news before the party shows.
        float steady;                                // Seconds since the last break, no more than Settle.
        // Every frame. fresh: on a trip, with news from the host. dt: seconds since the last frame.
        public void Step(bool fresh,float dt)=>steady=fresh?MathF.Min(steady+dt,Settle):0;
        // now: the party as last heard of. Nothing plays until the news is steady.
        public Party Show(Party now)=>steady>=Settle?now:default;
    }

    public sealed partial class Watch
    {
        public Party Party;
        int partySwitch;                             // junkTick of the last use of the switch.
        readonly int[] danced={-99,-99,-99,-99,-99,-99}; // The same of each crew place's last move.

        // Player id wants the music on or off. False when they cannot reach it.
        public bool SwitchParty(ulong id,Frame hull)
        {
            int i=id==0?-1:Find(id);
            if(!JunkFree(i) || junkTick-partySwitch<Disco.Switch || !Disco.Offer(Junk,Crew[i],hull,true))return false;
            StartParty(Party.On==0?(byte)1:(byte)0,id);
            return true;
        }
        // on: the new Party.On. id: who did it.
        void StartParty(byte on,ulong id)
        {
            Party=new Party{On=on,User=id,Moves=Party.Moves};partySwitch=junkTick;JunkChange++;
        }
        // Their own computer has judged the beat, since only it knows when they heard it. Nothing is won by it but applause.
        public bool Dance(ulong id,int move)
        {
            int i=id==0?-1:Find(id);
            if(!JunkFree(i) || !Disco.CanDance(Party,Crew[i],true) || move<0 || move>(int)DanceMove.Flip || junkTick-danced[i]<Disco.Again)return false;
            danced[i]=junkTick;
            ulong step=(ulong)((Party.Step(i)+8&0xf8)|move);
            Party.Moves=Party.Moves&~(0xffUL<<(i*8))|step<<(i*8);JunkChange++;
            return true;
        }
    }
}
