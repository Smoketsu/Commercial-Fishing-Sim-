using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The way out for somebody who can't free themselves. The host puts them on the nearest clear deck, on every trip and in port.
    // Whatever they hold stays in their hands. A crewmate they carry comes along.
    public sealed partial class Watch
    {
        const int longFall=250;                      // Ticks (5 s) in the air without coming down. A throw from above the highest roof takes under 4.
        const int longStuck=150;                     // Ticks (3 s) without room for a step any way, even crouched.
        readonly int[] stuck=new int[6];             // Ticks that each crew slot has been like that without a break. A new player in it starts at 0.
        readonly bool[] stuckAir=new bool[6];        // Whether those were in the air. Going from the one to the other starts again.
        public Action<string> Log;                   // Gets a line each time it acts, with the place, so that the place can be mended. The game sets it.

        // At sea, straight after the crew member in slot i moved. f: the hull now. True when they were put somewhere else.
        bool Unstick(int i,Frame f)
        {
            ref var s=ref Crew[i];
            if(s.Mode==Mode.Air && Kraken.Stage==KrakenStage.Flight){stuck[i]=0;return false;} // Thrown by the kraken, everybody is in the air for up to 10 s.
            bool air=s.Mode==Mode.Air;               // Otherwise on their feet, or something else that ends by itself.
            if(!Overdue(i,air,s.Mode==Mode.Deck && Motor.Wedged(s.Pos,Cargo,Fitted)))return false;
            V from=air?f.Local(s.Pos):s.Pos,to=from; // Deck metres.
            if(!Deck.Big)to.Y=0;                     // Tin Minnow has one floor.
            if(!Motor.FindFooting(ref to,Cargo,Fitted))to=Deck.Spawn(i);
            byte brace=s.Braced;                     // Whoever holds on keeps holding on, in case something hits them in this same tick.
            s.Board(to);
            if(!air)s.Braced=brace;
            // What they hold is here from now on. Something later in this tick may knock it out of their hands.
            if(Gnome.Out!=0 && Gnome.Body.Mode==ToteMode.Held && Gnome.Body.Owner==s.Id)Gnome.Body.Point=Tote.Hand(s,Cargo);
            if(Ship!=null)Ship.Plant.Crew[i].Pos=to+V.UnitZ*HeronHull.Mid;
            Report(air?"in the air":"on deck",from,to);
            return true;
        }
        // In port, the same after Quayside.Step. hull: the moored boat. show: the Blue Heron is on display.
        public void UnstickAshore(int i,Frame hull,bool show)
        {
            ref var s=ref Crew[i];
            bool ashore=s.Mode==Mode.Ashore,air=ashore && s.Velocity.Y!=0;
            if(!Overdue(i,air,ashore && !air && Quayside.Wedged(s.Pos,hull,show)))return;
            V from=s.Pos;                            // World metres.
            Quayside.Place(ref s,Quayside.Spot(i));
            Report(air?"in the air in port":"in port",hull.Local(from),hull.Local(s.Pos));
        }
        // Counts this tick for slot i. air: they are falling. wedged: they have no room for a step.
        bool Overdue(int i,bool air,bool wedged)
        {
            if(air!=stuckAir[i])stuck[i]=0;
            stuckAir[i]=air;
            stuck[i]=air || wedged?stuck[i]+1:0;
            if(stuck[i]<(air?longFall:longStuck))return false;
            stuck[i]=0;
            return true;
        }
        // from, to: deck metres of the crewed boat.
        void Report(string where,V from,V to)=>Log?.Invoke(FormattableString.Invariant(
            $"[Stuck] {Deck.Boat}: somebody was stuck {where} at {from.X:0.00}, {from.Y:0.00}, {from.Z:0.00} and is now at {to.X:0.00}, {to.Y:0.00}, {to.Z:0.00}"));
    }
}
