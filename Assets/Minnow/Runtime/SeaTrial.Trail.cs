using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Trailing a lure on this screen: keys, words, sounds and the player's own hands. Core/Trail.cs holds the rules, TrailView draws.
    // Everything here is worked out from the crew in the snapshot, or from the guest's own prediction for themselves.
    public sealed partial class SeaTrial
    {
        const float TrailPitch=9;       // Degrees below level that the view rests at, so the lure is in the middle.
        const string TrailOffer="     B  Trail a lure"; // End of the prompt at the water ski.
        bool trailing;                  // This player trailed a lure in the last frame.
        TrailView trails;               // Rods, lines, lures, fish and catches. Built at the first cast.
        readonly byte[] trailStage=new byte[6]; // Stage of each crew place in the last frame, or 255 while they do something else.
        readonly bool[] trailHeld=new bool[6];  // Each place held up a catch in the last frame.
        readonly bool[] odd=new bool[6];        // The last boot of each place still waits for the other one.

        void RemoveTrail()
        {
            trails?.Dispose();trails=null;trailing=false;
            for(int i=0;i<6;i++){trailStage[i]=255;trailHeld[i]=odd[i]=false;}
        }
        // Every frame at sea. True when this player trails a lure, or just asked to, so no other key does anything.
        bool TrailInput(Sailor self,Keyboard k)
        {
            if(self.Mode==Mode.Trail)
            {
                if(k.eKey.wasPressedThisFrame)local.UseRpc(ActionKey.Use);
                if(k.leftCtrlKey.wasPressedThisFrame && self.MissingGrip==Trail.Ready && (Trail.Pink(self) || FlamingoHome))local.UseRpc(ActionKey.Flamingo);
                return true;
            }
            if(!k.bKey.wasPressedThisFrame || self.Mode!=Mode.Deck || latest.Fishing.Busy(Me) || !Ski.Ready(latest.Hull) || LanesTaken>1 ||
                Deck.Nearby(self.Pos,self.Mode,latest.Cargo)!=Fixture.Board)return false;
            local.UseRpc(ActionKey.Trail);
            return true;
        }
        // The crew has the plastic flamingo, and nobody trails it.
        bool FlamingoHome
        {
            get
            {
                for(int i=0;i<6;i++)if(Trail.Pink(latest.At(i)))return false;
                return latest.Pranks!=0 && (JunkNow.Kept>>(int)JunkPrize.Flamingo&1)!=0;
            }
        }
        int LanesTaken
        {
            get{int n=0;for(int i=0;i<6;i++)if(latest.At(i).Id!=0 && latest.At(i).Mode==Mode.Trail)n++;return n;}
        }
        // hint: the prompt so far. w: screen width in readout units.
        string TrailHint(Sailor self,string hint,float w)
        {
            if(self.Mode!=Mode.Trail)return LanesTaken>1 && hint!=null?hint.Replace(TrailOffer,""):hint;
            if(self.Lift>0)Tile(w/2-60,71,120,40,self.Lift.ToString(),honey,DeckIcon.Fish,23);
            string words=Trail.Prompt(self,latest.Hull);
            if(self.MissingGrip!=Trail.Ready || !Trail.Pink(self) && !FlamingoHome)return words;
            return words.Replace("     E",Trail.Pink(self)?"     Ctrl  Use the lure     E":"     Ctrl  Use the flamingo     E");
        }

        // Every frame while the crew is drawn, after their poses.
        void ShowTrail(Sailor self)
        {
            bool any=false;
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);
                if(s.Id==Me)s=self;     // Their own line is ahead of the host's word.
                any|=s.Id!=0 && s.Mode==Mode.Trail;
            }
            if(!any && trails==null)return;
            trails??=new TrailView(view);
            if(!any)trails.Hide();
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);bool me=s.Id==Me && s.Id!=0;
                if(me)s=self;
                bool on=s.Id!=0 && s.Mode==Mode.Trail;
                if(any)trails.Show(i,on,s,display.Hull,ocean,me && !exterior?eyes.transform:null);
                TrailEvents(i,s,on);
            }
            // Back to the wake after a yank, while they look at what they caught.
            if(self.Mode==Mode.Trail && Trail.Holding(self))pitch=Mathf.Lerp(pitch,TrailPitch,1-Mathf.Exp(-3*Time.deltaTime));
        }
        // Splashes, sounds and words of crew place i, from what changed since the last frame. on: they trail a lure.
        void TrailEvents(int i,Sailor s,bool on)
        {
            byte was=trailStage[i],now=on?s.MissingGrip:(byte)255;
            bool held=on && Trail.Holding(s);
            if(!on)
            {
                odd[i]=false;
                if(presenceActive && was==Trail.Dip && s.Id!=0 && s.Mode==Mode.Air) // The shark won.
                {
                    Spot("Snap",Deck.Ladder+V.UnitY,.9f);Spot("Whoosh",Deck.Ladder+V.UnitY,.8f);
                    Caption(s.Id==Me?"The shark won":NameOf(s.Id)+" was pulled in by a shark",3);
                }
            }
            else if(presenceActive && was!=255)
            {
                var at=trails.Lure(i);  // The lure, world metres.
                if(now!=was && now==Trail.Out && was==Trail.Ready)Spot("Whoosh",s.Pos+V.UnitY*1.5f,.35f);
                if(now!=was && now==Trail.Dip){Burst(i,at,.6f,true,s);Sound(i,FootCue.Splash,at,.6f,1.15f);}
                if(now!=was && now==Trail.Home){Burst(i,at,.8f,true,s);Spot("Whoosh",s.Pos+V.UnitY*1.5f,.6f);}
                if(held && !trailHeld[i])
                {
                    var haul=Trail.Prize(s);
                    bool pair=haul==Haul.Boot && odd[i]; // The second one of a pair.
                    if(haul==Haul.Boot)odd[i]=!odd[i];
                    if(haul==Haul.Shark)Spot("Thud",s.Pos+V.UnitY,1);
                    Spot(haul==Haul.Boot?"Thud":haul==Haul.Pants?"Splash":"Fish1",s.Pos+V.UnitY,.7f);
                    string what=pair?"The other boot!":Trail.Name(haul);
                    if(s.Id==Me)Caption(what,1.8f);
                    else if((s.World(display.Hull)-eyes.transform.position.N()).LengthSquared()<225)Caption(NameOf(s.Id)+" · "+what,1.8f);
                }
            }
            trailStage[i]=now;trailHeld[i]=held;
        }

        // This player's own gloves on the rod. False when they do not trail a lure.
        bool TrailHands(Sailor s)
        {
            if(s.Mode!=Mode.Trail || trails==null || !presenceActive || exterior)return false;
            var turn=eyes.transform.rotation;
            armRenderer.enabled=true;armRenderer.transform.SetPositionAndRotation(eyes.transform.position,turn);
            oilskins.Begin();
            for(int side=-1;side<=1;side+=2)
            {
                // The left hand is farther up the rod. The palms lie on it, a little behind what the fist holds.
                var hold=TrailView.Grip(s,side<0?.3f:.02f);
                var hand=new SeaMotion.Palm(hold.N()+new V(side*.03f,-.03f,-.08f),new V(-side*.35f,.15f,1),V.UnitY,1);
                var elbow=SeaMotion.Bend(side,hand.Wrist,0,out var shoulder);
                oilskins.Arm(side,shoulder,elbow,hand);
            }
            oilskins.FinishPair();
            ShowOwnArms();
            return true;
        }
    }
}
