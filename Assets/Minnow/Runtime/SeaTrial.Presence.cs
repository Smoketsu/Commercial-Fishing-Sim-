using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly Presence[] tracks=new Presence[6];
        struct Body
        {
            public float landing,impact,entry,strength,wetUntil,nextDrip,phase,weight,swim,effort;
            public float surface,air;
            public Vector3 climbStart;
            public bool hasApproach;
            public bool breath;
            public Stride stride;                            // The walk's phase for the body. The player's own view keeps phase, which never skips.
        }
        readonly Body[] bodies=new Body[6];
        int ownSlot=-1;
        public int ActiveMovementEffects=>effectCount;
        public int WaterEntries {get;private set;}
        bool presenceActive,quietCabin;
        float motion,screenWater;
        Vector3 aimOrigin,aimForward;

        void ClearBody(int i)
        {
            contacts[2*i]=contacts[2*i+1]=default;footing[i]=default;
            bodies[i]=new Body{landing=-10,entry=-10};
            ClearSpray(i);
            for(int j=3*i;j<3*i+3;j++) if(contactSources[j]) contactSources[j].Stop();
            if(ownSlot==i) ownSlot=-1;
        }
        void ClearPresence()
        {
            if(!presenceActive) return;
            presenceActive=false;WaterEntries=0;
            for(int i=0;i<6;i++) {tracks[i]=default;ClearBody(i);}
            SubmergeContacts(false);
            HideSpray();
        }
        void ObservePresence(Snapshot snap)
        {
            if(snap.DayClock<-1 || snap.RecoveryClock.Active || snap.Get(Me).Id==0)
            {
                ClearPresence();
                return;
            }
            presenceActive=true;
            for(int i=0;i<6;i++)
            {
                var s=snap.At(i);
                if(s.Id==0 && tracks[i].Id==0) continue;
                ref var b=ref bodies[i];
                float surface=s.Mode==Mode.Air || Danger.Wet(s.Mode) ? ocean.DisplayHeight(s.Pos):0;
                var cue=tracks[i].Observe(snap.Tick,snap.Epoch,i,s,snap.Hull,surface);
                if((cue&Contact.Reset)!=0) ClearBody(i);
                if(s.Id==0 || s.Mode==Mode.Ghost) continue;
                if(s.Id==Me) ownSlot=i;
                var t=tracks[i];
                float now=Time.time;
                Vector3 point=s.World(snap.Hull).U();
                b.surface=surface;
                if((cue&Contact.Enter)!=0)
                {
                    WaterEntries++;
                    if(s.Id==Me || (eyes.transform.position-point).sqrMagnitude<196)Caption("Splash · "+NameOf(s.Id));
                    b.entry=now;b.strength=t.Impact;b.breath=true;b.wetUntil=0;
                    point.y=surface;
                    Burst(i,point,t.Impact,true,s);
                    Sound(i,FootCue.Splash,point,.34f+.32f*t.Impact,1.12f-.26f*t.Impact);
                }
                if((cue&Contact.Stroke)!=0)
                {
                    var paddle=SurfaceContact.PaddlePoint(s,t.SwimPhase);
                    point=paddle.U();
                    point.y=ocean.DisplayHeight(paddle);
                    Burst(i,point,.24f,false,s);
                    Sound(i,FootCue.Paddle,point,.23f,t.SwimPhase<1 ? 1.07f:.97f);
                }
                if((cue&Contact.Rung)!=0) Sound(i,FootCue.Rung,point,.22f,.91f+.25f*s.Progress);
                if((cue&Contact.Board)!=0)
                {
                    b.wetUntil=now+7;b.nextDrip=now+.32f;
                    Print(i,s,1);
                }
                if((cue&(Contact.Board|Contact.Land))!=0)
                {
                    b.landing=now;
                    b.impact=(cue&Contact.Board)!=0 ? .64f:t.Impact;
                    Sound(i,FootCue.Landing,point,.16f+.31f*b.impact,1.08f-.23f*b.impact);
                }
                if((cue&Contact.Step)!=0)
                {
                    float speed=Mathf.Clamp01(t.Pace/5.6f);
                    var sole=s.Mode==Mode.Ashore?Sole.Cabin:Presence.Surface(s.Pos); // The quay is planked too.
                    Sound(i,(FootCue)sole,point,.12f+.15f*speed,.92f+.13f*speed+.012f*t.Side);
                    if(b.wetUntil>now) Print(i,s,t.Side);
                }
            }
        }

        void BodyFrame()
        {
            float now=Time.time;
            float blend=1-Mathf.Exp(-Time.deltaTime*33);
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);
                var t=tracks[i];
                if(s.Id==0 || s.Id!=t.Id || s.Mode==Mode.Ghost) continue;
                ref var b=ref bodies[i];
                if(t.Pace>0) b.phase=SeaMotion.FollowPhase(b.phase,t.Phase,blend);
                else if(b.weight<.02f) b.phase=0;
                b.stride.Follow(t,blend,b.weight<.02f);
                b.air=Mathf.Lerp(b.air,s.Mode==Mode.Air ? 1:0,1-Mathf.Exp(-Time.deltaTime*13));
                b.swim=SeaMotion.FollowPhase(b.swim,t.SwimPhase,blend);
                b.weight=Mathf.Lerp(b.weight,Mathf.Clamp01(t.Pace/4.1f),t.Pace>0 ? blend:1-Mathf.Exp(-Time.deltaTime*18));
                b.effort=Mathf.Lerp(b.effort,s.Mode==Mode.Swim ? Mathf.Clamp01(Fishery.Flat(s.Velocity).Length()/2.45f):0,blend);
                Vector3 p=s.World(display.Hull).U();
                if(Danger.Wet(s.Mode))
                {
                    if(b.breath && now-b.entry>.39f && p.y+1.59f>b.surface)
                    {
                        b.breath=false;
                        Sound(i,FootCue.Breath,p,.24f);
                    }
                }
                else b.breath=false;
                if(now<b.wetUntil && s.Mode==Mode.Deck && now>=b.nextDrip)
                {
                    b.nextDrip=now+.37f+(7-(b.wetUntil-now))*.23f;
                    Sound(i,FootCue.Drip,p,.022f*(b.wetUntil-now),.86f+.18f*Mathf.Repeat(now,1));
                }
            }
        }

        float HullTilt(Sailor s)
        {
            if(s.Mode==Mode.Down || s.Mode==Mode.Stagger) return 0;
            return Presence.Comfort(roll,Presence.Surface(s.Pos)==Sole.Cabin,quietCabin);
        }
        // placed: the camera was placed in this frame. If not, it still has the last pull of a fish and the sway of walking in it, so the last aim stays.
        void EyeMotion(Sailor s,bool placed)
        {
            if(placed){aimOrigin=eyes.transform.position;aimForward=eyes.transform.forward;}
            eyes.transform.rotation*=pulled;pulled=Quaternion.identity; // After the aim, so a jerk of the rod cannot change whom an order points at.
            if(ownSlot<0 || exterior || !presenceActive) {SubmergeContacts(false);return;}
            ref var b=ref bodies[ownSlot];
            float since=Time.time-b.entry;
            bool wet=Danger.Wet(s.Mode);
            bool immersed=wet && (aimOrigin.y<b.surface-.04f || SeaMotion.Dip(since,b.strength)>.35f);
            SubmergeContacts(immersed);
            bool deck=s.Afoot;
            float amount=Presence.Comfort(motion,s.Mode==Mode.Deck && Presence.Surface(s.Pos)==Sole.Cabin,quietCabin);
            float weight=deck && s.Braced==0 ? b.weight:0;
            float compression=deck ? SeaMotion.Compression(Time.time-b.landing,b.impact):0;
            var offset=Presence.Offset(b.phase,weight,compression,b.swim,wet ? b.effort:0);
            eyes.transform.position+=amount*(Vector3.up*offset.Y+eyes.transform.right*offset.X);
            if(wet)
            {
                float clearance=Mathf.Max(0,eyes.transform.position.y-b.surface-.075f);
                eyes.transform.position-=Vector3.up*(Mathf.Min(clearance,.56f)*amount*SeaMotion.Dip(since,b.strength));
                eyes.transform.position=SeaMotion.SwimEye(display.Hull,eyes.transform.position.N()).U();
                b.climbStart=display.Hull.Local(eyes.transform.position.N()).U();
                b.hasApproach=true;
            }
            else if(s.Mode==Mode.Climbing)
            {
                // Keep the viewpoint outside the transom as the grip changes.
                float phase=SeaMotion.PullPhase(s.Progress);
                var localEye=b.hasApproach
                    ? SeaMotion.BoardEye(b.climbStart.N(),phase,amount,eyeHeight)
                    : SeaMotion.ClimbFeet(phase,amount)+System.Numerics.Vector3.UnitY*eyeHeight;
                eyes.transform.position=display.Hull.World(localEye).U();
            }
            else b.hasApproach=false;
        }

        void PresenceMenu()
        {
            motion=MenuLook.Slide("Head movement",motion,0,1);
            screenWater=MenuLook.Slide("Water on screen",screenWater,0,1);
            contactVolume=MenuLook.Slide("Footsteps and splashes",contactVolume,0,1);
            quietCabin=MenuLook.Switch(quietCabin,"Less motion in the wheelhouse");
        }
    }
}
