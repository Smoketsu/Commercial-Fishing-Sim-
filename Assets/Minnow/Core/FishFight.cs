using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Host-only, one constrained swimmer per hooked rail. The socket is the gameplay
    // anchor so the camera, hand pose and view distance never alter the line budget.
    public static class FishFight
    {
        const float Dt=Motor.Dt;
        static V Flat(V v)=>Fishery.Flat(v);
        static V Unit(V v,V fallback)=>v.LengthSquared()>.00001f ? V.Normalize(v):fallback;
        static float Clamp(float x)=>Math.Clamp(x,0,1);

        public static void Step(ref Rod rod,int rail,Frame hull,Command cmd,ISea sea,int lightTouch=0)
        {
            V socket=hull.World(Deck.Socket(rail));
            V outside=Unit(Flat(hull.Direction(rail<3 ? -V.UnitX:V.UnitX)),V.UnitX);
            V away=Unit(Flat(rod.Point-socket),outside);
            V across=V.Cross(V.UnitY,away);
            V aim=Unit(Flat(hull.Direction(Motor.Wish(new Command{Z=1,Yaw=cmd.Yaw}))),outside);
            bool ease=cmd.Has(Buttons.Ease), wind=cmd.Has(Buttons.Reel) && !ease;
            rod.Winding=(byte)(wind ? 1:0);
            // Alternate the first jink. Swim in towards the hull between the dive and
            // the run. Near the rail the fish has less room to dive or cross the line.
            float t=rod.Timer*Dt, cycle=(rod.Timer%200)*Dt;
            float phase=(rod.Fish%11)*.31f;
            float room=Clamp((rod.Payout-2.25f)/3);
            float cross=Sin(PI*t+phase)*((rod.Fish&1)==0 ? -1:1);
            float sideways=cross*(rod.Surge ? 2.95f:1.95f)*(.42f+.58f*room);
            float sprint=rod.Surge ? 1.46f:cycle>1.25f && cycle<2.15f ? -1.35f:.34f;
            V free=rod.Point+(across*sideways+away*sprint)*Dt;

            // A rising fish can briefly clear the surface. The same sample anchors
            // both the underwater mouth and any disturbance, even on a swell.
            float surface=sea.Height(free);
            float wave=Sin(PI*cycle-.93f);
            float target=room*(.52f+.82f*wave+.1f*Sin(6*t+phase))+.055f;
            float depth=rod.Depth+Math.Clamp(target-rod.Depth,-2.45f*Dt,2.15f*Dt);
            float drop=socket.Y-surface;
            float bearing=V.Dot(aim,across);
            float opposition=rod.Owner==0 ? 0:Clamp(.65f*(1-V.Dot(aim,away))-.5f*bearing*cross);
            float rate=wind ? -2.35f+.51f*opposition : ease ? 1.18f:0;
            // Drag pays out during a run. Easing adds real line, even with no load.
            if(rod.Surge) rate+=.83f;
            rod.Payout=Math.Clamp(rod.Payout+rate*Dt,.85f,32);

            free.Y=surface-depth;
            float excess=V.Distance(socket,free)-rod.Payout;
            float force=Math.Clamp(excess/Dt,0,7);
            // Stress from an outward run, a deep dive and boat separation is felt only
            // after taking up slack. A crosswise rod slows winding and loads the blank.
            float effort=rod.Surge ? (wind ? .76f:ease ? -.56f:.03f) :
                wind ? -.20f:ease ? -.66f:-.37f;
            float stress=excess<-.02f ? -.88f:effort+force*.125f+opposition*.24f;
            rod.Tension=Max(.025f,rod.Tension+stress*Dt);
            if(rod.Tension>=1+.05f*lightTouch) {rod.Clear(RodPhase.Broken);return;}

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
            float side=rod.Owner==0 ? 0:V.Dot(V.Cross(V.UnitY,aim),direction);
            float pull=(side*1.35f+sideways*.18f)*Clamp(1-rod.Slack/.5f);
            rod.CrossPull=(sbyte)Round(127*Math.Clamp(pull,-1,1));
            rod.Point=next;
            // Wrap at a whole number of fight cycles without replaying the strike.
            rod.Timer=(ushort)(rod.Timer==59999 ? 400:rod.Timer+1);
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
