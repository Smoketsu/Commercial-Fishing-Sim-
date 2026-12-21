using UnityEngine;
using UnityEngine.InputSystem;
namespace Minnow.Longline
{
    public sealed partial class LineStation
    {
        float across, down, drift;
        int awaiting, previousStep=-1;
        bool releaseHook;
        bool Working => Self.Target!=0;
        Act Prepare()=>S.RackNext(Me,slot);

        void Stroke(Mouse mouse,Vector2 delta)
        {
            if(!Working||glide||!mouse.leftButton.isPressed)return;
            var h=S.Hooks[Self.Target-1];
            if(h.Step==Set.Raised)across=Mathf.Clamp(across+delta.x,0,65);
            if(h.Step==Set.Pierced)down=Mathf.Clamp(down-delta.y,0,55);
            if(h.Step==Set.Seated)drift=Mathf.Clamp(drift+delta.x,-110,110);
        }

        void WorkRack(Mouse m)
        {
            var h=S.Hooks[slot];
            if(previousStep!=h.Step)
            {
                previousStep=h.Step;
                across=down=drift=0;
                if(!Working)releaseHook=false;
            }
            if(!nearRail||under||tracking||Self.Swim||S.Carry(Me)!=null)return;
            if(m.leftButton.wasReleasedThisFrame&&Working&&!glide&&
                (h.Step==Set.Pierced||h.Step==Set.Seated||down>=45))releaseHook=true;
            if((awaiting>Self.Seq&&Time.time<hold+.5f)||Time.time<hold)return;
            Act act=Prepare();
            if(glide)
            {
                if(!m.leftButton.isPressed)return;
                if(act==Act.None&&!Working)
                    for(int j=1;j<S.Hooks.Length;j++)
                    {
                        int n=(slot+j)%S.Hooks.Length;
                        if(S.RackNext(Me,n)!=Act.None){slot=n;act=Prepare();break;}
                    }
            }
            else if(releaseHook&&Working)
            {
                if(h.Step==Set.Pierced&&down>=45)act=Act.Seat;
                else if(h.Step==Set.Pierced||h.Step==Set.Seated)act=Act.Park;
                else releaseHook=false;
            }
            else if(m.leftButton.isPressed)
            {
                if(!Working&&!m.leftButton.wasPressedThisFrame)return;
                if(act==Act.Pierce&&across<55||act==Act.Seat&&down<45)return;
                if(act==Act.Park)
                {
                    if(Mathf.Abs(drift)<85)return;
                    act=Act.CrossLead;
                }
                if(act==Act.Untwist&&!m.leftButton.wasPressedThisFrame)return;
            }
            else return;
            if(act==Act.None)return;
            Send(act);awaiting=serial;hold=Time.time+(glide?.4f:.27f);
        }

        string RackPrompt()
        {
            var h=S.Hooks[slot];
            if(h.Claim!=0&&h.Claim!=Me)return $"Deckhand {h.Claim} working   /   choose another slot";
            return Prepare() switch
            {
                Act.Take=>"Hold LMB to take a cut and lift the hook",
                Act.Lift=>"Hold LMB to lift the shank",
                Act.Pierce=>"Drag right to pierce the bait",
                Act.Seat=>"Pull down to seat the cut in the bend",
                Act.Park=>"Release to rack the hook",
                Act.Untwist=>"Crossed leader   /   click to free it",
                Act.Reseat=>"Loose cut   /   hold and pull down to reseat",
                _=>h.Bait?"Baited   /   scroll to select":"Refill the bait tray"
            };
        }
    }
}
