using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The party under the disco ball on this screen: music, lights, and everybody's dancing. Core/Party.cs holds the rules.
    // The rave of the Northbound's button, Core/Rave.cs, is the same party with another song and other lights.
    public sealed partial class SeaTrial
    {
        AudioSource music;              // From the ball or the rave's loudspeakers, a loop of eight bars.
        PartyView partyView;            // The spots of light. Built at the first party.
        RaveView raveView;              // Lamps and lasers of the rave. Built at the first one.
        bool danceOffer;                // A click is a dance move now.
        int danceRow;                   // Beats in a row that this player has hit.
        float flash;                    // 0 to 1: how much the last moves still light up the ball. Stays 0 with fewer flashes.
        const float Hush=.2f;           // Share of the music that is left under an alarm or a radio call.
        float loud=1;                   // Hush to 1: the share now. It falls in a tenth of a second and comes back in one.
        readonly DanceMove[] danceMove=new DanceMove[6];           // Last move of each crew place,
        readonly float[] danceAt={-9,-9,-9,-9,-9,-9};              // when it began, unscaled time in seconds,
        readonly int[] danceSide={1,1,1,1,1,1};                    // and which arm leads: -1 left, 1 right. It changes with every move.

        PartyGate partyGate;            // Holds the party back after a break in the news.
        // As last heard of. The hints about the switches use it.
        Party PartyNow=>junkSeen.Tick!=0 && junkSeen.Epoch==latest.Epoch?junkSeen.Party:default;
        // As this screen plays it: nothing without a trip, or until the news has been steady again for a while.
        Party PartyShown=>underway?partyGate.Show(PartyNow):default;
        // Seconds into the music. What is heard here counts, or else what the host says.
        float MusicTime=>music && music.isPlaying?music.timeSamples/(float)music.clip.frequency:PartyNow.Since*Motor.Dt+Time.unscaledTime-gnomeSince;
        // Share of its last move that crew place i has done. 1 or more is over.
        float DanceShare(int i)=>(Time.unscaledTime-danceAt[i])/(danceMove[i]==DanceMove.Flip?.75f:.48f);

        void RemoveParty()
        {
            partyView?.Dispose();partyView=null;raveView?.Dispose();raveView=null;
            if(music)Destroy(music.gameObject);
            danceOffer=false;danceRow=0;flash=0;
        }
        void EndParty()
        {
            if(music && music.isPlaying)music.Stop();
            partyView?.Hide();raveView?.Hide();view.PressRave(false);danceRow=0;flash=0;
        }
        // was, now: before and after the last message.
        void PartyNews(Party was,Party now)
        {
            if(was.On!=now.On)
            {
                bool button=was.On==Rave.On || now.On==Rave.On; // The rave began or ended.
                Spot(button?"Shift":"Latch",button?Rave.Button:SeaJunk.Shelf(Disco.Roof),.7f);
                if(now.User!=Me)Caption(NameOf(now.User)+(now.On==Rave.On?" pressed the button":now.On!=0?" started the party":" stopped the party"));
            }
            for(int i=0;i<6;i++)if(was.Step(i)!=now.Step(i) && PartyShown.On!=0 && latest.At(i).Id!=Me)StartMove(i,now.Move(i));
        }
        void StartMove(int i,DanceMove move)
        {
            danceMove[i]=move;danceAt[i]=Time.unscaledTime;danceSide[i]=-danceSide[i];
            Spot(move==DanceMove.Miss?"Thud":move==DanceMove.Clap?"Smack0":"Whoosh",latest.At(i).Pos+V.UnitY,move==DanceMove.Miss?.35f:.45f);
            if(move!=DanceMove.Miss)flash=Mathf.Min(1,flash+.2f+.15f*(int)move); // Two mates on one beat light up the whole deck.
        }
        // This player clicked. On the beat it is the next move of the routine, and off it they trip.
        void DanceNow()
        {
            float since=Time.unscaledTime-danceAt[MyPlace-1];
            if(since<Disco.Beat*.6f)return;                  // Still in the last move.
            if(since>Disco.Pause)danceRow=0;
            danceRow=Disco.OnBeat(MusicTime)?danceRow+1:0;
            var move=danceRow==0?DanceMove.Miss:Disco.Next(danceRow);
            StartMove(MyPlace-1,move);
            local.JunkOrderRpc(JunkAct.Dance,(int)move,latest.Epoch);
        }
        // hint: the prompt so far. A click dances wherever no other work wants it.
        string PartyHint(Sailor self,string hint,bool free)
        {
            if(!Disco.CanDance(PartyShown,self,free) || MyPlace==0 || hint.Contains("LMB"))return hint;
            danceOffer=true;
            return string.IsNullOrEmpty(hint)?"LMB  Dance to the beat":hint+"     LMB  Dance";
        }

        // Every frame at sea, after the crew are posed.
        void ShowParty()
        {
            var p=PartyShown;
            if(p.On==0){EndParty();return;}
            bool rave=p.On==Rave.On;                         // Otherwise the disco ball.
            V ball=rave?Rave.Speaker:SeaJunk.Shelf(Disco.Roof)+V.UnitY*.42f; // The loudspeakers, or the ball's middle, deck metres.
            var song=library[rave?"Rave":"Disco"];
            if(!music){music=Emitter("Disco",view.hull,ball);music.loop=true;}
            if(music.clip!=song)
            {
                music.Stop();music.clip=song;                // The rave blares over the whole 34 m of her.
                music.minDistance=rave?18:4;music.maxDistance=rave?110:55;
            }
            bool hush=Radiocall || warning.isPlaying;
            if(!music.isPlaying)
            {
                loud=hush?Hush:1;
                float t=p.Since*Motor.Dt+Time.unscaledTime-gnomeSince; // Seconds since it began, on the host.
                music.timeSamples=(int)(t*song.frequency%song.samples);music.Play(); // The true length, or whoever joins late is off the beat.
            }
            music.transform.localPosition=ball.U();
            loud=Mathf.MoveTowards(loud,hush?Hush:1,Time.unscaledDeltaTime*(hush?8:.8f));
            music.volume=.8f*loud*Level(Bus.Gear);
            flash=reducedFlashes?0:Mathf.MoveTowards(flash,0,Time.deltaTime*1.8f);
            float sun=ocean.Night?0:ocean.DayLux;            // Daylight now, lux.
            view.PressRave(rave);
            if(rave){partyView?.Hide();(raveView??=new RaveView(view.Crabber)).Show(MusicTime,sun,reducedFlashes);}
            else{raveView?.Hide();(partyView??=new PartyView(view.hull)).Show(ball.U(),sun,flash,reducedFlashes);}
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);
                if(s.Id!=0 && (s.Id!=Me || exterior) && s.Mode==Mode.Deck && DeckDisplay.Free(s,display.Fishing,display.Box.Owner,display.Line.User))PoseDancer(i,s);
            }
        }
        // Everybody with empty hands moves to the music by themselves, and a click adds a move of their own.
        void PoseDancer(int i,Sailor s)
        {
            var body=view.sailors[i];
            float t=DanceShare(i),beat=MusicTime/Disco.Beat,swing=Mathf.Sin(Mathf.PI*beat); // Beats since the music began, and -1 to 1 from side to side.
            int lead=danceSide[i];
            Vector3 left,right;                              // The gloves, in the body's own metres.
            // Turns the whole body about a point at this height, metres.
            void Turn(float pitch,float turn,float roll,float about)
            {
                var pivot=body.TransformPoint(0,about,0);
                body.rotation*=Quaternion.Euler(pitch,turn,roll);
                body.position+=pivot-body.TransformPoint(0,about,0);
            }
            if(t>=1)
            {
                if(s.Velocity.LengthSquared()>.04f)return;   // Walking looks better without.
                body.localScale=Vector3.Scale(body.localScale,new Vector3(1,1-.06f*Mathf.Abs(swing),1)); // Knees.
                Turn(0,0,4*swing,0);
                left=new Vector3(-.3f,1.05f+.14f*swing,.36f);right=new Vector3(.3f,1.05f-.14f*swing,.36f);
            }
            else
            {
                float ease=t*t*(3-2*t),there=Mathf.Sin(Mathf.PI*t); // 0 to 1 smoothly, and 0 to 1 and back.
                switch(danceMove[i])
                {
                    case DanceMove.Clap:
                        left=new Vector3(-.04f-.3f*ease,1.2f,.42f);right=new Vector3(.04f+.3f*ease,1.2f,.42f);break;
                    case DanceMove.Point:                    // One finger to the sky, one fist on the hip.
                        Turn(0,0,-9*lead*there,0);
                        var up=new Vector3(lead*.5f,1.95f,.2f);var hip=new Vector3(-lead*.34f,.95f,.1f);
                        left=lead<0?up:hip;right=lead<0?hip:up;break;
                    case DanceMove.Twirl:
                        Turn(0,360*ease*lead,0,0);
                        left=new Vector3(-.7f,1.35f,.1f);right=new Vector3(.7f,1.35f,.1f);break;
                    case DanceMove.Flip:                     // Backwards, all the way round, .95 m up.
                        Turn(-360*ease,0,0,.89f);
                        body.position+=view.hull.up*(3.8f*t*(1-t));
                        left=new Vector3(-.24f,1,.42f);right=new Vector3(.24f,1,.42f);break;
                    default:                                 // Trips over their own boots.
                        Turn(24*there,0,14*(1-t)*Mathf.Sin(t*17),0);
                        left=new Vector3(-.6f,1.5f+.25f*Mathf.Sin(t*25),.35f);right=new Vector3(.6f,1.5f-.25f*Mathf.Sin(t*25),.35f);break;
                }
            }
            view.Reach(i,0,body.TransformPoint(left));view.Reach(i,1,body.TransformPoint(right));
        }
        // This player's own gloves during a move. False when they are not in one.
        bool DanceHands(Sailor s)
        {
            if(PartyShown.On==0 || MyPlace==0 || s.Mode!=Mode.Deck || !presenceActive || exterior)return false;
            float t=DanceShare(MyPlace-1);
            if(t>=1)return false;
            int lead=danceSide[MyPlace-1];
            armRenderer.enabled=true;
            armRenderer.transform.SetPositionAndRotation(eyes.transform.position,display.Hull.Rotation.U()*Quaternion.Euler(0,yaw,0));
            oilskins.Begin();
            for(int side=-1;side<=1;side+=2)
            {
                V Out=new V(side,0,0);                       // Backs of the gloves turned outward.
                var hand=danceMove[MyPlace-1] switch{
                    DanceMove.Clap=>new SeaMotion.Palm(new V(side*(.035f+.26f*t),-.27f,.42f),new V(0,.5f,1),Out,0),
                    DanceMove.Point when side==lead=>new SeaMotion.Palm(new V(side*.27f,.06f,.48f),new V(side*.3f,1,.4f),Out,.4f),
                    DanceMove.Twirl=>new SeaMotion.Palm(new V(side*.46f,-.2f,.4f),new V(side,.1f,.6f),V.UnitY,0),
                    DanceMove.Miss=>new SeaMotion.Palm(new V(side*.36f,-.2f+.12f*side*Mathf.Sin(t*25),.44f),new V(side*.5f,.6f,1),V.UnitY,0),
                    _=>new SeaMotion.Palm(new V(side*.27f,-.42f,.4f),new V(-side*.2f,.2f,1),Out,1)};
                var elbow=SeaMotion.Bend(side,hand.Wrist,0,out var shoulder);
                oilskins.Arm(side,shoulder,elbow,hand);
            }
            oilskins.FinishPair();
            ShowOwnArms();
            return true;
        }
    }
}
