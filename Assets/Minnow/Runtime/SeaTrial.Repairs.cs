using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using Box=Minnow.DeckLayout.Box;

namespace Minnow
{
    // The player's side of the two repair games: pulling weed off the intake, and bolting a plate over a leak.
    // The host decides everything in Core/Repairs.cs. This file reads the mouse and draws what the host sent back.
    public sealed partial class SeaTrial
    {
        bool clearing;          // This player has the hook on the intake.
        float hook;             // Where the hook points, 0 to Weed.Steps. Kept here so it follows the mouse without delay.
        int seenClear;          // Instruments.Clear in the last frame, to notice a strand coming out or the hook slipping.
        float movedAt;          // When the strand last moved, to tell a stuck one.
        int nudge;              // After a slip: the way to turn, -1 left or 1 right. 0 before the first slip on a strand.
        string letGo;           // Why the player must release the button before pulling again, or null.
        int aimedBolt=-1;       // Bolt the player means, or -1. See Plate.Aim.
        readonly float[] boltNear=new float[Plate.Bolts]; // How close each bolt is to the middle of the view, 1 at most.
        static bool Turning=>Mouse.current!=null && Mouse.current.leftButton.isPressed || Keyboard.current!=null && Keyboard.current.tKey.isPressed;
        bool kneeling;          // The view is down at the plate, where the bolts are easy to tell apart.
        const float KneelEye=.98f; // Eye height at the plate and at the engine, metres above the deck. Only the view drops, not the body.
        float leaned;           // How far the view has moved in over the strainer, 0 to 1.
        int helper;             // Crew slot of the player last seen with the hook.
        float helping;          // How far that crewmate has crouched at the strainer, 0 to 1.
        Light strainerLamp;     // Lights the basket while the view is in. Below deck it is too dark to see the weed.
        readonly float[] hung=new float[2]; // How far each side's plate has swung into place, 0 to 1.
        float strainerOpen;     // How far the strainer's flap and lid are open, 0 to 1.
        float strainerFill=1;   // How far the water stands in its basket, 0 to 1.
        int foulSeen;           // Instruments.Blocked in the last frame, to notice a new clog.
        float weedMovedAt=-9;   // Time.time when weed was last part way out, so a slipped hook doesn't shut the lid for the rest of the crew.
        readonly float[] strandOut=new float[Weed.Strands]; // How far each strand is on its way from the basket to the grate, 0 to 1.
        Texture2D hookArc;      // The half circle the hook turns through.
        readonly Texture2D[] boltRings=new Texture2D[Plate.Tight+1]; // A bolt's ring at each tightness.

        void PrepareRepairs()
        {
            hookArc=BakeDial(RepairDial.Width,RepairDial.Height,RepairDial.Arc);
            for(int n=0;n<boltRings.Length;n++)boltRings[n]=BakeDial(RepairDial.Ring,RepairDial.Ring,RepairDial.Bolt(n));
        }
        void DisposeRepairs()
        {
            Destroy(hookArc);
            foreach(var ring in boltRings)Destroy(ring);
        }
        bool RepairFree(Sailor s)=>s.Mode==Mode.Deck && !CrewRules.Rescue(Focus(s)) &&
            DeckDisplay.Free(s,latest.Fishing,latest.Box.Owner,latest.Line.User);
        // Whether this player could work the intake now.
        bool CanClear(Sailor s)
        {
            var p=latest.Panel;
            return p.Blocked!=0 && latest.Hatch!=0 && Danger.AtLocker(s.Pos) && RepairFree(s) &&
                (p.Engineer==0 || latest.At(p.Engineer-1).Id==Me);
        }
        // The leaking side this player can work at now, or 0. A plate that hangs there needs no patch in hand.
        int SealSide(Sailor s)
        {
            int side=Danger.Nearby(s.Pos);
            return side!=0 && latest.Risk.Water.Open(side) && (s.Patch!=0 || latest.Panel.Plate(side)!=0) && RepairFree(s)?side:0;
        }

        // Moves the view in over the open strainer, from the side where the player stands. The body stays where it is.
        // s: this player. f: the boat as drawn.
        void LeanIn(Sailor s,Frame f)
        {
            leaned=Mathf.MoveTowards(leaned,clearing?1:0,Time.deltaTime*2.5f);
            if(leaned==0){if(strainerLamp)strainerLamp.enabled=false;return;}
            LightStrainer();
            var basket=service.Root.localPosition+Vector3.forward*.026f; // Middle of its mouth, in the boat's own metres.
            var side=StrainerSide(f.Local(s.World(f)).U()-basket);
            float ease=Mathf.SmoothStep(0,1,leaned);
            eyes.transform.position=Vector3.Lerp(eyes.transform.position,
                view.hull.TransformPoint(basket+Vector3.ClampMagnitude(side,.3f)+Vector3.up*.55f),ease);
            eyes.fieldOfView=Mathf.Lerp(fov,Mathf.Min(fov,55),ease);
        }
        // The way from the strainer to whoever works it, on the level. way: from the basket to where they stand, in the boat's own metres.
        static Vector3 StrainerSide(Vector3 way)
        {
            way.y=0;
            if(Deck.Big)way.z=Mathf.Max(way.z,.6f*Mathf.Abs(way.x)); // The engine is aft of the strainer. Stay clear of it.
            return way;
        }
        // Whether to work the hook with the left arm. On the bigger boats the engine is on the right of whoever stands to port of the
        // strainer, and the right sleeve would go into it. at: where they are, in the boat's own metres.
        bool LeftHanded(Vector3 at)=>Deck.Big && at.x<service.Root.localPosition.x;
        // Shows a crewmate at the strainer, crouched with a hand on the hook. Drawing only: they are drawn next to it even when they
        // stand farther off. After ShipView has posed everybody. p: the engine panel to show. True while their hand is on the hook.
        bool ShowHelper(Instruments p)
        {
            bool at=p.Blocked!=0 && p.Engineer!=0 && strainerOpen>0; // Somebody is at it now.
            if(at)helper=p.Engineer-1;
            helping=Mathf.MoveTowards(helping,at?1:0,Time.deltaTime*2.5f);
            var s=display.At(helper);
            if(helping==0 || s.Id==0 || s.Id==Me || s.Mode!=Mode.Deck)return false;
            var model=view.sailors[helper];
            var basket=service.Root.localPosition+Vector3.forward*.026f; // Middle of its mouth, in the boat's own metres.
            var feet=view.hull.InverseTransformPoint(model.position);
            var side=StrainerSide(feet-basket).normalized;
            if(side==Vector3.zero)side=Vector3.forward;                  // They stand right over it.
            var spot=basket+side*.45f;spot.y=feet.y;
            float ease=Mathf.SmoothStep(0,1,helping);
            model.SetPositionAndRotation(view.hull.TransformPoint(Vector3.Lerp(feet,spot,ease)),
                Quaternion.Slerp(model.rotation,view.hull.rotation*Quaternion.LookRotation(-side),ease));
            if(at)model.localScale=new Vector3(1,1.16f/1.78f,1);         // As for a duck. The modelled crew bend their knees instead.
            float lift=Weed.Pull(p.Clear)/(float)Weed.Full;
            service["hook"].localPosition=new Vector3(0,.026f,.02f-.08f*lift);
            service["hook"].localRotation=Quaternion.Euler(0,0,-Mathf.Atan2(-side.x,-side.z)*Mathf.Rad2Deg); // Nobody sends its angle.
            var handle=service["hook"].TransformPoint(0,0,-.17f);
            var figure=view.Figure(helper);
            int hand=LeftHanded(feet)?0:1;
            if(figure)figure.Take(handle,ease,hand);else view.Reach(helper,hand,handle);
            return at && helping==1;
        }
        // Shines down on the basket from 1.05 metres above it, clear of the hand. It goes out with the strainer when the hatch closes.
        void LightStrainer()
        {
            if(!strainerLamp)
            {
                strainerLamp=new GameObject("Strainer lamp").AddComponent<Light>();
                strainerLamp.transform.SetParent(service.Root,false);
                strainerLamp.transform.localPosition=new Vector3(0,.026f,-1.05f); // The strainer lies on its back, so -z is up.
                strainerLamp.type=LightType.Spot;
                if(!strainerLamp.GetComponent<HDAdditionalLightData>())strainerLamp.gameObject.AddComponent<HDAdditionalLightData>();
                strainerLamp.lightUnit=LightUnit.Candela;
                strainerLamp.shadows=LightShadows.None;
                strainerLamp.range=2;strainerLamp.spotAngle=70;strainerLamp.innerSpotAngle=30;
                strainerLamp.color=new Color(1,.93f,.82f);
            }
            strainerLamp.intensity=12800*leaned*DayExposure;             // Candela. Trial.
            strainerLamp.enabled=true;
        }
        // True while the hook has the mouse, so the view stays on the strainer.
        bool ClearInput(Sailor self,Keyboard k,Mouse mouse)
        {
            if(!clearing)
            {
                if(mouse==null || !k.bKey.wasPressedThisFrame || !CanClear(self))return false;
                clearing=true;hook=Weed.Steps/2;nudge=0;letGo=null;seenClear=latest.Panel.Clear;movedAt=Time.unscaledTime;
                return true;
            }
            bool leave=k.bKey.wasPressedThisFrame || k.eKey.wasPressedThisFrame || k.gKey.wasPressedThisFrame || k.spaceKey.wasPressedThisFrame ||
                k.wKey.isPressed || k.aKey.isPressed || k.sKey.isPressed || k.dKey.isPressed;
            if(mouse==null || leave || !CanClear(self)){clearing=false;return leave;}
            hook=Mathf.Clamp(hook+mouse.delta.ReadValue().x*sensitivity*.5f,0,Weed.Steps);
            FaceService(service.Root.TransformPoint(0,.026f,0)); // Onto the strainer.
            int now=latest.Panel.Clear,strand=Weed.Strand(now); // now: progress. strand: strands already out.
            bool pulling=mouse.leftButton.isPressed;
            if(now>seenClear)movedAt=Time.unscaledTime;
            if(strand!=Weed.Strand(seenClear)){nudge=0;if(pulling)letGo="Strand out";}
            else if(pulling && Weed.Pull(now)==0 && Weed.Pull(seenClear)>0)
            {
                letGo="Hook slipped";
                nudge=Weed.Give(latest.Panel.Blocked,strand)<hook?-1:1;
            }
            if(!pulling){letGo=null;movedAt=Time.unscaledTime;}
            seenClear=now;
            return true;
        }
        // Finds the bolt the player looks at. True while the button works the plate, so it does nothing else.
        bool SealInput(Sailor self,Mouse mouse)
        {
            int side=SealSide(self);
            if(side==0 || latest.Panel.Plate(side)==0 || !plates[side-1]){aimedBolt=-1;kneeling=false;return side!=0 && mouse!=null && mouse.leftButton.isPressed;}
            // Kneel once the player stops and looks at the plate. The looser second limit keeps it from flickering.
            float toward=Vector3.Dot(eyes.transform.forward,(plates[side-1].position-eyes.transform.position).normalized);
            kneeling=Fishery.Flat(self.Velocity).Length()<1 && toward>(kneeling?.5f:.75f);
            for(int b=0;b<Plate.Bolts;b++)
                boltNear[b]=Vector3.Dot(eyes.transform.forward,(BoltHead(side,b)-eyes.transform.position).normalized);
            aimedBolt=Plate.Aim(latest.Panel.Plate(side),aimedBolt,Turning,boltNear);
            return mouse!=null && mouse.leftButton.isPressed;
        }
        // Adds the repair games to this tick's input. cmd: the input so far.
        void RepairCommand(Sailor self,ref Command cmd)
        {
            bool pull=Mouse.current!=null && Mouse.current.leftButton.isPressed;
            if(clearing)
            {
                cmd.Panel=(byte)(Weed.Hook+Mathf.RoundToInt(hook));
                cmd.X=cmd.Z=0;cmd.Keys=pull && strainerOpen==1?Buttons.Work:0; // Nothing to pull until the lid is off.
                return;
            }
            if(tuning){Tuning.Pack(ref cmd,hands);return;}
            if(Time.unscaledTime<settled){cmd.X=0;cmd.Z=Mathf.Max(0,cmd.Z);} // W still walks: it is not one of the game's keys.
            if(SealSide(self)==0)return;
            cmd.Panel=(byte)(aimedBolt<0?0:Plate.First+aimedBolt);
            cmd.Keys&=~Buttons.Reel;
            if(pull)cmd.Keys|=Buttons.Work;
        }

        // Where bolt b sits on the plate model, metres from the plate's middle. Matches Tools/Engineering/models.py.
        static Vector3 BoltSpot(int b)=>new Vector3(b%2==0?-.165f:.165f,b<2?.1f:-.1f,-.036f);
        // side: 1 port, 2 starboard. Where the head of bolt b is now, in the world. It moves in as the bolt tightens.
        Vector3 BoltHead(int side,int b)=>plates[side-1].Find(boltNames[b]).TransformPoint(0,0,-.03f);
        // side: 1 port, 2 starboard. plate: its byte. done: sealed for good.
        void PlateView(int side,int plate,bool done)
        {
            int i=side-1;float sign=side==1?-1:1;
            var root=plates[i];
            hung[i]=done?1:Mathf.MoveTowards(hung[i],1,Time.deltaTime*3);
            float sum=0,pitchOff=0,yawOff=0; // sum: total tightness. The others: how much further in the top and the left are.
            for(int b=0;b<Plate.Bolts;b++)
            {
                int level=done?Plate.Tight:Plate.Level(plate,b);
                bool mine=!done && b==aimedBolt && latest.Get(Me).Repair>0 && SealSide(latest.Get(Me))==side;
                float turn=level+(mine?latest.Get(Me).Repair/(float)Plate.Turn:0);
                sum+=turn;pitchOff+=b<2?turn:-turn;yawOff+=b%2==0?turn:-turn;
                var bolt=root.Find(boltNames[b]);
                bolt.localPosition=BoltSpot(b)+Vector3.back*(.015f*(Plate.Tight-turn));
                bolt.localRotation=Quaternion.Euler(0,0,-170*turn);
                if(mine)root.Find("wrench").SetLocalPositionAndRotation(BoltSpot(b)+Vector3.back*(wrenchLift+.015f*(Plate.Tight-turn)),
                    Quaternion.Euler(0,0,60-120*(turn-level)));
            }
            var self=latest.Get(Me);
            root.Find("wrench").gameObject.SetActive(!done && self.Repair>0 && aimedBolt>=0 && SealSide(self)==side);
            bool surge=Plate.Surging(latest.Risk.Until);
            float shake=done?0:(surge?1.6f:.35f)*(1-sum/8)*Mathf.Sin(Time.time*47);
            root.localRotation=Quaternion.Euler(0,sign*90,0)*Quaternion.Euler(pitchOff*1.1f+shake,-yawOff*1.1f,0);
            root.localPosition=SeamPlate(side)+Vector3.down*(.39f*(1-hung[i]))+Vector3.left*(sign*.004f*(8-sum));
            var jet=root.Find("jet");
            jet.gameObject.SetActive(!done && hung[i]>=1);
            jet.localScale=Vector3.one*((surge?1.12f:.98f)-.012f*sum+.03f*Mathf.Sin(Time.time*39));
        }
        static readonly string[] boltNames={"bolt0","bolt1","bolt2","bolt3"};
        // p: the engine panel to show.
        void StrainerView(Instruments p)
        {
            // The whole job, so the player sees what they are doing: the valve on the hull shuts, the flap turns over, the lid comes
            // off, each strand comes out and lands beside it. Then the valve opens, water fills the basket and it all closes again.
            float dt=Time.deltaTime;
            bool blocked=p.Blocked!=0;
            if(p.Blocked!=foulSeen){if(blocked){System.Array.Clear(strandOut,0,Weed.Strands);weedMovedAt=-9;}foulSeen=p.Blocked;}
            if(p.Clear!=0)weedMovedAt=Time.time;
            bool open=clearing || blocked && Time.time-weedMovedAt<3 || !blocked && strainerOpen>0 && strainerFill<1;
            strainerFill=Mathf.MoveTowards(strainerFill,blocked?0:1,dt*.8f);
            strainerOpen=Mathf.MoveTowards(strainerOpen,open?1:0,dt*1.25f);
            var turned=Quaternion.Euler(-90*Mathf.Clamp01(strainerOpen*4)*(1-Mathf.Clamp01(strainerFill*4)),0,0); // The valve's lever: across the pipe is shut.
            service["valve0"].localRotation=service["valve1"].localRotation=turned;
            service["gate"].localRotation=Quaternion.Euler(0,-180*Mathf.SmoothStep(0,1,strainerOpen*2.5f-.4f),0);
            float off=Mathf.SmoothStep(0,1,strainerOpen*2-1); // How far the lid is on its way to the grate, or to the floor on the bigger boats.
            service["lid"].localPosition=Vector3.Lerp(new Vector3(0,.026f,0),Deck.Big?new Vector3(-.22f,.1f,.393f):new Vector3(-.36f,.026f,-.087f),off)
                +Vector3.back*(.12f*Mathf.Sin(Mathf.PI*off));
            service.Show("water",strainerOpen>0);
            service["water"].localPosition=new Vector3(0,.026f,Mathf.Lerp(.17f,.045f,strainerFill));
            service["water"].localRotation=Quaternion.Euler(0,0,Time.time*200*strainerFill);
            int out_=blocked?Weed.Strand(p.Clear):Weed.Strands;                        // Strands already pulled out.
            for(int n=0;n<Weed.Strands;n++)
            {
                bool loose=n<out_;                                                     // This one is out of the basket.
                float pull=n==out_?Weed.Pull(p.Clear)/(float)Weed.Full:0;              // How far this one has come.
                strandOut[n]=loose?Mathf.MoveTowards(strandOut[n],1,dt*2):0;
                if(loose)pull=1-strandOut[n];
                service.Show(strandNames[n],loose?strainerOpen>0:blocked);
                var strand=service[strandNames[n]];
                var lifted=new Vector3(0,.026f,.04f-.11f*(loose?1:pull));
                strand.localPosition=Vector3.Lerp(lifted,Deck.Big?new Vector3(.02f-.125f*n,.22f+.015f*n,.408f):strandSpots[n],strandOut[n])
                    +Vector3.back*(.1f*Mathf.Sin(Mathf.PI*strandOut[n]));
                strand.localScale=new Vector3(1-.25f*pull,1-.25f*pull,1+2*pull);
            }
            bool shared=ShowHelper(p);                                                 // A crewmate has the hook.
            service.Show("hook",(clearing || shared) && strainerOpen==1);
            if(!clearing)return;
            // The hook's middle points up on the screen. The strainer lies flat, so that is where the player faces.
            float up=yaw;
            float lift=Weed.Pull(p.Clear)/(float)Weed.Full;
            service["hook"].localPosition=new Vector3(0,.026f,.02f-.08f*lift);
            service["hook"].localRotation=Quaternion.Euler(0,0,-up-(hook-Weed.Steps/2)*3);
        }
        // Where each strand lands on the Tin Minnow's grate, metres in the strainer's own axes.
        static readonly Vector3[] strandSpots={new Vector3(-.22f,.21f,-.072f),new Vector3(-.36f,.23f,-.072f),new Vector3(-.29f,.36f,-.072f)};
        static readonly string[] strandNames={"weed0","weed1","weed2"};

        // The prompt for either game, or null when this player is at neither. fill: how full the prompt's bar is, or -1.
        string RepairHint(Sailor self,out float fill)
        {
            fill=-1;
            if(clearing)
            {
                if(strainerOpen<1)return "Opening the strainer";
                if(letGo!=null)return "Release LMB  "+letGo;
                return Time.unscaledTime-movedAt>.25f && Weed.Pull(latest.Panel.Clear)>0?"Stuck. Turn the hook":"Hold LMB  Pull     Mouse  Turn hook";
            }
            int side=SealSide(self);
            if(side==0)return null;
            int plate=latest.Panel.Plate(side),phase=Plate.Phase(latest.Risk.Until);
            if(plate==0)return "LMB  Hang plate";
            // Stop a little after the shove, so that nobody lets go too early.
            if(phase>=Plate.Surge-Plate.Kick-5 && phase<Plate.Surge+Plate.Warn)
            {
                fill=1-(phase-(Plate.Surge-Plate.Kick-5))/(float)(Plate.Warn+Plate.Kick+5);
                return "Hold Q  Lean on the plate";
            }
            if(aimedBolt<0)return "Look at a bolt";
            if(!Plate.Turns(plate,aimedBolt))
            {
                string state=Plate.Level(plate,aimedBolt)==Plate.Tight?"Tight":"Snug";
                return Mouse.current!=null && Mouse.current.leftButton.isPressed?"Release LMB  "+state:state+". Try another bolt";
            }
            fill=self.Repair/(float)Plate.Turn;
            return "Hold LMB  Tighten";
        }
        // w, h: the screen in HUD units.
        void DrawRepairs(Sailor self,float w,float h)
        {
            if(clearing)DrawHook(w,h);
            int side=SealSide(self);
            if(side!=0 && plates[side-1] && latest.Panel.Plate(side)!=0)DrawBolts(side);
        }
        void DrawHook(float w,float h)
        {
            var p=latest.Panel;
            float x=w/2,y=h/2; // The half circle's centre: the strainer is in the middle of the view.
            GUI.DrawTexture(new Rect(x-RepairDial.Width/2,y-RepairDial.Height+10,RepairDial.Width,RepairDial.Height),hookArc);
            float pull=Weed.Pull(p.Clear)/(float)Weed.Full;
            var tint=pull<.4f?signalRed:pull<.75f?honey:seaGlass; // The further it comes, the closer the hook is.
            var old=GUI.matrix;
            // The needle's art points right. Step 0 is left, so half a turn back.
            GUI.matrix=old*Matrix4x4.TRS(new Vector3(x,y,0),Quaternion.Euler(0,0,hook*3-180),Vector3.one);
            GUI.color=pull>0?tint:Color.white;
            GUI.DrawTexture(new Rect(RepairDial.Radius-46,-FightDial.NeedleHeight/2,FightDial.NeedleWidth,FightDial.NeedleHeight),dialNeedle);
            GUI.color=Color.white;GUI.matrix=old;
            if(nudge!=0)
                GUI.DrawTextureWithTexCoords(new Rect(x+nudge*(RepairDial.Radius+44)-FightDial.ArrowWidth/2,y-FightDial.ArrowHeight-10,
                    FightDial.ArrowWidth,FightDial.ArrowHeight),brightArrow,nudge<0?new Rect(1,0,-1,1):new Rect(0,0,1,1));
            float top=y-RepairDial.Height-10;                   // The bar and the strands are above the half circle, clear of the basket.
            Solid(x-90,top,180,14,deep);Solid(x-88,top+2,176*pull,10,tint);
            for(int n=0;n<Weed.Strands;n++)
            {
                Solid(x-46+n*32,top-22,28,14,deep);
                Solid(x-44+n*32,top-20,24,10,n<Weed.Strand(p.Clear)?seaGlass:new Color(1,1,1,.25f));
            }
        }
        // side: 1 port, 2 starboard.
        void DrawBolts(int side)
        {
            int plate=latest.Panel.Plate(side);
            for(int b=0;b<Plate.Bolts;b++)
            {
                var at=eyes.WorldToScreenPoint(BoltHead(side,b));
                if(at.z<=.05f)continue;
                float size=RepairDial.Ring*(b==aimedBolt?1.35f:1);
                float x=at.x/GUI.matrix.m00,y=layout.Height-at.y/GUI.matrix.m11;
                GUI.color=Plate.Turns(plate,b) || Plate.Level(plate,b)==Plate.Tight?Color.white:new Color(1,1,1,.45f);
                GUI.DrawTexture(new Rect(x-size/2,y-size/2,size,size),boltRings[Plate.Level(plate,b)]);
                GUI.color=Color.white;
            }
        }
        // Sounds and captions for what changed. n: the newer snapshot.
        void RepairSounds(Snapshot n)
        {
            var was=latest.Panel;var now=n.Panel;
            if(was.Blocked!=0 && now.Blocked==was.Blocked)
            {
                int left=Weed.Strands-Weed.Strand(now.Clear);
                if(Weed.Strand(now.Clear)>Weed.Strand(was.Clear))Spot("Shift",Deck.Hatch,.5f,Bus.Gear,left==1?"One strand left":left+" strands left");
            }
            for(int side=1;side<=2;side++)
            {
                int a=was.Plate(side),b=now.Plate(side);
                if(a==b || !n.Risk.Water.Open(side))continue;
                if(b>a)Spot("Latch",Danger.Seam(side),.5f);
                else if(b!=0)Spot("Shift",Danger.Seam(side),.6f,Bus.Gear,"Plate kicked. Lean on it");
            }
        }
    }
}
