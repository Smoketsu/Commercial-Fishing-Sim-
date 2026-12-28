using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow
{
    // The harpoon against sharks on Tin Minnow's net and squid trips. Watch.Harpoon has the rules and Threat the state, which SeaTrial.Threat.cs shares.
    // This file carries orders to the host and shows keys, prompts, the harpoon and its sounds. Guide: Docs/Sharks.md.
    public sealed partial class SeaTrial
    {
        HarpoonView harpoonView;    // Built the first time the gear is seen.
        byte throwsHeard;           // Throws that this screen has made a sound for.
        float takeUntil;            // Unscaled time in seconds until which a pickup waits for the host's answer.
        bool harpoonPress;          // The left button was down with the harpoon in hand, and has not come up since. Nothing else gets that press.
        string landing;             // Caption for the harpoon in the air, or null.

        // Sharks can come to the gear of this trip, so the harpoon is aboard.
        bool HarpoonKit=>NetFishing || Rigged==RailKit.Squid;
        // This player has it, as far as this screen knows.
        bool HarpoonMine=>Harpooning(Me);
        // That crew member has it. id: their player id.
        bool Harpooning(ulong id)=>Menace.Harpooner!=0 && latest.At(Menace.Harpooner-1).Id==id;
        // This player could take it: on deck with nothing in their hands.
        bool HarpoonHands(Sailor self)
        {
            int seat=LineSeat();
            if(seat==0 || self.Mode!=Mode.Deck || !LineHandsFree(self) || AtNetControl || FishInHand>0)return false;
            return !(SquidNow is {} s) || s.Held[seat-1]==0 && s.LampHand!=seat && s.LineOf(seat-1)<0;
        }
        public void HandleHarpoon(ulong id,HarpoonAct act,int shark,int seenEpoch)
        {
            if(!net.IsServer || !Sailing || returnClock.Active || seenEpoch!=epoch)return;
            // The gear in use says whose hands are full. ShareThreat sends what changed.
            if(haul!=null && haul.For(sim.Grounds,sim.NetRig))haul.Harpoon(id,act,shark);
            else if(squid!=null && squid.For(sim.Grounds))squid.Harpoon(id,act,shark);
        }
        // True when the harpoon used this frame's keys. The camera and walking still work.
        bool HarpoonInput(Sailor self,Keyboard k,Mouse mouse)
        {
            int seat=LineSeat();
            if(!HarpoonKit || seat==0 || !Application.isFocused || self.Mode!=Mode.Deck || !LineHandsFree(self))return false;
            bool mine=Menace.Harpooner==seat;
            if(mine && mouse!=null && mouse.leftButton.isPressed)harpoonPress=true; // The harpoon can be gone before the next ReadCommand.
            // Somebody in trouble always comes before the sharks, also at the rack. A short tap can be over within its own frame.
            var person=k.eKey.isPressed || k.eKey.wasPressedThisFrame?Focus(self):default;
            string words=SharkHarpoon.Find(self,person,Menace,seat-1,HarpoonHands(self),out var use);
            if(CrewRules.Rescue(person))
            {
                if(mine)StartGrip(self,person);
                return mine;
            }
            if(!mine && Menace.Harpooner==0 && Time.unscaledTime<takeUntil)return true; // A click now would raise the hands and lose it again, or shove somebody.
            if(words==null)return false;
            if(mine && raised)CancelPass();
            if(k.eKey.wasPressedThisFrame){local.HarpoonRpc(use,-1,latest.Epoch);takeUntil=mine?0:Time.unscaledTime+.5f;}
            else if(mine && mouse!=null && mouse.leftButton.wasPressedThisFrame && Menace.Flight==0 && Menace.About && harpoonView!=null && !harpoonView.Aloft)
                local.HarpoonRpc(HarpoonAct.Throw,(sbyte)(sharks==null?-1:sharks.Hit(Menace,eyes.transform)),latest.Epoch);
            return mine || k.eKey.wasPressedThisFrame; // Both hands are taken, so no other key reaches the gear.
        }
        string HarpoonHint(Sailor self,string fallback)
        {
            int seat=LineSeat();
            if(!HarpoonKit || seat==0 || !LineHandsFree(self))return fallback;
            return SharkHarpoon.Find(self,default,Menace,seat-1,HarpoonHands(self),out _)??fallback;
        }
        void DropHarpoon()
        {
            harpoonView?.Dispose();harpoonView=null;landing=null;
        }
        // After ShowThreat, which places the sharks.
        void ShowHarpoon()
        {
            if(!HarpoonKit || latest.DayClock<0 || latest.RecoveryClock.Active){DropHarpoon();return;}
            var t=Menace;
            if(harpoonView==null){harpoonView=new HarpoonView(view);throwsHeard=t.Throws;} // Earlier throws are no news.
            harpoonView.Show(t,display,Me,eyes.transform,sharks,ocean);
            if((byte)(t.Throws-throwsHeard)==1)landing=t.Struck==0?"Missed":t.Sharks==0?"The last shark is driven off":"A shark turns away";
            throwsHeard=t.Throws;
            if(landing==null || harpoonView.Aloft)return;
            bool thud=harpoonView.Aboard;                         // It hit the boat, not the sea.
            Spot(thud?"Thud":"Splash",harpoonView.End,.8f,Bus.Gear,thud?"The boat was in the way":landing);landing=null; // Heard when it lands.
        }
    }
}
