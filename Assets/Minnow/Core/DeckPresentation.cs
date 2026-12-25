using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Pure, local presentation policy. Does not advance Watch or the ship.
    public static class DeckDisplay
    {
        public static bool Continuous(int previous,int tick,int epoch,int nextEpoch)=>
            previous>0 && tick>previous && tick-previous<=25 && epoch==nextEpoch;
        public static bool AudibleRadio(bool radio,bool muted,float level,float until,float now)=>
            radio && !muted && level>0 && until>now;
        public static bool OwnBite(ulong actor,Rod before,Rod after)=>
            actor!=0 && before.Owner==actor && after.Owner==actor &&
            before.Phase==RodPhase.Waiting && after.Phase==RodPhase.Dip;
        public static int Eta(Frame f)=>Eta(f,out _);
        public static int Eta(Frame f,out float raw)
        {
            var offset=Harbor.Offset(f);
            float distance=offset.Length();
            float closing=V.Dot(offset,f.Velocity)/Math.Max(.1f,distance);
            raw=Harbor.Inside(f) || closing<=.25f ? -1:distance/closing+15;
            return (int)MathF.Ceiling(raw);
        }
        // Seconds a straight run to the berth and docking would take, or 0 when already there. cruise: her planning speed in metres a second.
        // Closing faster than that shortens it. A slow drift does not make it longer, because the crew can still use the engine.
        public static float Home(Frame f,float cruise)
        {
            var offset=Harbor.Offset(f);
            float distance=offset.Length();
            float closing=V.Dot(offset,f.Velocity)/Math.Max(.1f,distance); // Metres a second toward the berth.
            return Harbor.Inside(f)?0:distance/Math.Max(cruise,closing)+15;
        }
        public static string SpeedText(Frame f,int rank)
        {
            float speed=Harbor.Speed(f),limit=Harbor.DockLimit(rank);
            if(speed<limit && MathF.Round(speed,2)>=MathF.Round(limit,2))return $"< {limit:F1} kn";
            return $"{speed:F2} kn";
        }
        public static int Estimate(CatchHold h)=>Harbor.Secured(h)+Harbor.Price(h.CurrentCents,false);
        public static string Side(Frame hull,V person)=>hull.Local(person).X<0 ? "left":"right";
        public static int Arrow(float right,float ahead)=>
            (8+(int)MathF.Round(MathF.Atan2(right,ahead)*4/MathF.PI))%8;
        public static DeckLayout.Box Meter(float width,float height)
        {
            const float size=FightDial.Size*FightDial.Scale;
            return new DeckLayout.Box(FightDial.Left(width,height)-28,FightDial.Top(width,height)-4,size+32,size+8);
        }
        public static float Scale(float width,float height,float preference)=>
            MathF.Min(width/1120,MathF.Min(height/685,height/850*Math.Clamp(preference,.9f,1.24f)));
        public static bool Free(Sailor s,Fishery fish,ulong tote,ulong ring)=>
            !fish.Busy(s.Id) && CrewRules.Available(s,tote,ring);
        public static bool OfferService(Sailor s,bool available,bool rescue,Danger risk,bool hatch)=>
            !rescue && available && risk.Enabled!=0 && risk.End==Loss.None && hatch && Danger.AtLocker(s.Pos);
        public static float EaseCutoff(float outdoor,float indoor,float room,float under)=>
            (outdoor+(indoor-outdoor)*room)*(1-under)+710*under;
        public static float Ease(float from,float to,float dt,float time)=>
            to+(from-to)*MathF.Exp(-dt/time);
    }

    // Listen to the displayed 0.9.4 linkage. Its lateral travel is 0..0.668 m.
    // A single direction edge starts a stroke. Never infer motion from rain.
    public struct BladeMotion
    {
        bool primed;
        int direction;
        float last;
        public int Observe(float x,float dt)
        {
            float dx=x-last;
            last=x;
            if(!primed || dt>.12f || MathF.Abs(dx)>.2f)
            {
                primed=true;direction=0;
                return 0;
            }
            if(MathF.Abs(dx)<.0001f)return 0;
            int sign=dx>0?1:-1;
            if(direction==sign)return 0;
            direction=sign;
            // Ignore mid-stroke joins and resets to the parked position.
            return (sign>0?x<.06f:x>.608f)?sign:0;
        }
    }

    public struct DeckMix
    {
        public float Drive,Room,Under,Duck;
        public float RadioGain=>1-.438f*Duck;
        public float Outside=>(1-.64f*Room)*(1-.79f*Under);
        // Structure-borne knocks survive the doorway more than spray and wind.
        public float HullGain=>(1-.45f*Room)*(1-.79f*Under);
        public float HullCutoff=>DeckDisplay.EaseCutoff(18000,1250,Room,Under);
        public float BlockGain=>.28f+.15f*Drive+.135f*Room;
        public float ExhaustGain(float load)=>(.046f+.32f*load)*(1-.29f*Room);
        public float WindHowl(float storm,float air)=>storm*storm*(.32f+.16f*air)*Outside*RadioGain;
        public float Roof(float storm)=>storm*(.095f+.195f*Room)*(1-Under)*RadioGain;
        public float Pane(float storm,float wash)=>storm*(.075f+.122f*Room)*(1+.68f*Math.Clamp(wash,0,1))*(1-Under)*RadioGain;
        public float BladeGain=>(.045f+.307f*Room)*(1-Under)*RadioGain;
        public float Pitch=>(.76f+.86f*Drive);
        public void Step(float dt,float lever,bool red,float enclosure,bool submerged,bool talking)
        {
            Drive=DeckDisplay.Ease(Drive,MathF.Abs(lever)*(red?.62f:1),dt,.32f);
            Room=DeckDisplay.Ease(Room,enclosure,dt,.23f);
            Under=DeckDisplay.Ease(Under,submerged?1:0,dt,.09f);
            Duck=DeckDisplay.Ease(Duck,talking?1:0,dt,talking?.052f:.43f);
        }
    }

    // Fixed storage for IMGUI reservations, including anchors owned by other presenters.
    public sealed class DeckLayout
    {
        public struct Box
        {
            public float X,Y,W,H;
            public Box(float x,float y,float width,float height){X=x;Y=y;W=width;H=height;}
            public bool Meets(Box r)=>X<r.X+r.W+4 && X+W+4>r.X && Y<r.Y+r.H+4 && Y+H+4>r.Y;
        }
        readonly Box[] slots=new Box[64];
        public int Count {get;private set;}
        public float Width {get;private set;}
        public float Height {get;private set;}
        public Box At(int i)=>slots[i];
        public void Begin(float w,float h){Width=w;Height=h;Count=0;}
        public void Reserve(Box b){if(Count<slots.Length) slots[Count++]=b;}
        public bool Place(float x,float y,float w,float h,out Box b)
        {
            b=default;
            if(w>Width-24 || h>Height-24 || Count>=slots.Length)return false;
            x=Math.Clamp(x,12,Width-w-12);
            y=Math.Clamp(y,12,Height-h-12);
            for(int j=0;j<=2*(int)(Height/(h+5))+2;j++)
            {
                float top=y+(j%2==0?1:-1)*((j+1)/2)*(h+5);
                if(top<12 || top+h>Height-12)continue;
                var p=new Box(x,top,w,h);
                bool free=true;
                for(int i=0;i<Count;i++)if(slots[i].Meets(p)){free=false;break;}
                if(!free)continue;
                Reserve(b=p);
                return true;
            }
            return false;
        }
    }
}
