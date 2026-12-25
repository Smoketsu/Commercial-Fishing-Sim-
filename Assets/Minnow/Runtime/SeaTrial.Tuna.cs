using System;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Rod fishing for giant tuna on Tin Minnow. TunaRig owns the rules on the host.
    // This file fits the gear, carries orders and state between players, and shows keys, prompts and sounds. Guide: Docs/Tuna.md.
    public sealed partial class SeaTrial
    {
        bool tunaPractice;                    // Hosting or joining the tuna practice, without a company.
        TunaRig tuna;                         // Host only. The live gear of the current trip, null when none is fitted.
        TunaState tunaSeen=new TunaState();   // What this screen knows about the gear.
        TunaView tunaView;                    // Rods, bait, harpoon and fish. Built the first time the gear is seen.
        bool tunaChanged;                     // An order was accepted since the last packet.
        TunaStage sentTuna;                   // Stage in the last packet that went reliably.
        TunaState tunaHeard;                  // State at the last sound, null before the first.
        float nextRatchet;                    // Unscaled time in seconds of the next click of a running reel.

        // The gear's state on this trip, or null when there is none.
        TunaState TunaNow=>Rigged==RailKit.Tuna && tunaSeen.Tick!=0 && tunaSeen.Sea==latest.Epoch?tunaSeen:null;
        public TunaState LatestTuna=>tunaSeen;

        public void HostTunaTrial()
        {
            if(!int.TryParse(testSeed,out practiceSeed)){status="Enter an integer seed";return;}
            dynamicPractice=true;
            Connect(true,tunaRods:true);
        }
        void RemoveTuna()
        {
            tunaView?.Dispose();tunaView=null;
            tunaPractice=false;tuna=null;tunaSeen=new TunaState();tunaChanged=false;tunaHeard=null;
            sim.FitTuna(false);
        }

        // Host, before the crew and stock clocks move on. Puts packed fish in the company's books.
        // seal: also the one on deck as it is, for a sale or the end of the day.
        void StowTuna(bool seal)
        {
            if(tuna==null || !tuna.For(sim.Grounds))return;
            Func<CargoItem[],bool> commit=null; // Practice only counts them.
            if(company?.Book.Trade!=null)commit=box=>CommitLanding(company.Book.Generation,LandingRevision,box);
            int before=tuna.Boxes;
            tuna.Stow(commit,seal);
            tunaChanged|=before!=tuna.Boxes;
        }
        // Host, straight after the crew tick on the same hull pose.
        void StepTuna(Frame pose)
        {
            if(sim.Fitted!=RailKit.Tuna || sim.Grounds==null){tuna=null;return;}
            if(tuna==null || !tuna.For(sim.Grounds))tuna=new TunaRig(sim); // A new trip has new tuna.
            tuna.Step(pose,commands,ocean);
        }
        // Host, after the hull forces. A running tuna pulls the boat along.
        void LoadTuna(Frame pose)
        {
            if(tuna==null)return;
            tuna.Loads((at,kg)=>vessel.body.AddForceAtPosition(Physics.gravity*kg,pose.World(at).U()),company!=null); // Vessel already weighs what is in the company's books.
            if(tuna.Hooked!=null)vessel.body.AddForceAtPosition(tuna.Tow.U(),pose.World(Deck.Socket(tuna.Hooked.Rod)).U());
        }
        public void HandleTuna(ulong id,TunaAct act,int place,int seenEpoch)
        {
            if(tuna==null || !net.IsServer || !Sailing || returnClock.Active || seenEpoch!=epoch || !tuna.For(sim.Grounds))return;
            tunaChanged|=tuna.Request(id,act,place);
        }
        void ShareTuna()
        {
            if(tuna==null){if(tunaSeen.Tick!=0)tunaSeen=new TunaState();return;}
            tunaSeen=TunaState.From(tuna,sim,vessel.Pose,tick,epoch);
            if(net.ConnectedClientsIds.Count<2)return;
            if(sentTuna!=tunaSeen.Stage){sentTuna=tunaSeen.Stage;tunaChanged=true;}
            // Changes go reliably at once. In between, ten full copies a second may be lost safely.
            if(tunaChanged){tunaChanged=false;local.TunaChangeRpc(tunaSeen.Write());}
            else if(tick%5==1)local.TunaMotionRpc(tunaSeen.Write());
        }
        public void ReadTuna(byte[] data)
        {
            if(net.IsServer)return;
            var next=TunaState.Read(data);
            if(next!=null && next.Tick>tunaSeen.Tick && next.Sea>=tunaSeen.Sea)tunaSeen=next;
        }
        bool AloneAboard(){int n=0;for(int i=0;i<6;i++)if(latest.At(i).Player)n++;return n<2;}

        // True when the gear used this frame's keys. The mouse buttons are not read here: they travel in every Command, and the
        // host counts turns of the handle, throws and pulls.
        bool TunaInput(Sailor self,Keyboard k)
        {
            var s=TunaNow;int seat=LineSeat();
            if(s==null || seat==0 || !Application.isFocused || self.Mode!=Mode.Deck || !LineHandsFree(self))return false;
            // A person in trouble always comes before the fish.
            if(k.eKey.isPressed)
            {
                var person=Focus(self);
                if(CrewRules.Rescue(person)){StartGrip(self,person);return true;}
            }
            string words=TunaGuide.Find(self,s,seat-1,latest.Cargo,latest.Ice!=0,AloneAboard(),out var use,out var take,out var drop,out int place);
            if(words==null)return false;
            bool Send(bool pressed,TunaAct act)
            {
                if(!pressed || act==TunaAct.None)return false;
                local.TunaOrderRpc(act,(sbyte)place,latest.Epoch);return true;
            }
            bool busy=s.Winds(seat-1) || s.Hauls(seat-1) || s.Harpooner==seat || s.Gaffer==seat; // Both hands are taken.
            if(busy && raised)CancelPass();                       // Raised hands would keep the left button from the host.
            if(Send(k.eKey.wasPressedThisFrame,use) || Send(k.rKey.wasPressedThisFrame,take) || Send(k.gKey.wasPressedThisFrame,drop))return true;
            // E and R never reach the ballast, chest lid or rods behind the prompt.
            return busy || (use!=TunaAct.None || s.Stage>TunaStage.Side) && k.eKey.wasPressedThisFrame || k.rKey.wasPressedThisFrame;
        }
        string TunaHint(Sailor self,string fallback)
        {
            var s=TunaNow;int seat=LineSeat();
            if(s==null || seat==0 || !LineHandsFree(self))return fallback;
            return TunaGuide.Find(self,s,seat-1,latest.Cargo,latest.Ice!=0,AloneAboard(),out _,out _,out _,out _)??fallback;
        }
        // Where the fish is from the wheel. at: hull metres.
        static string Way(V at)
        {
            float a=Mathf.Repeat(Mathf.Atan2(at.X,at.Z)*Mathf.Rad2Deg+22.5f,360); // Degrees from the bow, half a sector ahead.
            return new[]{"ahead","right bow","right side","right corner","astern","left corner","left side","left bow"}[(int)(a/45)%8];
        }
        // summary: Tab is held. The next step on top, then the fish and the line.
        void TunaHud(float w,bool summary)
        {
            var s=TunaNow;int seat=LineSeat();
            if(s==null || seat==0 || chartOpen || wheel)return;
            const float width=316;            // Same column width as the voice and caption tiles.
            float x=w-width-18,y=ColumnTop;
            void Row(string text,Color tint,DeckIcon icon){Tile(x,y,width,32,text,tint,icon,16);y+=37;}
            var self=latest.Get(Me);var at=latest.Hull.Origin;
            bool alarm=s.Stage==TunaStage.Fight && (s.Crossed || s.Loose || s.Strain>1); // The line is wearing now.
            if((self.Mode==Mode.Helm || self.Mode==Mode.Deck) && (!TipHidden || alarm))
                Row(TunaGuide.Step(s,seat-1,latest.Pilot==Me,Harbor.Speed(latest.Hull),latest.Anchored==AnchorState.Holding),alarm?honey:seaGlass,DeckIcon.Fish);
            if(TunaGuide.Warn(s.Stage,board!=null && board.Tied,latest.DayClock) is {} warning)Row(warning,honey,DeckIcon.Fish); // Also with tips off.
            if(summary){Row($"Packed  {s.Landed} of {TunaRig.Limit} tuna",seaGlass,DeckIcon.Ice);return;}
            switch(s.Stage)
            {
                case TunaStage.None:
                    if(s.Near){if(s.Landed<TunaRig.Limit)Row($"Bait in the water  {s.Slick*100:F0}%",seaGlass,DeckIcon.Fish);return;}
                    if(s.Landed>=TunaRig.Limit)return;
                    var g=TunaGround.All[TunaGround.Nearest(at)]; // Closest ground.
                    Row($"Tuna   {g.Name}   {Inlet.Range(at,g.Point):F0} m   {Soundings.Bearing(g.Point-at):000}°",seaGlass,DeckIcon.Fish);
                    return;
                case TunaStage.Fight:Row($"Tuna  {s.Out:F0} m, {Way(latest.Hull.Local(s.At))}",seaGlass,DeckIcon.Fish);break;
                case TunaStage.Circle:Row($"Tuna  {s.Deep:F0} m under the boat",seaGlass,DeckIcon.Fish);break;
                case TunaStage.Roped:
                    Row($"{s.Kilos} kg tuna",seaGlass,DeckIcon.Fish);
                    if(s.Cut)Row(s.Pulls>0?$"Hauled in  {100*s.Pulls/Mathf.Max(1,s.Need)}%":$"Bled  {s.Bled*100:F0}%",seaGlass,DeckIcon.Fish);
                    return;
                case TunaStage.Deck:Row($"{s.Kilos} kg tuna    Ice  {s.Packs} of {TunaRig.Packs}",seaGlass,DeckIcon.Ice);return;
            }
            if(s.Stage>TunaStage.Side)return;
            Row($"Line strength  {(1-s.Wear)*100:F0}%",s.Wear>.6f || alarm?honey:seaGlass,DeckIcon.Hook);
            if(s.Winds(seat-1))Row($"Your arms  {100-s.Arms[seat-1]}%",s.Arms[seat-1]>75?honey:seaGlass,DeckIcon.Hook);
        }
        void ShowTuna()
        {
            var s=TunaNow;
            if(s==null || latest.DayClock<0 || latest.RecoveryClock.Active)
            {
                if(tunaView!=null){tunaView.Dispose();tunaView=null;} // Puts the other rods back.
                return;
            }
            if(tunaView==null)tunaView=new TunaView(view);
            tunaView.Show(s,display,Me,eyes.transform,ocean);
            TunaSounds(s);
        }
        string thrown;                       // Caption for the harpoon in the air, or null.
        void TunaSounds(TunaState s)
        {
            var was=tunaHeard;tunaHeard=s;
            if(was==null || was.Sea!=s.Sea || was.Tick>s.Tick)return; // Nothing that happened before this player arrived is news.
            V rod=Deck.Socket(s.Socket),beside=TunaRig.Held(s.Socket);
            if(s.Stage==TunaStage.Fight && s.Running && Time.unscaledTime>nextRatchet)
            {
                nextRatchet=Time.unscaledTime+(s.Light?.16f:.24f);    // A light drag gives line faster.
                Spot(click,rod,.7f,Bus.Gear,null);
            }
            if(was.Stage==TunaStage.None && s.Stage==TunaStage.Fight)Spot(biteRatchet,rod,1,Bus.Gear,"Tuna on!");
            else if(s.Stage==TunaStage.Fight && s.Running && !was.Running)Spot(biteRatchet,rod,.8f,Bus.Gear,"It runs");
            if(s.Lost!=was.Lost)Spot("Slap2",Deck.Socket(was.Socket),1,Bus.Gear,"The line parted");
            if(s.Chunks!=was.Chunks)Spot("Splash",TunaRig.Tub,.3f);
            if(s.Turns!=was.Turns)Spot("Latch",rod,.25f);
            if(s.Throws!=was.Throws)thrown=s.Hits==was.Hits?"Missed":"The harpoon holds";
            if(thrown!=null && !tunaView.Aloft){Spot("Splash",beside,.8f,Bus.Gear,thrown);thrown=null;} // Heard when it lands.
            if(s.Stage==TunaStage.Circle && was.Stage==TunaStage.Side)Spot("Splash",beside,.8f,Bus.Gear,"It dives");
            if(s.Guts!=was.Guts)Spot("Slap1",TunaRig.Bed,.4f);
            if(s.Packs!=was.Packs || s.Landed!=was.Landed)Spot("Ice",TunaRig.Bed,.7f);
        }
    }
}
