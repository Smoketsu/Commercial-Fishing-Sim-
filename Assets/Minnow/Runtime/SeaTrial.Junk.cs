using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Sea junk as the host sends it. Complete every time, so a lost one needs no repair.
    public struct JunkImage : INetworkSerializeByMemcpy
    {
        public int Tick,Epoch;          // Host tick when it was sent, and the trial it belongs to.
        public Junk State;              // See Junk in Core.
        public Gnome Gnome;             // The garden gnome when it is off the roof.
        public Party Party;             // The disco ball or the rave when it is on.
        public Cup Cup;                 // The day's best catch, and who wears the trophy for it.
    }

    // Sea junk on this screen: the key, words, sounds and the player's own hands. Core/SeaJunk.cs holds the rules, JunkView draws.
    public sealed partial class SeaTrial
    {
        const string JunkPref="minnow.junk."; // With the company's save name: what stands on her roof, one bit each. Host's computer only.
        const float JunkCheer=5;        // Seconds that the words about the contents stay.
        const float Heave=.35f;         // Seconds that one pull takes the arms.
        JunkImage junkSeen;             // Last state this screen received.
        float gnomeSince;               // Unscaled time in seconds when the last state arrived, to fly the gnome on between two of them.
        float junkSince;                // Unscaled time in seconds when its phase last changed.
        int junkShared,junkEpoch=-1;    // Host only. Watch.JunkChange at the last send, and the trial that StartJunk was called for.
        byte junkSaved;                 // Host only. The roof as it was last saved.
        bool junkOffer;                 // The prompt on screen is about the junk, so E belongs to it.
        JunkAct junkAct;                // What that E would do.
        float junkPull=-9;              // Unscaled time in seconds of this player's last pull or blow.
        JunkView junkView;              // The junk, rope, hook and roof. Built when first needed.

        // What this player knows, or nothing when it belongs to an earlier trip.
        Junk JunkNow=>junkSeen.Tick!=0 && junkSeen.Epoch==latest.Epoch?junkSeen.State:default;
        Gnome GnomeNow=>junkSeen.Tick!=0 && junkSeen.Epoch==latest.Epoch?junkSeen.Gnome:default;
        float JunkAge=>Time.unscaledTime-junkSince;

        void RemoveJunk()
        {
            junkView?.Dispose();junkView=null;junkSeen=default;junkOffer=false;junkEpoch=-1;RemoveParty();
        }

        // Host. id: who asks. number: the piece they mean. seen: the trial on their screen.
        public void HandleJunk(ulong id,JunkAct act,int number,int seen)
        {
            if(!net.IsServer || seen!=epoch || !Sailing || tutorial!=null)return; // A lesson has no junk and no party, see StepJunk.
            if(act==JunkAct.Party){sim.SwitchParty(id,vessel.Pose);return;}
            if(act==JunkAct.Rave){sim.PressRave(id,vessel.Pose);return;}
            if(act==JunkAct.Dance){sim.Dance(id,number);return;}
            if(act>=JunkAct.Take){sim.ActGnome(id,act,previous);return;}
            sim.ActJunk(id,act,number,vessel.Pose);
            SaveRoof(); // At once, or a sale in the same tick would lose the find.
        }
        bool JunkSaves=>company!=null && !company.Book.Testing; // This company keeps its finds from day to day.
        // Host. Writes the roof down when a find has been added.
        void SaveRoof()
        {
            if(junkEpoch!=epoch || junkSaved==sim.Junk.Kept)return;
            junkSaved=sim.Junk.Kept;
            if(JunkSaves){PlayerPrefs.SetInt(JunkPref+slotName,junkSaved);PlayerPrefs.Save();}
        }
        // Host, once per tick at sea after the crew have moved. was, now: the hull before and after this tick.
        void StepJunk(Frame was,Frame now)
        {
            if(tutorial!=null)return;                    // A lesson has enough going on.
            if(junkEpoch!=epoch)
            {
                byte kept=JunkSaves?(byte)PlayerPrefs.GetInt(JunkPref+slotName,0):junkEpoch<0?(byte)0:sim.Junk.Kept;
                junkEpoch=epoch;junkSaved=kept;sim.StartJunk(kept,luck.Next());
            }
            sim.StepJunk(was,now,ocean);
            SaveRoof();
        }
        // Host, once per tick.
        void ShareJunk()
        {
            if(!Sailing || tutorial!=null)return;
            bool moving=sim.Junk.Phase==JunkPhase.Hooked && tick%5==0 || sim.Gnome.Out!=0 && sim.Gnome.Body.Mode!=ToteMode.Held && tick%3==0 && sim.Gnome.Body.Velocity!=V.Zero;
            if(junkShared==sim.JunkChange && junkSeen.Epoch==epoch && !moving && tick%50!=8)return; // Once a second is enough in between.
            junkShared=sim.JunkChange;
            var next=new JunkImage{Tick=tick,Epoch=epoch,State=sim.Junk,Gnome=sim.Gnome,Party=sim.Party,Cup=sim.Cup};
            ReadJunk(next);
            if(net.ConnectedClientsIds.Count>1)local.JunkRpc(next);
        }
        public void ReadJunk(JunkImage next)
        {
            if(next.Tick<=junkSeen.Tick || next.Epoch<latest.Epoch)return;
            bool first=junkSeen.Tick==0 || junkSeen.Epoch!=next.Epoch; // Joined, or a new trip: what is going on is not news.
            var was=junkSeen.State;var now=next.State;var old=junkSeen;
            junkSeen=next;gnomeSince=Time.unscaledTime;
            if(was.Phase!=now.Phase || was.Number!=now.Number)junkSince=Time.unscaledTime;
            if(first || !presenceActive)return;
            GnomeNews(old.Gnome,next.Gnome);PartyNews(old.Party,next.Party);CupNews(old.Cup,next);
            string name=SeaJunk.Name(now.Kind).ToLowerInvariant();
            V at=now.Phase<=JunkPhase.Thrown?latest.Hull.Local(now.Point):now.Point; // Where it is, deck metres.
            if(was.Spotter==0 && now.Spotter!=0 && now.Phase==JunkPhase.Adrift)
                Caption(now.Spotter==Me?"You spotted a "+name:NameOf(now.Spotter)+" spotted a "+name,3);
            if(now.Phase!=was.Phase)
                switch(now.Phase)
                {
                    case JunkPhase.Thrown:Spot("Whoosh",now.Hook,.6f);break;
                    case JunkPhase.Hooked:Spot("Clunk",at,1,Bus.Gear,"Hooked");break;
                    case JunkPhase.Adrift when was.Phase==JunkPhase.Thrown:Spot("Splash",at,.5f,Bus.Gear,"Missed");break;
                    case JunkPhase.Adrift when was.Phase==JunkPhase.Hooked:Spot("Snap",now.Rail,.8f,Bus.Gear,"It got off the hook");break;
                    case JunkPhase.None when was.Phase==JunkPhase.Hooked:Spot("Snap",was.Rail,.8f,Bus.Gear,"The rope ran out");break;
                    case JunkPhase.Aboard:Spot("Thud",at,1);break;
                    case JunkPhase.Opened:
                        Spot("Snap",at,.9f);
                        Spot(now.Prize==JunkPrize.Glove?"Smack0":now.Prize==JunkPrize.Seal?"Groan":"Latch",at+V.UnitY,1);
                        break;
                }
            if(now.Phase==JunkPhase.Hooked && was.Phase==JunkPhase.Hooked)
            {
                if(now.Diving>was.Diving)Spot("Splash",at,.7f);
                if(now.Slips>was.Slips)Spot("Scrape",now.Rail,.7f,Bus.Gear,"Rope slips");
                else if((now.Pullers&~was.Pullers)!=0 || now.Rope<was.Rope-.5f)Spot("Block",now.Rail,.5f);
            }
            if(now.Phase==JunkPhase.Aboard && now.Hits>was.Hits)Spot("Shove0",at,.8f);
        }

        // Who wears the trophy, or 0 while it is on the roof or not found yet.
        ulong Champion=>(JunkNow.Kept>>Cup.Roof&1)!=0?junkSeen.Cup.User:0;
        // It changes hands. was: before the last message, next.
        void CupNews(Cup was,JunkImage next)
        {
            var now=next.Cup;
            if((next.State.Kept>>Cup.Roof&1)==0 || now.User==0 || now.User==was.User)return;
            for(int i=0;i<6;i++)if(latest.At(i).Id==now.User && latest.At(i).Local)Spot("Latch",latest.At(i).Pos+V.UnitY*1.8f,.8f);
            Caption((now.User==Me?"You take":NameOf(now.User)+" takes")+" the trophy with a "+now.Words,4);
        }
        // What everybody hears of the gnome. was, now: before and after the last message.
        void GnomeNews(Gnome was,Gnome now)
        {
            V at=now.Out==0?SeaJunk.Shelf(GnomeToss.Roof):now.Body.OnHull?now.Body.Point:latest.Hull.Local(now.Body.Point); // Deck metres.
            if(now.Hits!=was.Hits){Spot("Smack1",at,1);Spot("Thud",at,.6f,Bus.Gear,NameOf(now.Struck)+" got gnomed");}
            else if(now.Out==0 && was.Out!=0)Spot("Latch",at,.8f,Bus.Gear,"The gnome is back on the roof");
            else if(now.Body.Revision==was.Body.Revision)return;
            else if(now.Body.Mode==ToteMode.Held)Spot("Shove0",at,.4f);
            else if(now.Body.Mode==ToteMode.Flight)Spot("Whoosh",at,.6f);
            else if(now.Body.Mode==ToteMode.Deck)Spot("Thud",at,.8f);
            else Spot("Splash",at,.7f);
        }

        // Every frame while this player can act. True when E went to the junk, or a click to the gnome.
        bool JunkInput(Keyboard k)
        {
            if(latest.Get(Me).Hands==HandPose.Gnome)
            {
                var mouse=Mouse.current;
                if(mouse!=null && mouse.leftButton.wasPressedThisFrame)local.JunkOrderRpc(JunkAct.Toss,0,latest.Epoch);
                else if(k.gKey.wasPressedThisFrame)local.UseRpc(ActionKey.Drop);
                else return false;
                return true;
            }
            if(danceOffer && Mouse.current!=null && Mouse.current.leftButton.wasPressedThisFrame){DanceNow();return true;}
            if(!junkOffer || !k.eKey.wasPressedThisFrame)return false;
            local.JunkOrderRpc(junkAct,JunkNow.Number,latest.Epoch);
            if(junkAct==JunkAct.Tug || junkAct==JunkAct.Pry)junkPull=Time.unscaledTime;
            return true;
        }
        // hint: the prompt so far. Junk shares the line with a rod, and gives way to a job that uses E.
        string JunkHint(Sailor self,string hint)
        {
            var j=JunkNow;
            if(self.Hands==HandPose.Gnome)return GnomeToss.Holding;
            if(AtNetControl || tuning)return hint;
            bool free=DeckDisplay.Free(self,latest.Fishing,latest.Box.Owner,latest.Line.User) && !HarpoonMine; // On their feet with empty hands.
            if(GnomeToss.Offer(GnomeNow,j,self,latest.Hull,free))
            {
                string words=GnomeToss.Prompt(GnomeNow),line=SeaJunk.Join(words,hint) ?? (GnomeToss.Meant(GnomeNow,self,latest.Hull)?words:null);
                if(GnomeNow.Body.Mode==ToteMode.Flight)line=words; // Catching comes before any other work.
                if(line!=null){junkOffer=true;junkAct=JunkAct.Take;return line;}
            }
            if(tutorial==null && Rave.Offer(self,latest.Hull,free))
            {
                string line=SeaJunk.Join(PartyNow.On==Rave.On?"E  Make it stop":"E  Do not press",hint);
                if(line!=null){junkOffer=true;junkAct=JunkAct.Rave;return line;}
            }
            if(Disco.Offer(j,self,latest.Hull,free))
            {
                string words=PartyNow.On==0?"E  Start the party":"E  Stop the party";
                string line=SeaJunk.Join(words,hint) ?? (SeaJunk.Facing(Disco.Roof,self,latest.Hull,Disco.High)>SeaJunk.Sure?words:null);
                if(line!=null){junkOffer=true;junkAct=JunkAct.Party;return line;}
            }
            hint=PartyHint(self,hint,free);
            if(!SeaJunk.Offer(j,self,latest.Hull,free,out var act))return hint;
            string both=SeaJunk.Join(SeaJunk.Prompt(j,act,latest.Hull),hint);
            if(both==null)return hint;
            junkOffer=true;junkAct=act;
            return both;
        }
        // Markers in the world, and what came out. w, h: screen size in readout units.
        void JunkHud(float w,float h)
        {
            var j=JunkNow;
            if(j.Phase==JunkPhase.None || junkView==null)return;
            if(j.Phase==JunkPhase.Adrift && j.Spotter!=0)
                PinWorld(junkView.At+Vector3.up*3.4f,$"{SeaJunk.Name(j.Kind)}   {(junkView.At-view.hull.position).magnitude:0} m",honey);
            else if(j.Phase==JunkPhase.Hooked && !junkOffer)PinWorld(display.Hull.World(j.Rail+V.UnitY*1.3f).U(),"Pull the rope here",seaGlass,false);
            else if(j.Phase==JunkPhase.Aboard && !junkOffer && !KrakenNow.Carries)PinWorld(junkView.At+Vector3.up*1.2f,"Pry it open",seaGlass,false);
            else if(j.Phase==JunkPhase.Opened && JunkAge<JunkCheer)
                Tile(w/2-200,h*.2f,400,48,SeaJunk.Name(j.Prize),(int)j.Prize<SeaJunk.Keepers?honey:seaGlass,DeckIcon.None,24);
        }

        // Every frame at sea, after the crew are posed.
        void ShowJunk()
        {
            var j=JunkNow;
            if(j.Phase==JunkPhase.None && j.Kept==0 && PartyShown.On==0){junkView?.Hide();EndParty();return;}
            junkView??=new JunkView(view);
            junkView.Twirl=PartyShown.On!=0 && !reducedFlashes?120+400*flash:40;
            junkView.Show(j,JunkAge,display,ocean,eyes.transform.position);
            junkView.ShowGnome(GnomeNow,Time.unscaledTime-gnomeSince,latest.Hull,display,ocean,eyes.transform,exterior?0:Me);
            ShowParty();
            junkView.ShowCup(Champion,display,exterior?0:Me);
            for(int i=0;i<6;i++)
                if(j.Phase==JunkPhase.Hooked && (j.Pullers>>i&1)!=0 && display.At(i).Mode==Mode.Deck && (display.At(i).Id!=Me || exterior))
                    for(int side=0;side<2;side++)view.Reach(i,side,view.sailors[i].TransformPoint(side*.16f-.08f,1.05f,.5f-side*.16f));
        }
        // White water boils up over a piece for as long as it dives. Runs while the spray mesh is filled.
        void JunkBoil()
        {
            var j=JunkNow;
            if(junkView==null || j.Phase!=JunkPhase.Hooked || j.Diving==0)return;
            var top=junkView.At;top.y=ocean.DisplayHeight(top.N()); // The water above it.
            Boil(top,1);
        }
        // This player's own gloves on the rope, or on the bar at the lid. False when they do neither.
        bool JunkHands(Sailor s)
        {
            var j=JunkNow;
            if(s.Hands==HandPose.Gnome && s.Mode==Mode.Deck && presenceActive && !exterior)return GnomeHands();
            if(DanceHands(s))return true;
            float t=(Time.unscaledTime-junkPull)/Heave;      // 0 to 1 through the pull or the blow.
            if(t>3 || s.Mode!=Mode.Deck || !presenceActive || exterior || j.Phase!=JunkPhase.Hooked && j.Phase!=JunkPhase.Aboard)return false;
            float back=t<1?Mathf.Sin(Mathf.PI*t):0;          // 1 with the arms drawn in.
            armRenderer.enabled=true;
            armRenderer.transform.SetPositionAndRotation(eyes.transform.position,display.Hull.Rotation.U()*Quaternion.Euler(0,yaw,0));
            oilskins.Begin();
            for(int side=-1;side<=1;side+=2)
            {
                var hand=j.Phase==JunkPhase.Hooked?
                    new SeaMotion.Palm(new V(side*.05f,-.3f,(side<0?.5f:.36f)-.2f*back),new V(-side*.5f,0,1),V.UnitY,1): // One hand behind the other.
                    new SeaMotion.Palm(new V(side*.09f,-.26f-.2f*back,.42f),new V(0,-.3f,1),V.UnitY,1);                 // Both push the bar down.
                var elbow=SeaMotion.Bend(side,hand.Wrist,0,out var shoulder);
                oilskins.Arm(side,shoulder,elbow,hand);
            }
            oilskins.FinishPair();
            ShowOwnArms();
            return true;
        }
        // It lies across this player's arms: the left glove behind its head, the right one round its boots. See JunkView.ShowGnome.
        bool GnomeHands()
        {
            armRenderer.enabled=true;
            armRenderer.transform.SetPositionAndRotation(eyes.transform.position,display.Hull.Rotation.U()*Quaternion.Euler(0,yaw,0));
            oilskins.Begin();
            for(int side=-1;side<=1;side+=2)
            {
                var hand=side<0?new SeaMotion.Palm(new V(-.44f,-.36f,.4f),new V(.75f,-.12f,.5f),new V(-.2f,-.95f,.1f),.45f):
                    new SeaMotion.Palm(new V(.36f,-.47f,.36f),new V(-.55f,.05f,.8f),new V(.5f,.8f,.3f),.55f);
                var elbow=SeaMotion.Bend(side,hand.Wrist,0,out var shoulder);
                oilskins.Arm(side,shoulder,elbow,hand);
            }
            oilskins.FinishPair();
            ShowOwnArms();
            return true;
        }
        // Practice and test companies only. The next piece comes as soon as she is under way. False while one is about.
        public bool JunkDrill()=>net.IsHost && tutorial==null && (company==null || company.Book.Testing) && sim.HurryJunk();
        // The same companies only. Everything that stays on the roof is there at once, to try it out.
        public bool RoofDrill()=>net.IsHost && tutorial==null && (company==null || company.Book.Testing) && sim.FillRoof();
    }
}
