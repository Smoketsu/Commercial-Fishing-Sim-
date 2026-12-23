using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        public Transform tug;
        public Transform[] hawser;
        public Light beacon;
        ReturnClock returnClock;
        bool skipReturn,showingReturn;
        Recovery shot;
        float shotTime;
        int shotEpoch;

        public bool ReturnDrill(ReturnKind kind)
        {
            if(!net.IsHost || company!=null || local==null || returnClock.Active ||
                (kind!=ReturnKind.Sinking && kind!=ReturnKind.Wipe && kind!=ReturnKind.Late)) return false;
            returnClock=ReturnClock.Begin(kind,sim.Risk.Water);
            sim.Reset();
            vessel.ResetAtSea(false);
            previous=vessel.Pose;
            ReturnWeather();
            epoch++;
            return true;
        }
        public void SkipRecovery()
        {
            if(net.IsHost && returnClock.Active) skipReturn=true;
        }
        void ReturnWeather()
        {
            if(!returnClock.Active) ocean.Set(0,1,0);
            else if(returnClock.Kind==ReturnKind.Sinking && returnClock.Tick<ReturnClock.SinkTicks) ocean.Set(2,1,2);
            else ocean.Set(1,.8f,1);
        }
        void AdvanceReturn()
        {
            if(!skipReturn && !returnClock.FinishStep())
            {
                if(returnClock.Tick==ReturnClock.SinkTicks) ReturnWeather();
                return;
            }
            skipReturn=false;
            returnClock=default;
            ReturnWeather();
            if(company==null) ResetTrial();
        }

        // Sample from the last host tick, coast at most two snapshot periods.
        // A guest missing the transition can start directly on the current shot.
        void ShowReturn()
        {
            var c=latest.RecoveryClock;
            if(!showingReturn || shotEpoch!=latest.Epoch)
            {
                shotEpoch=latest.Epoch;
                StopWeather();
                DangerIdle();
                view.Idle();
                view.fish.Hide();
                view.tote.gameObject.SetActive(false);
                view.ring.gameObject.SetActive(false);
                showingReturn=true;
                jump=menu=inDesk=atHelm=exterior=false;
                activeGesture=0;pendingPerson=0;saleHeld=0;shotTime=0;
                Lock();
            }
            if(harbor.gameObject.activeSelf) harbor.gameObject.SetActive(false);
            float before=shotTime;
            shotTime=c.PresentationTime(before,Time.unscaledTime-received);
            shot=Recovery.Sample(c.Kind,shotTime,c.Side);
            RideSea(ref shot.Boat,ref shot.BoatRotation,Deck.Pick(5,7.5f,14),Deck.Width/3);
            if(!shot.Sinking && !shot.Home) RideSea(ref shot.Tug,ref shot.TugRotation,4,1.6f);
            // Somebody who joins now has no company report yet, so the boat drawn may be the wrong one.
            if(latest.BookRevision!=0 && board==null) shot.Fade=1;
            ReturnSound(before);
            view.hull.SetPositionAndRotation(shot.Boat.U(),shot.BoatRotation.U());
            view.workLight.enabled=shot.Home || shot.Sinking && shotTime<3.85f;
            bool tow=!shot.Sinking && !shot.Home; // The tug and her line are in the picture.
            // PoseLimbs puts the legs, boots and sleeves back, in case that player was walking, climbing or swimming.
            if(shot.Home) PoseLimbs(0,view.ShowSkipper(new Frame(shot.Boat,shot.BoatRotation,V.Zero,V.Zero,V.Zero)),default);
            if(tug.gameObject.activeSelf!=tow) tug.gameObject.SetActive(tow);
            if(tow)
            {
                tug.SetPositionAndRotation(shot.Tug.U(),shot.TugRotation.U());
                beacon.intensity=reducedFlashes?95:35+470*Mathf.Pow(Mathf.Max(0,Mathf.Sin(shot.TowTime*8)),4);
            }
            Vector3 a=shot.Hawser(0).U();
            for(int i=0;i<hawser.Length;i++)
            {
                var piece=hawser[i];
                if(piece.gameObject.activeSelf!=tow) piece.gameObject.SetActive(tow);
                if(!tow) continue;
                var b=shot.Hawser((i+1f)/hawser.Length).U();
                piece.SetPositionAndRotation((a+b)*.5f,Quaternion.LookRotation(b-a));
                piece.localScale=new Vector3(.11f,.11f,(b-a).magnitude+.016f);
                a=b;
            }
            ReturnWash();
            Rain(shot.Sinking ? .9f:0,-1);
            float lens=shot.Sinking ? 32:shot.TowTime<(shot.Home ? Recovery.Cut:3.6f) ? 28:31;
            eyes.fieldOfView=2*Mathf.Rad2Deg*Mathf.Atan(18/(lens*Mathf.Clamp(eyes.aspect,.8f,16f/9)));
            eyes.transform.SetPositionAndRotation(shot.Eye.U(),Quaternion.LookRotation((shot.Focus-shot.Eye).U()));
        }
        void ReturnWash()
        {
            // Reuse the crest pool. Only the surface foam samples HDRP.
            float strength=shot.Sinking ? shot.Wash:shot.Wake;
            for(int j=0;j<view.crest.Length;j++)
            {
                var foam=view.crest[j];
                foam.gameObject.SetActive(strength>.015f);
                if(strength<=.015f) continue;
                float sign=j%2==0 ? -1:1;
                float u=Mathf.Repeat(j*.213f+shotTime*.32f,1);
                var p=shot.Boat.U();
                if(shot.Sinking)
                    p+=new Vector3(sign*(2.12f+.62f*u),0,(j-12.5f)*.48f);
                else
                {
                    if(j%4<2 && !shot.Home) p=shot.Tug.U();
                    p+=new Vector3(sign*(2.24f+1.7f*u),0,3-13*u);
                }
                p.y=ocean.DisplayHeight(p.N())+.025f;
                foam.position=p;
                foam.localScale=new Vector3(.52f,.22f,2.75f)*(strength*(1.1f-u*.65f));
            }
        }
        void ClearReturn()
        {
            if(!showingReturn) return;
            showingReturn=false;
            StopWeather();
            Rain(0,0);
            tug.gameObject.SetActive(false);
            foreach(var piece in hawser) piece.gameObject.SetActive(false);
            foreach(var foam in view.crest) foam.gameObject.SetActive(false);
            view.ring.gameObject.SetActive(true);
            view.tote.gameObject.SetActive(true);
            eyes.fieldOfView=fov;
            harbor.gameObject.SetActive(local!=null && board!=null);
            menu=false;
            if(local!=null) {if(AtPier) Unlock();else Lock();}
        }
        // Lifts and tilts a boat of the shot with the sea under her, so she neither hovers over a trough nor dives into a crest.
        // at, turn: her place and tilt as on flat water, changed here. half, side: metres from her middle to where the sea is
        // measured, toward the bow and stern and toward each side.
        void RideSea(ref V at,ref System.Numerics.Quaternion turn,float half,float side)
        {
            V middle=at;
            float Sea(float x,float z)=>ocean.DisplayHeight(middle+new V(x,0,z)); // She runs along Z, so X is her starboard side.
            float bow=Sea(0,half),stern=Sea(0,-half),port=Sea(-side,0),starboard=Sea(side,0); // Water heights, metres.
            at.Y+=(bow+stern+port+starboard)/4;
            var tilt=Quaternion.Euler(-Mathf.Atan2(bow-stern,2*half)*Mathf.Rad2Deg,0,Mathf.Atan2(starboard-port,2*side)*Mathf.Rad2Deg);
            turn=(tilt*turn.U()).N();
        }
        void RecoveryHud(float width,float height)
        {
            var c=latest.RecoveryClock;
            var old=GUI.color;
            GUI.color=new Color(0,0,0,shot.Fade);
            GUI.DrawTexture(new Rect(0,0,width,height),Texture2D.whiteTexture);
            GUI.color=old;
            string boat=Deck.Pick("Tin Minnow","Blue Heron","Northbound"); // The boat in the picture.
            string title=shot.Sinking ? $"FLOODING     /     {boat} sinking" :
                shot.Home ? shot.TowTime<Recovery.Cut ? "DAY OVER     /     Heading home" : "BUYER CLOSED     /     Half price, no credit" :
                shot.TowTime>=3.6f ? $"PIER 07     /     Towing {boat} home" :
                c.Kind==ReturnKind.Sinking ? "LATER     /     Refloated and under tow" :
                "CREW RECOVERED     /     Tow dispatched";
            GUI.Box(new Rect(width/2-236,height-92,472,28),title);
            GUI.Label(new Rect(26,height-48,530,28),net.IsHost ? "Space    Skip for crew        Esc    Menu":"Esc    Menu");
            if(menu && GUI.Button(new Rect(width/2-90,height/2-18,180,36),"Disconnect")) net.Shutdown();
        }
    }
}
