using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow
{
    // A round as the host sends it, at each change. Complete every time. The picks are left out until both hands are out.
    public struct SlapImage : INetworkSerializeByMemcpy { public SlapRound Round; }

    // Rock paper scissors between two crewmates. The winner slaps the loser. Core/SlapGame.cs has the rules.
    public sealed partial class SeaTrial
    {
        SlapRound slapSeen;         // The round as this screen last heard it.
        float slapAt;               // Unscaled time in seconds when it arrived.
        HandSign slapMine;          // This player's own pick, which the host does not send back.
        bool slapHeard;             // The slap of this round has sounded.

        float SlapAge=>Time.unscaledTime-slapAt;
        // Standing in a round whose count has begun. The host holds both still as well.
        bool SlapPlanted
        {
            get
            {
                if(!slapSeen.Planted || !slapSeen.Has(Me))return false;
                var s=latest.Get(Me);
                return s.Afoot && s.Thrown==0;
            }
        }
        void RemoveSlap(){slapSeen=default;slapMine=HandSign.None;slapHeard=false;}

        // Host. target: the crewmate asked, or 0 when sign is a pick.
        public void HandleSlap(ulong id,ulong target,HandSign sign)
        {
            if(!net.IsServer || !Sailing && !AtQuay)return;
            if(target!=0)sim.AskSlap(id,target);else sim.PickSlap(id,sign);
        }
        // Host, once per tick before the crew move. Changes commands, so that nobody walks out of a slap.
        void StepSlap(Frame pose)
        {
            if(!Sailing && !AtQuay)sim.Slap=default;
            if(sim.Slap.B==PracticeId) // The practice partner always says yes.
            {
                sim.AskSlap(PracticeId,sim.Slap.A);
                sim.PickSlap(PracticeId,(HandSign)Random.Range(1,4));
            }
            sim.StepSlap(commands,pose);
            var now=sim.Slap.Seen;
            if(now.Phase==slapSeen.Phase && now.A==slapSeen.A && now.B==slapSeen.B && now.Ready==slapSeen.Ready)return;
            ReadSlap(new SlapImage{Round=now});
            if(net.ConnectedClientsIds.Count>1)local.SlapChangeRpc(new SlapImage{Round=now});
        }
        public void ReadSlap(SlapImage image)
        {
            var was=slapSeen;slapSeen=image.Round;
            var now=slapSeen;
            if(now.Phase!=was.Phase || now.A!=was.A || now.B!=was.B){slapAt=Time.unscaledTime;slapHeard=false;}
            if(now.Phase!=SlapPhase.Choosing || was.Phase!=SlapPhase.Choosing)slapMine=HandSign.None;
            if(now.Phase==SlapPhase.Asked && now.B==Me)SlapSound("Latch",now.A,.6f,null);
            if(now.Phase!=SlapPhase.None || !was.Has(Me))return;
            if(was.Phase==SlapPhase.Asked){if(was.A==Me)Caption(NameOf(was.B)+" did not answer",3);}
            else if(was.Phase!=SlapPhase.Slapping)Caption("Rock paper scissors called off",3);
        }
        void SlapSound(string clip,ulong who,float gain,string words)
        {
            var s=latest.Get(who);
            if(s.Id!=0)Spot(clip,latest.Hull.Local(s.World(latest.Hull))+System.Numerics.Vector3.UnitY*1.5f,gain,Bus.Gear,words);
        }

        // The crewmate this player could ask now, or 0.
        ulong SlapTarget()
        {
            if(slapSeen.Phase!=SlapPhase.None || latest.Pranks==0 || HarpoonMine)return 0;
            var self=latest.Get(Me);self.Yaw=yaw;
            if(PelicanBy(self)>=0)return 0; // L is for the pelican then.
            if(!SlapRound.Free(self,latest.Fishing,latest.Box.Owner,latest.Line.User))return 0;
            ulong found=0;float best=float.MaxValue; // The best placed so far, and how well.
            for(int i=0;i<6;i++)
            {
                var s=latest.At(i);float score=SlapRound.Score(self,s);
                if(score<best && !Harpooning(s.Id) && SlapRound.Free(s,latest.Fishing,latest.Box.Owner,latest.Line.User)){best=score;found=s.Id;}
            }
            return found;
        }
        // At sea and in port, every frame while this player can act. True when the keys belong to the game this frame.
        bool SlapInput(Keyboard k)
        {
            if(SlapPlanted){clearing=tuning=kneeling=false;aimedBolt=-1;CancelPass();return true;} // The repair waits: they look up from the hook or the bolts.
            if(k.lKey.wasPressedThisFrame)
            {
                ulong target=slapSeen.Phase==SlapPhase.Asked && slapSeen.B==Me ? slapSeen.A:SlapTarget();
                if(target!=0)local.SlapRpc(target,HandSign.None);
                return target!=0;
            }
            if(slapSeen.Phase!=SlapPhase.Choosing || !slapSeen.Has(Me))return false;
            var sign=k.digit1Key.wasPressedThisFrame ? HandSign.Rock:k.digit2Key.wasPressedThisFrame ? HandSign.Paper:
                k.digit3Key.wasPressedThisFrame ? HandSign.Scissors:HandSign.None;
            if(sign==HandSign.None)return false;
            if(slapMine==HandSign.None){slapMine=sign;local.SlapRpc(0,sign);}
            return true;
        }

        // The arm of player id now. False when it is not in the game.
        bool SlapArm(ulong id,out HandSign sign,out System.Numerics.Vector3 reach,out System.Numerics.Vector3 way,out System.Numerics.Vector3 palm)
        {
            var r=slapSeen;
            // Until the hands are out everybody shows a fist. The slap itself is an open hand.
            sign=r.Phase==SlapPhase.Counting ? HandSign.Rock:r.Phase==SlapPhase.Slapping ? HandSign.Paper:r.Sign(id);
            float swat=SwatTime(id); // Slapping a pelican.
            if(swat>=0){sign=HandSign.Paper;return SlapMotion.Arm(SlapPhase.Slapping,true,swat,out reach,out way,out palm);}
            reach=way=palm=default;
            return r.Has(id) && SlapMotion.Arm(r.Phase,r.Winner==id,SlapAge,out reach,out way,out palm);
        }
        // Every frame, after the crew are posed.
        void ShowSlap()
        {
            for(int i=0;i<6;i++)
            {
                ulong id=display.At(i).Id;
                if(!view.sailors[i].gameObject.activeInHierarchy)continue; // This player's own hidden body would never put the hand down again.
                if(SlapArm(id,out var sign,out var reach,out var way,out var palm))
                    view.Figure(i)?.Play(sign,reach.U(),way.U(),palm.U(),slapSeen.Phase==SlapPhase.Slapping || SwatTime(id)>=0);
            }
            if(slapHeard || slapSeen.Phase!=SlapPhase.Slapping || SlapAge<(SlapRound.Slap-SlapRound.After)*Motor.Dt)return;
            slapHeard=true;
            SlapSound(variant++%2==0?"Smack0":"Smack1",slapSeen.Winner,1,NameOf(slapSeen.Winner)+" slapped "+(slapSeen.Loser==Me ? "you":NameOf(slapSeen.Loser)));
        }
        // This player's own sleeves while playing. False leaves them to the usual hands.
        bool SlapHands(Sailor s)
        {
            if(exterior || !s.Afoot || s.Thrown!=0 || !SlapArm(Me,out var sign,out var reach,out var way,out var palm))return false;
            var stand=s.Local ? display.Hull.Rotation.U():Quaternion.identity;
            armRenderer.enabled=true;
            armRenderer.transform.SetPositionAndRotation(eyes.transform.position,stand*Quaternion.Euler(0,yaw,0));
            SlapMotion.Sleeves(oilskins,sign,reach,way,palm);
            ShowOwnArms();
            return true;
        }

        static DeckIcon SlapIcon(HandSign sign)=>sign==HandSign.Rock ? DeckIcon.Rock:sign==HandSign.Paper ? DeckIcon.Paper:
            sign==HandSign.Scissors ? DeckIcon.Scissors:DeckIcon.None;
        // Added to a crewmate's name plate. target: who this player could ask now.
        string SlapTag(ulong id,ulong target)=>
            slapSeen.Phase==SlapPhase.Shown && slapSeen.Has(id) ? " · "+slapSeen.Sign(id):id==target ? "     L  Rock paper scissors":"";
        // The words of a round for the two who play it. w, h: screen size in readout units.
        void SlapHud(float w,float h)
        {
            var r=slapSeen;
            if(!r.Has(Me) || r.Phase==SlapPhase.Asked && PelicanBy(latest.Get(Me))>=0)return; // L is for the pelican then.
            string other=NameOf(r.A==Me ? r.B:r.A);
            float y=h*.24f;
            void Say(string text,Color tint,HandSign sign=HandSign.None,float fill=-1,int size=22)
            {
                float wide=Mathf.Min(620,TextWidth(text,size)+80);
                Tile((w-wide)/2,y,wide,50,text,tint,SlapIcon(sign),size,fill);
            }
            float Left(ushort ticks)=>Mathf.Clamp01(1-SlapAge/(ticks*Motor.Dt)); // Share of the phase still to come.
            switch(r.Phase)
            {
                case SlapPhase.Asked when r.B==Me:
                    Say("L  Play rock paper scissors with "+other,honey,HandSign.None,Left(SlapRound.Ask));break;
                case SlapPhase.Asked:Say("Waiting for "+other+" to say yes",seaGlass,HandSign.None,Left(SlapRound.Ask));break;
                case SlapPhase.Choosing when slapMine!=HandSign.None:
                    Say(slapMine+" · Waiting for "+other,seaGlass,slapMine,Left(SlapRound.Choose));break;
                case SlapPhase.Choosing:
                    Say("Pick one · Loser gets slapped",honey,HandSign.None,Left(SlapRound.Choose));
                    for(int n=1;n<=3;n++)
                        Tile(w/2-279+(n-1)*189,y+56,180,50,n+"  "+(HandSign)n,honey,SlapIcon((HandSign)n),22);
                    break;
                case SlapPhase.Counting:
                    int beat=Mathf.Clamp((int)(SlapAge/.5f),0,2)+1; // Rock, paper, scissors in turn.
                    Say((HandSign)beat+"…",honey,HandSign.None,-1,32);break;
                case SlapPhase.Shown:
                    var mine=r.Sign(Me);var theirs=r.Sign(r.A==Me ? r.B:r.A);
                    if(r.Winner==0)Say("Both "+mine+" · Go again!",honey,mine);
                    else if(r.Winner==Me)Say($"{mine} beats {theirs} · You win!",seaGlass,mine);
                    else Say($"{theirs} beats {mine} · Here it comes!",signalRed,theirs);
                    break;
                case SlapPhase.Slapping:if(slapHeard)Say("SLAP!",r.Winner==Me ? seaGlass:signalRed,HandSign.None,-1,32);break;
            }
        }
    }
}
