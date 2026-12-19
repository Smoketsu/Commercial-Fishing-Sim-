using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        int handSeq,windRail=-1,windRevision,windFish,handEpoch;
        bool raised;
        float windStart,lowerUntil;
        public void HandleHands(ulong id,HandAction action,int seq,int actor,int rail,int version,int fish,int seen)
        {
            if(net.IsServer && Sailing && epoch==seen)
                sim.HandRequest(id,action,seq,actor,rail,version,fish,vessel.Pose);
        }
        void SendHands(HandAction a)
        {
            local.HandRpc(a,++handSeq,latest.Get(Me).Revision,windRail,windRevision,windFish,latest.Epoch);
        }
        void CancelPass()
        {
            if((raised || windRail>=0 || lowerUntil>Time.unscaledTime) && local!=null && local.IsSpawned)
                SendHands(HandAction.Cancel);
            raised=false;windRail=-1;lowerUntil=0;
        }
        bool CanReceive(Sailor s)
        {
            if(!CrewRules.Available(s,latest.Box.Owner,latest.Line.User) || latest.Fishing.Busy(s.Id) ||
                s.Patch!=0 || pendingPerson!=0 || activeGesture!=0 || CrewRules.Rescue(Focus(s))) return false;
            for(int n=0;n<6;n++) if(latest.Fishing.At(n).Challenger==s.Id) return false;
            return latest.Line.State==RingMode.Rack || Deck.Nearby(s.Pos,s.Mode,latest.Cargo)!=Fixture.Ring;
        }

        // Only a press that began with this held fish can launch it. No held-button auto-repeat.
        void PassInput(Sailor s,Keyboard k,Mouse mouse)
        {
            if(handEpoch!=latest.Epoch) {CancelPass();handEpoch=latest.Epoch;}
            if(mouse==null || !Application.isFocused || s.Mode!=Mode.Deck || k.gKey.wasPressedThisFrame ||
               k.rKey.wasPressedThisFrame || k.eKey.isPressed || k.fKey.wasPressedThisFrame || k.tKey.isPressed ||
               k.spaceKey.wasPressedThisFrame || mouse.rightButton.isPressed)
            {CancelPass();return;}
            int rail=latest.Fishing.Owned(Me);
            var r=latest.Fishing.At(rail);
            var button=mouse.leftButton;
            if(windRail>=0 && (rail!=windRail || r.Revision!=windRevision || r.Fish!=windFish)) CancelPass();
            if(r.Phase==RodPhase.Held)
            {
                raised=false;lowerUntil=0;
                if(button.wasPressedThisFrame && windRail<0)
                {
                    windRail=rail;windRevision=r.Revision;windFish=r.Fish;windStart=Time.unscaledTime;
                    SendHands(HandAction.Wind);
                }
                if(windRail>=0 && button.wasReleasedThisFrame) {SendHands(HandAction.Release);windRail=-1;}
                return;
            }
            if(!CanReceive(s)) {CancelPass();return;}
            if(button.wasPressedThisFrame) {raised=true;SendHands(HandAction.Raise);}
            if(raised && !button.isPressed)
            {
                raised=false;SendHands(HandAction.Lower);
                if(s.Gloves!=0) lowerUntil=Time.unscaledTime+.25f;
            }
        }
        void PassCue(float width,float height)
        {
            if(menu || windRail<0) return;
            float strength=Mathf.Clamp01((Time.unscaledTime-windStart)/(Watch.ChargeTicks*Motor.Dt));
            var old=GUI.color;
            for(int i=0;i<18;i++)
            {
                float a=i*.1848f;
                GUI.color=i<=17*strength ? new Color(.36f,1,.82f):new Color(0,0,0,.55f);
                GUI.DrawTexture(new Rect(width*.5f-2-19*Mathf.Cos(a),height*.5f-2+19*Mathf.Sin(a),3,3),Texture2D.whiteTexture);
            }
            GUI.color=old;
        }
        readonly AudioClip[] hits=new AudioClip[8];
        void ImpactSound(Snapshot next)
        {
            if(latest.Tick==0 || next.Epoch!=latest.Epoch || next.RecoveryClock.Active) return;
            for(int n=0;n<6;n++)
            {
                byte ev=next.Fishing.Event(n);
                if(ev==latest.Fishing.Event(n)) continue;
                int kind=ev&7;
                if(kind==0) continue;
                var after=next.Fishing.At(n);
                var before=latest.Fishing.At(n);
                var material=(FishImpact)kind;
                var point=after.Phase==RodPhase.Thrown ? next.Hull.Local(after.Point):after.Point;
                if(material==FishImpact.Ice)point=next.Hull.Local(Callouts.Point(Anchor.Ice,next.Hull,next.Fishing));
                if(material==FishImpact.Sea)point=before.Phase==RodPhase.Thrown?latest.Hull.Local(before.Point):before.Point;
                if(material==FishImpact.Deck)
                {
                    Spot(fishHit[variant++%3],point,.7f,Bus.Gear,"Fish on deck");
                    continue;
                }
                if(!hits[kind])
                {
                    var rng=new System.Random(961+kind);
                    bool sea=kind==(int)FishImpact.Sea,ice=kind==(int)FishImpact.Ice;
                    float tone=kind switch {1=>712,2=>123,3=>231,4=>1010,5=>78,6=>149,_=>415};
                    float[] samples=new float[sea ? 11200:5200];
                    float low=0;
                    for(int j=0;j<samples.Length;j++)
                    {
                        float t=j/24000f;
                        float noise=(float)rng.NextDouble()*2-1;
                        low=.73f*low+.27f*noise;
                        float splash=ice ? noise*(.38f+.22f*Mathf.Sin(224*t)):low;
                        samples[j]=.58f*splash*Mathf.Exp(-t*(sea ? 8:22))+
                            .23f*Mathf.Sin(6.283f*t*tone)*Mathf.Exp(-t*(kind==1 ? 19:44));
                    }
                    hits[kind]=AudioClip.Create(((FishImpact)kind).ToString(),samples.Length,1,24000,false);
                    hits[kind].SetData(samples,0);
                }
                string words=material==FishImpact.Ice?"Fish in tub":
                    material==FishImpact.Gloves?NameOf(after.Owner)+" · Catch":
                    material==FishImpact.Sea?"Fish overboard":null;
                Spot(hits[kind],point,.68f,Bus.Gear,words);
            }
        }
    }
}
