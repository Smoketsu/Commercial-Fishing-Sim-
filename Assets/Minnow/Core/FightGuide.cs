using System;

namespace Minnow
{
    // Local guidance only. Both the HUD and the scripted reader use the same
    // hysteresis and only a visible observation, never the host's fight state.
    public enum RodHint { Lower, Raise, Ease, Slack }
    public struct FightGuide
    {
        public RodHint Hint { get; private set; }
        public int Turn { get; private set; }
        int fish;
        bool raise;
        public void Observe(Rod rod,float pitch,float load)
        {
            if(fish!=rod.Fish) {this=default;fish=rod.Fish;}
            if(pitch>=15) raise=true;
            if(pitch<=1) raise=false;
            Turn=Math.Abs(rod.Pull)<.15f ? 0:Math.Sign(rod.Pull);
            if(rod.Slack>(Hint==RodHint.Slack ? (rod.Surge ? .35f:.06f):rod.Surge ? 1.45f:.25f))
                Hint=RodHint.Slack;
            else if(rod.Surge || load>(Hint==RodHint.Ease ? .46f:.72f))
                Hint=RodHint.Ease;
            else Hint=raise ? RodHint.Raise:RodHint.Lower;
        }
        public string Label=>Hint switch
        {
            RodHint.Ease=>"RMB   Ease the drag",
            RodHint.Slack=>"LMB   Reel in slack",
            RodHint.Raise=>"LMB   Reel and raise rod",
            _=>"LMB   Reel and lower rod"
        };
    }
}
