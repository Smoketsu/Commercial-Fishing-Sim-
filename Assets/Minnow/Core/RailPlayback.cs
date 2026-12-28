using System;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // One per visible rail, outside the snapshot. Interpolate between observations,
    // never advance through a bite, landing or transfer without host confirmation.
    public struct RailPlayback
    {
        Rod previous;
        bool seen;
        float phaseTime,rotation,crankSpeed,visualTime;
        int lastClock;
        public V Point { get; private set; }
        public float Age { get; private set; }
        public float Turns=>rotation;
        public bool BiteStarted { get; private set; }
        public bool OwnerMark { get; private set; }
        public float Drag { get; private set; }
        float height;
        // Loose line as shown and heard, metres. An eased reel gives a running fish more line than it takes, but that fish is still
        // pulling. So in a run the first RunSlack metres count as tight. The on-screen hint also waits longer in a run, see FightGuide.
        const float RunSlack=.9f;
        public float Slack { get; private set; }
        // How hard the fish pulls on this rod right now, 0 to 1. A loose line passes nothing on, a loaded one the most.
        // The pose, the view and the reel sound all follow it, so they jerk together.
        public float Tug { get; private set; }
        public Q Swim { get; private set; }
        public Disturbance Splash { get; private set; }
        V impact;
        float strength,impactTime,verticalSpeed,heading,pull;
        public float Depth { get; private set; }
        // Boost reflected light on submerged scales. Preserve the dark back,
        // the surface occlusion and the normal palette when lifted aboard.
        public float ScaleLight=>previous.Phase==RodPhase.Fighting ?
            1+RodMotion.Ramp(Depth/.15f)*(1-RodMotion.Ramp((Depth-.72f)/.95f))*
            (2.1f+.8f*MathF.Abs(MathF.Sin(Age*5.6f))):1;
        public float Wake=>previous.Phase==RodPhase.Fighting ?
            1-RodMotion.Ramp((MathF.Abs(Depth)-.03f)/.31f):0;
        // Drawn and heard only, never part of the fight. A hooked fish shakes its head, so the rod is pulled in jerks.
        // RunBeat, TapBeat, NodBeat: ticks from one jerk to the next in a run, just before one, and the rest of the time.
        const int RunBeat=13,TapBeat=10,NodBeat=31;
        // How hard the fish pulls on the rod, 0 to 1. m: the fish's move. later: seconds since its Tick, so the jerk is smooth between ticks.
        static float Jerks(FishMove m,float later)
        {
            int since=m.Running ? m.Tick-m.Start:m.Warning ? m.Tick-m.Start+20:m.Tick; // Ticks since this kind of jerks began.
            int beat=m.Running ? RunBeat:m.Warning ? TapBeat:NodBeat;
            float t=since%beat*Motor.Dt+later; // Seconds since the last jerk began.
            float jerk=RodMotion.Ramp(t/.06f)*MathF.Exp(-9*Math.Max(0,t-.06f)); // Up in .06 s, mostly gone .25 s later.
            if(!m.Running)return (m.Warning ? .35f:.22f)*jerk;
            float hit=since<RunBeat ? 1:since/beat%2==1 ? .7f:.9f; // The first jerk of a run is the hardest.
            return Math.Clamp(m.Power/1.22f*(.3f+.7f*hit*jerk),0,1); // .3: the steady pull under the jerks. 1.22: the largest Power.
        }
        public RodMotion Sample(Rod rod,int rail,int clock,float delta,bool local,bool reel,float pitch=0)
        {
            bool restart=!seen || clock<lastClock || clock-lastClock>12;
            bool changed=restart || rod.Phase!=previous.Phase || rod.Fish!=previous.Fish;
            // One edge per observed take. A later grip, repeated sample or join
            // can still see the submerged float, but cannot fire the ratchet again.
            bool dip=rod.Phase==RodPhase.Dip && !restart && previous.Phase==RodPhase.Waiting;
            BiteStarted=dip && local;
            if(changed) OwnerMark=BiteStarted;
            if(!local || previous.Owner!=rod.Owner) OwnerMark=false;
            if(restart) rotation=0;
            // Fill gaps between snapshots at render rate. Stop after two ticks during a stall.
            float sample=clock*Motor.Dt;
            float now=visualTime=changed ? sample:Math.Clamp(visualTime+delta,sample,sample+2*Motor.Dt);
            if(changed)
            {
                phaseTime=now-(restart || (rod.Phase==RodPhase.Dip && !dip) ? 1:0);
                crankSpeed=0;
            }
            // Winding is distinct from inward motion. A fish may approach the boat
            // while the angler is letting out line, or stay put while taking up slack.
            crankSpeed=rod.Owner!=0 && rod.Phase==RodPhase.Fighting &&
                (local ? reel:rod.Winding!=0) ? 1.4f:0;
            if(clock!=lastClock || now<sample+2*Motor.Dt)
                rotation=(rotation+Math.Clamp(delta,0,.08f)*crankSpeed)%1;
            Point=changed || !rod.Fishing ? rod.Point:
                V.Lerp(Point,rod.Point,1-MathF.Exp(-27*delta));
            float priorAge=Age;
            Age=rod.Phase==RodPhase.Dip || rod.Phase==RodPhase.Alongside || rod.Phase==RodPhase.Broken ?
                now-phaseTime:RodMotion.Age(rod,rail)+(now-sample);
            float mix=changed ? 1:1-MathF.Exp(-18*delta);
            height+=(FishFight.Height(pitch)-height)*mix;
            if(changed || rod.Phase!=RodPhase.Fighting) Drag=0;
            else if(clock>lastClock)
                Drag=Math.Clamp((rod.Payout-previous.Payout)/((clock-lastClock)*Motor.Dt),0,2.5f);
            Slack+=(MathF.Max(0,rod.Slack-(rod.Surge ? RunSlack:0))-Slack)*mix;
            pull+=(rod.Pull-pull)*mix;
            float tug=rod.Phase!=RodPhase.Fighting ? 0:Jerks(new FishMove(rod),now-sample)*
                (1-RodMotion.Ramp(Slack/.45f))*(.65f+.35f*Math.Clamp(rod.Tension,0,1));
            Tug+=(tug-Tug)*(restart ? 1:1-MathF.Exp(-45*delta));
            Depth+=(rod.Depth-Depth)*mix;
            if(changed) verticalSpeed=0;
            else if(clock>lastClock)
                verticalSpeed=(rod.Depth-previous.Depth)/((clock-lastClock)*Motor.Dt);
            float diff=(rod.Heading-heading+540)%360-180;
            heading=changed ? rod.Heading:(heading+diff*mix+360)%360;
            float sweep=0;
            float pitchDown=Math.Clamp(verticalSpeed*.22f,-.6f,.6f);
            float bank=Math.Clamp(-diff*.006f,-.55f,.55f);
            if(rod.Phase==RodPhase.Fighting)
            {
                // A hooked mackerel rolls onto its flank as it changes tack.
                // Anchor the mouth to the line. In the top few centimetres the
                // tail can kick clear while the head is still underwater.
                float shallow=1-RodMotion.Ramp((Depth-.06f)/.30f);
                float flash=.5f+.5f*MathF.Sin(7.2f*Age+rail);
                float turn=MathF.Tanh(pull*4);
                bank+=turn*(.42f+.47f*flash)+shallow*.68f*MathF.Sin(Age*8.4f+rail);
                bank=Math.Clamp(bank,-1.42f,1.42f);
                sweep=shallow*.96f*MathF.Sin(5.9f*Age+rail+.85f);
                pitchDown+=shallow*(.26f+.39f*flash);
            }
            var swim=Q.CreateFromYawPitchRoll(heading*.0174533f+sweep,pitchDown,bank);
            Swim=changed ? swim:Q.Slerp(Swim,swim,mix);

            bool entry=rod.Phase==RodPhase.Fighting && !changed &&
                ((previous.Depth>0 && rod.Depth<=0) || (previous.Depth<=0 && rod.Depth>0));
            bool cast=rod.Phase==RodPhase.Waiting && Age>=RodMotion.Impact &&
                (changed ? Age<RodMotion.Impact+.08f:priorAge<RodMotion.Impact);
            if(restart || !rod.Fishing || (changed && rod.Phase==RodPhase.Waiting)) strength=0;
            if(cast || entry || dip ||
                (!restart && changed && rod.Phase==RodPhase.Fighting && Age<.09f && strength==0))
            {
                impact=rod.Point+V.UnitY*rod.Depth;
                impactTime=cast ? now-(Age-RodMotion.Impact):now;
                strength=dip ? 1.35f:cast ? .7f:entry ? (rod.Surge ? 1.24f:1):.5f;
            }
            Splash=new Disturbance(impact,now-impactTime,strength);
            previous=rod;
            lastClock=clock;
            seen=true;
            return new RodMotion(rod.Phase,Age,now,rod.Tension,rotation,rod.Surge,pull,Slack,height,rod.Warning,Tug);
        }
    }
}
