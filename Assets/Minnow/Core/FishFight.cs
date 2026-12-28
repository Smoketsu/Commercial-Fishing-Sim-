using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Rail-local, never serialized. A grip change rebases the input, not the fish.
    public struct FightState
    {
        internal ulong Holder;
        internal float Height,Stroke;
        internal int LooseTicks;
        public float Fatigue {get; internal set;}
    }

    // Every observer can reconstruct the same wind-up without sending a new clock.
    public readonly struct FishMove
    {
        public readonly int Tick,Start,End,Side;
        public readonly float Power,Turn;
        public bool Running=>Tick>=Start && Tick<End;
        public bool Warning=>Tick>=Start-20 && Tick<Start;
        public FishMove(Rod rod)
        {
            int bout=rod.Timer/235;
            Tick=rod.Timer%235;
            uint seed=unchecked((uint)(rod.Fish*73856093+rod.Bait*19349663+bout*83492791));
            seed=unchecked((seed^(seed>>16))*0x45d9f3bu);
            seed^=seed>>16;
            Start=91+(int)(seed%58);
            End=Start+49+(int)((seed>>8)%31);
            Side=((rod.Fish+bout)&1)==1 ? 1:-1;
            Power=.83f+((seed>>16)%40)*.01f;
            Turn=35+(seed>>24)%24;
        }
        // Drawn and heard only, never part of the fight. A hooked fish shakes its head, so the rod is pulled in jerks.
        // RunBeat, TapBeat, NodBeat: ticks from one jerk to the next in a run, just before one, and the rest of the time.
        const int RunBeat=13,TapBeat=10,NodBeat=31;
        // How hard the fish pulls on the rod, 0 to 1. later: seconds since Tick, so the jerk is smooth between ticks.
        public float Tug(float later)
        {
            int since=Running ? Tick-Start:Warning ? Tick-Start+20:Tick;    // Ticks since this kind of jerks began.
            int beat=Running ? RunBeat:Warning ? TapBeat:NodBeat;
            float t=since%beat*Motor.Dt+later;                              // Seconds since the last jerk began.
            float jerk=RodMotion.Ramp(t/.06f)*Exp(-9*Max(0,t-.06f));        // Up in .06 s, mostly gone .25 s later.
            if(!Running)return (Warning ? .35f:.22f)*jerk;
            float hit=since<RunBeat ? 1:since/beat%2==1 ? .7f:.9f;          // The first jerk of a run is the hardest.
            return Math.Clamp(Power/1.22f*(.3f+.7f*hit*jerk),0,1);          // .3: the steady pull under the jerks. 1.22: the largest Power.
        }
    }

    // Host-only, one constrained swimmer per hooked rail. The socket is the gameplay
    // anchor so the camera, hand pose and view distance never alter the line budget.
    public static class FishFight
    {
        const float Dt=Motor.Dt;
        // Demanding fights only. CrankShare: share of reel speed left on a tight line when the
        // rod points straight at the fish, falling to none as the aim goes off. Pumping makes up the rest.
        // MisaimLoad: line load added each second by reeling with the rod pointed fully the wrong way.
        const float CrankShare=.2f,MisaimLoad=.9f;
        // Company: share of a load that reaches the line in the company game. Below 1 leaves a beginner time to ease.
        // LooseLimit: ticks on a loose line before the fish slips the hook, in the company game.
        const float Company=.6f;const int LooseLimit=250;
        static V Flat(V v)=>Fishery.Flat(v);
        static V Unit(V v,V fallback)=>v.LengthSquared()>.00001f ? V.Normalize(v):fallback;
        static float Clamp(float x)=>Math.Clamp(x,0,1);

        // Pitch is positive down. The working sweep stays between level and the water.
        public static float Height(float pitch)=>Clamp(1-pitch/16);

        // demanding: the reel alone barely moves a tight line, so the player has to pump and aim.
        // Off by default. The main game turns it on for pollock, and the species practice for every fish but mackerel.
        // species: 0 is the main game's mackerel. company: the line forgives as much as it does with that mackerel. The main game sets it for pollock.
        public static void Step(ref Rod rod,ref FightState state,int rail,Frame hull,Command cmd,ISea sea,int lightTouch=0,StockKind species=0,float size=1,bool atlantic=false,bool demanding=false,bool company=false)
        {
            company|=species==0;
            V socket=hull.World(Deck.Socket(rail));
            V outside=Unit(Flat(hull.Direction(rail<3 ? -V.UnitX:V.UnitX)),V.UnitX);
            V away=Unit(Flat(rod.Point-socket),outside);
            V across=V.Cross(V.UnitY,away);
            V aim=Unit(Flat(hull.Direction(Motor.Wish(new Command{Z=1,Yaw=cmd.Yaw}))),outside);
            bool ease=cmd.Has(Buttons.Ease), wind=cmd.Has(Buttons.Reel) && !ease;
            rod.Winding=(byte)(wind ? 1:0);
            var move=new FishMove(rod);
            float room=Clamp((rod.Payout-2.25f)/3);
            float strength=1-.62f*state.Fatigue;
            float t=move.Tick;
            // Bank before reversing. Telegraph the run 400 ms before drag engages.
            float cross=move.Side*(1-2*RodMotion.Ramp((t-move.Turn)/27)
                +2*RodMotion.Ramp((t-move.Start+21)/24)-RodMotion.Ramp((t-move.End)/24));
            float pace=move.Power*strength;
            if(species!=0)pace*=Math.Clamp(.75f+.25f*size,.82f,1.22f);
            float sideways=cross*(move.Running ? 2.75f:1.76f)*pace*(.38f+.62f*room);
            float approach=RodMotion.Ramp((t-move.Turn)/15)-RodMotion.Ramp((t-move.Start+32)/15);
            float sprint=move.Running ? 1.72f*pace:(.28f-1.52f*approach)*strength;
            if(species==StockKind.Mackerel){
                sprint-=(atlantic?1.44f:2.05f)*approach*strength;
                if(atlantic)sideways*=1.24f;
            }
            if(species==StockKind.Pollock)
            {
                sideways*=atlantic?.43f:.24f;
                sprint=(move.Running ? .92f : -.16f)*pace;
                cross*=.25f;
            }
            V free=rod.Point+(across*sideways+away*sprint)*Dt;
            float surface=sea.Height(free);
            float dive=RodMotion.Ramp(t/23)-RodMotion.Ramp((t-move.Turn)/31);
            float target=room*(-.21f+1.64f*dive+.97f*RodMotion.Ramp((t-move.Start+14)/30)
                -.56f*RodMotion.Ramp((t-move.End)/26))*pace+.035f;
            if(species==StockKind.Pollock)
            {
                float first=RodMotion.Ramp(t/(34+move.Turn*.25f));
                float second=RodMotion.Ramp((t-move.Start)/39);
                target=room*pace*(atlantic?3.14f*first+1.08f*second:2.25f*first+2.35f*second)*(1-RodMotion.Ramp((t-move.End)/26))+.12f;
            }
            float depth=rod.Depth+Math.Clamp(target-rod.Depth,-2.45f*Dt,2.15f*Dt);
            float drop=socket.Y-surface;
            float side=V.Dot(V.Cross(V.UnitY,aim),away);
            float error=side+.29f*cross;
            float opposition=rod.Owner==0 ? 0:Clamp((Abs(error)-.07f)*1.65f+Max(0,-V.Dot(aim,away)));
            float tracked=1-opposition;

            // Only actual upward travel on a loaded rod buys distance. Lowering
            // without winding gives that line back. Cap lift speed, even on a snapped mouse input.
            float height=Height(cmd.Pitch);
            if(rod.Owner==0 || state.Holder!=rod.Owner)
            {
                state.Holder=rod.Owner;
                state.Height=height;
            }
            float travelUp=Min(height-state.Height,.06f);
            state.Height=height;
            float gain=travelUp>0 && !ease && rod.Slack<.08f && !move.Running ?
                travelUp*1.45f*tracked*Clamp((.86f-rod.Tension)*3):0;
            gain=Min(gain,1.45f-state.Stroke);
            float lower=Min(state.Stroke,Max(0,-travelUp)*1.45f);
            state.Stroke+=gain-lower;
            float rate=wind ? (rod.Slack>.08f ? -3.1f:-2.22f+.87f*opposition-.36f*state.Fatigue):
                ease ? 1.18f:0;
            if(demanding && wind && rod.Slack<=.08f) rate*=CrankShare*tracked;
            if(move.Running) rate+=1.05f*pace;
            rod.Payout=Math.Clamp(rod.Payout+rate*Dt-gain+Max(0,lower-(wind ? .087f:0)),.85f,32);

            free.Y=surface-depth;
            float excess=V.Distance(socket,free)-rod.Payout;
            float force=Math.Clamp((excess-gain)/Dt,0,7);
            // An eased clutch dissipates load. A taut cross-run against the brake
            // still loads a stationary rod, even with the handle released.
            float effort=move.Running ? (wind ? .79f*pace:ease ? -.79f:.17f*pace) :
                wind ? -.32f:ease ? -.82f:-.36f;
            if(species==StockKind.Pollock&&move.Running&&wind)effort+=1.25f*strength;
            if(demanding && wind) effort+=MisaimLoad*opposition;
            float stress=excess<-.02f ? -.91f:effort+force*.123f+
                opposition*(move.Running ? .37f:.17f)*strength;
            if(company && stress>0) stress*=Company;
            rod.Tension=Max(.025f,rod.Tension+stress*Dt+gain*.105f);
            if(rod.Tension>=1+.05f*lightTouch) {rod.Clear(RodPhase.Broken);return;}
            float work=excess<-.02f ? -.035f:move.Running ? .16f:wind ? .055f*tracked:0;
            state.Fatigue=Clamp(state.Fatigue+work*Dt+gain*.08f);

            // A taut line pulls on the swimmer. Keep the mouth outside the gunwale
            // and avoid a negative square root when heave lifts the rail above payout.
            float maxDepth=Sqrt(Max(0,rod.Payout*rod.Payout-.65f*.65f))-drop;
            depth=Max(-.24f,Min(depth,Max(.015f,maxDepth)));
            float vertical=depth+drop;
            float limit=Sqrt(Max(.65f*.65f,rod.Payout*rod.Payout-vertical*vertical));
            V radial=Flat(free-socket);
            float distance=Min(limit,radial.Length());
            V direction=Unit(radial,away);
            V offset=direction*distance;
            float below=V.Dot(offset,outside);
            if(below<.58f)
            {
                V tangent=offset-outside*below;
                offset=outside*.58f+Unit(tangent,V.Zero)*Min(tangent.Length(),Sqrt(limit*limit-.58f*.58f));
            }
            V next=socket+offset-V.UnitY*vertical;
            V travel=Flat(next-rod.Point);
            if(travel.LengthSquared()>1e-6f)
                rod.SwimYaw=unchecked((byte)(int)Round(Atan2(travel.X,travel.Z)*128/PI));
            rod.DepthMm=(short)Round(depth*1000);
            rod.SlackMm=(ushort)Round(Max(0,rod.Payout-V.Distance(socket,next))*1000);
            if(rod.Slack>.55f) state.LooseTicks++;
            else if(rod.Slack<.22f) state.LooseTicks=0;
            if(state.LooseTicks>=(company?LooseLimit:125)) {rod.Clear(RodPhase.Escaped);return;}
            float pull=rod.Owner==0 ? 0:error*1.45f;
            rod.CrossPull=(sbyte)Round(127*Math.Clamp(pull,-1,1));
            rod.Point=next;
            // Wrap at a whole number of fight cycles without replaying the strike.
            rod.Timer=(ushort)(rod.Timer==60159 ? 470:rod.Timer+1);
            if(offset.Length()<=1.34f && depth<.22f && rod.Slack<.12f && wind)
            {
                rod.Phase=RodPhase.Alongside;
                rod.Winding=0;rod.SlackMm=0;
                rod.CrossPull=0;
                rod.DepthMm=0;
                rod.Tension=0;
                rod.Revision++;
            }
        }
    }
}
