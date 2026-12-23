using System;
namespace Minnow
{
    // Receive up to three overlapping commands per packet. Consume at most one per physics step.
    public sealed class InputWindow
    {
        readonly Command[] buffer=new Command[64];
        int highest, used, silent;
        Command last;
        public void Push(Command c)
        {
            // The client keeps numbering moves while packets are lost. Allow one
            // additional sequence per silent host step, never extra simulation steps.
            if (!c.Valid || c.Seq<=used || (long)c.Seq>highest+128L+silent) return;
            highest=Math.Max(highest,c.Seq);
            buffer[c.Seq%64]=c;
        }
        public Command Take()
        {
            if (highest==used)
            {
                if (++silent>5) return new Command{Yaw=last.Yaw,Pitch=last.Pitch,HandYaw=last.HandYaw,HandPitch=last.HandPitch};
                var repeated=last; repeated.Keys &= ~Buttons.Jump; repeated.Drawn=0; return repeated;
            }
            silent=0;
            used=Math.Max(used,highest-5);
            do {used++;} while (used<highest && buffer[used%64].Seq!=used);
            return last=buffer[used%64];
        }
    }
}
