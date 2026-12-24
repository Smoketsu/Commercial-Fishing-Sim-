using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The garden gnome from the sea junk, off the roof and in play. The host owns it. Guide: Docs/Sea-Junk.md.
    // It flies, bounces and slides as the fish crate does, so its body is a Tote.
    public struct Gnome
    {
        public byte Out;             // 1 when it is off the roof. The rest means nothing before that.
        public Tote Body;            // Where it is, who holds it, and how it moves.
        public ulong Safe;           // Who it cannot hit just after it left their hands or their head.
        public ulong Struck;         // Who it hit last,
        public byte Hits;            // and a number that rises with every hit.
        public ushort Idle;          // Ticks it has been lying or floating about.
    }

    public static class GnomeToss
    {
        public const int Roof=(int)JunkPrize.Gnome;  // Its place in the row on the roof, and its bit in Junk.Kept.
        public const float High=6.5f,Near=1.5f;      // Metres from the eyes to the roof, and from the feet to one on deck, to take it.
        public const float Coming=7;                 // Metres from which a flying one can be caught.
        public const float Force=9.5f,Loft=9;        // Speed of a throw, m/s, and degrees it goes above where they look.
        public const float Wide=.48f,Hurts=2.5f;     // Metres from the middle of a person that still hit, and the slowest hit, m/s.
        public const int Clear=30;                   // Ticks for which it cannot hit the one it just left.
        public const int Grasp=30;                   // Ticks that pressing the key early still catches it.
        public const int Swim=100,Alone=2500;        // Ticks in the water, and lying on deck, until it stands on the roof again. Nobody knows how.

        // What this person can do about the gnome. free: on their feet with empty hands. opened: it is only just coming out of a box.
        public static bool Offer(Gnome g,Junk j,Sailor s,Frame hull,bool free)
        {
            if((j.Kept>>Roof&1)==0 || !free || s.Mode!=Mode.Deck || j.Phase==JunkPhase.Opened && j.Prize==JunkPrize.Gnome)return false;
            if(g.Out==0)                             // On the roof: look up at it from the open deck. The disco ball stands beside it.
            {
                float aim=SeaJunk.Facing(Roof,s,hull,High);
                return aim>SeaJunk.Aim && !(Disco.Offer(j,s,hull,free) && SeaJunk.Facing(Disco.Roof,s,hull,High)>aim);
            }
            if(g.Body.Mode==ToteMode.Flight)return g.Safe!=s.Id && V.Distance(hull.Local(g.Body.Point),s.Pos+V.UnitY)<Coming;
            return g.Body.Mode==ToteMode.Deck && V.Distance(g.Body.Point,s.Pos)<Near;
        }
        // Whether E is for the gnome even beside a job that wants it too: they look right at it, or down at it on the deck.
        public static bool Meant(Gnome g,Sailor s,Frame hull)=>
            g.Out==0?SeaJunk.Facing(Roof,s,hull,High)>SeaJunk.Sure:V.Dot(V.Normalize(hull.World(g.Body.Point)-hull.World(s.Pos+V.UnitY*1.6f)),SeaJunk.Look(s,hull))>SeaJunk.Aim;
        public static string Prompt(Gnome g)=>g.Out==0?"E  Take the gnome":g.Body.Mode==ToteMode.Flight?"E  Catch":"E  Pick up the gnome";
        public const string Holding="LMB  Throw the gnome     G  Put down";
    }

    public sealed partial class Watch
    {
        public Gnome Gnome;
        readonly int[] grasped={-99,-99,-99,-99,-99,-99}; // junkTick at which each crew place last reached out to catch it.
        int gnomeFlight;                             // Ticks since it left somebody.

        // The wish of player id. False when they cannot do it now.
        public bool ActGnome(ulong id,JunkAct act,Frame hull)
        {
            int i=id==0?-1:Find(id);
            if(i<0)return false;
            if(act==JunkAct.Toss)
            {
                if(Crew[i].Hands!=HandPose.Gnome || Gnome.Body.Owner!=id || Crew[i].Mode!=Mode.Deck)return false;
                var s=Crew[i];Gnome.Body.Point=Tote.Hand(s,Cargo);
                float up=Math.Clamp(-s.Pitch+GnomeToss.Loft,-60,75)*MathF.PI/180;
                PutGnome(i,hull,GnomeToss.Force*(Motor.Wish(new Command{Yaw=s.Yaw,Z=1})*MathF.Cos(up)+V.UnitY*MathF.Sin(up)));
                return true;
            }
            if(act!=JunkAct.Take || !JunkFree(i) || !GnomeToss.Offer(Gnome,Junk,Crew[i],hull,true))return false;
            if(Gnome.Out!=0 && Gnome.Body.Mode==ToteMode.Flight){grasped[i]=junkTick;return true;} // Whether they catch it is up to the gnome.
            HoldGnome(i);
            return true;
        }
        void HoldGnome(int i)
        {
            Release(Crew[i].Id);
            Gnome.Out=1;Gnome.Idle=0;
            Gnome.Body=new Tote{Mode=ToteMode.Held,Owner=Crew[i].Id,Revision=Gnome.Body.Revision+1,Point=Tote.Hand(Crew[i],Cargo)};
            Pose(i,HandPose.Gnome,0);
            JunkChange++;
        }
        // It leaves the hands of crew place i. push: on top of their own speed, deck axes, m/s.
        void PutGnome(int i,Frame hull,V push)
        {
            if(i<0 || Gnome.Out==0 || Gnome.Body.Mode!=ToteMode.Held || Gnome.Body.Owner!=Crew[i].Id)return;
            Gnome.Body.Velocity=deckMotion[i];
            Gnome.Body.Release(hull,push);
            Gnome.Safe=Crew[i].Id;gnomeFlight=0;
            if(Crew[i].Hands==HandPose.Gnome)CancelHands(i);
            JunkChange++;
        }
        void GnomeHome(){int hits=Gnome.Hits;Gnome=new Gnome{Hits=(byte)hits,Body=new Tote{Revision=Gnome.Body.Revision+1}};JunkChange++;}

        // Host, once per tick at sea after the crew have moved. was, now: the hull before and after this tick.
        void StepGnome(Frame was,Frame now,ISea sea)
        {
            if(Gnome.Out==0)return;
            ref Tote b=ref Gnome.Body;
            if(b.Mode==ToteMode.Held)
            {
                int i=Find(b.Owner);
                if(i<0){b.Release(now,V.Zero);JunkChange++;return;}
                if(Crew[i].Mode!=Mode.Deck || Crew[i].Partner!=0){PutGnome(i,now,V.Zero);return;}
                b.Point=Tote.Hand(Crew[i],Cargo);Crew[i].Hands=HandPose.Gnome; // The big boats' own work clears full hands every tick.
                return;
            }
            var mode=b.Mode;V from=was.Local(b.World(was)),speed=b.Velocity;
            b.Step(was,now,sea,Cargo);
            if(mode==ToteMode.Flight)
            {
                gnomeFlight++;
                Meet(from,b.OnHull?b.Point:now.Local(b.Point),V.Transform(speed-now.At(now.World(from)),System.Numerics.Quaternion.Conjugate(now.Rotation)),now);
            }
            if(b.Mode!=mode){Gnome.Idle=0;JunkChange++;return;}
            if(mode==ToteMode.Flight?gnomeFlight>1000:++Gnome.Idle>(mode==ToteMode.Floating?GnomeToss.Swim:GnomeToss.Alone))GnomeHome();
        }
        // Does it reach somebody on its way from a to b, deck metres? speed: how fast it moves over the deck, m/s.
        void Meet(V a,V b,V speed,Frame hull)
        {
            if(speed.Length()<GnomeToss.Hurts)return;
            for(int i=0;i<6;i++)
            {
                ref Sailor s=ref Crew[i];
                if(s.Id==0 || !s.Local || s.Mode==Mode.Down || s.Mode==Mode.Ghost || s.Id==Gnome.Safe && gnomeFlight<GnomeToss.Clear)continue;
                V path=Fishery.Flat(b-a),to=Fishery.Flat(s.Pos-a);
                float t=path.LengthSquared()<1e-6f?0:Math.Clamp(V.Dot(to,path)/path.LengthSquared(),0,1); // Where on the way it is nearest.
                V at=V.Lerp(a,b,t);
                if(Fishery.Flat(at-s.Pos).Length()>GnomeToss.Wide || at.Y<s.Pos.Y-.2f || at.Y>s.Pos.Y+s.Height+.2f)continue;
                if(JunkFree(i) && (junkTick-grasped[i]<=GnomeToss.Grasp || s.Hands==HandPose.Ready) &&
                    V.Dot(Motor.Wish(new Command{Yaw=s.Yaw,Z=1}),Fishery.Flat(speed))<0){HoldGnome(i);return;} // Not with their back to it.
                Gnome.Struck=Gnome.Safe=s.Id;Gnome.Hits++;gnomeFlight=0;JunkChange++;
                ref Tote body=ref Gnome.Body;
                body.Point=hull.World(at);body.Mode=ToteMode.Flight;body.Revision++;
                body.Velocity=hull.At(body.Point)+hull.Direction(Fishery.Flat(speed)*-.25f+V.UnitY*2.4f); // It bounces off.
                if(!Pranks || s.Mode!=Mode.Deck || s.Protected>0 || s.Braced!=0)return; // Only a bump on the head.
                Release(s.Id);s.KnockDown();
                return;
            }
        }
    }
}
