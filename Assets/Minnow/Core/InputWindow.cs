using System;
namespace Minnow
{
    // Receive up to three overlapping commands per packet. Consume at most one per physics step.
    public sealed class InputWindow
    {
        readonly Command[] buffer=new Command[64]; // Moves that came, each at its number modulo 64.
        const long Ahead=128;   // Numbers past the newest one that still count as the next moves.
        const int Patience=5;   // Steps, a tenth of a second, to repeat the last move when none has come. Then the player stands still.
        int highest;            // Newest number accepted.
        int used;               // Number of the move played last.
        int silent;             // Steps in a row without a new move.
        Command last;           // The move played last.
        public Command Newest=>buffer[highest%64]; // The newest move that came, played or not. Its number is 0 before any did.
        public void Push(Command c)
        {
            // A number far ahead of the rest is a stray while this player is being heard. After Patience steps without a move it is where
            // they are now: they keep counting while packets are lost, or while this game stands still and counts no steps itself.
            // Skipping ahead gives nobody extra moves, because Take still plays one a step.
            if (!c.Valid || c.Seq<=used || silent<=Patience && c.Seq>highest+Ahead+silent) return;
            highest=Math.Max(highest,c.Seq);
            if (c.Seq>=buffer[c.Seq%64].Seq) buffer[c.Seq%64]=c; // A move that comes over a second late must not replace a newer one.
        }
        public Command Take()
        {
            if (highest==used)
            {
                if (++silent>Patience) return new Command{Yaw=last.Yaw,Pitch=last.Pitch,HandYaw=last.HandYaw,HandPitch=last.HandPitch,Drawn=last.Drawn};
                var repeated=last; repeated.Keys &= ~Buttons.Jump; return repeated;
            }
            silent=0;
            used=Math.Max(used,highest-5);
            do {used++;} while (used<highest && buffer[used%64].Seq!=used);
            return last=buffer[used%64];
        }
    }
}
