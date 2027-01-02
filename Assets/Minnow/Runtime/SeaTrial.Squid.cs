using System;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Jigging for squid at night on Tin Minnow. SquidRig owns the rules on the host.
    // This file fits the gear, carries orders and state between players, and shows keys, prompts and the night. Guide: Docs/Squid.md.
    public sealed partial class SeaTrial
    {
        bool squidPractice;                   // Hosting or joining the squid practice, without a company.
        SquidRig squid;                       // Host only. The live gear of the current trip, null when none is fitted.
        SquidState squidSeen=new SquidState(); // What this screen knows about the gear.
        SquidView squidView;                  // Lamps, lines, baskets and squid. Built the first time the gear is seen.
        bool squidChanged;                    // An order was accepted since the last packet.
        readonly JigPhase[] sentJig=new JigPhase[6]; // Phase of each line in the last packet that went reliably.
        readonly byte[] caughtHeard=new byte[6],lostHeard=new byte[6]; // Counters of each line when this screen last made a sound.
        int heardLit,heardSquidIced,heardSquid; // Lamps lit and tens iced at the last sound, and the epoch they belong to.
        int heardTangles;                     // One bit for each line that was tangled at the last sound.

        // The gear's state on this trip, or null when there is none.
        SquidState SquidNow=>Rigged==RailKit.Squid && squidSeen.Tick!=0 && squidSeen.Sea==latest.Epoch?squidSeen:null;
        // This player has the lamp box in hand, so W, S, A and D work the lamps.
        bool AtLamps{get{int seat=LineSeat();return seat!=0 && SquidNow?.LampHand==seat;}}
        public SquidState LatestSquid=>squidSeen;

        public void HostSquidTrial()
        {
            if(!int.TryParse(testSeed,out practiceSeed)){status="Enter an integer seed";return;}
            dynamicPractice=true;
            Connect(true,squid:true);
        }
        void RemoveSquid()
        {
            squidView?.Dispose();squidView=null;
            squidPractice=false;squid=null;squidSeen=new SquidState();squidChanged=false;
            sim.FitSquid(false);
        }

        // Host, before the crew and stock clocks move on. Puts finished boxes in the company's books.
        // seal: also close a part-full box, for a sale or the end of the night.
        void StowSquid(bool seal)
        {
            if(squid==null || !squid.For(sim.Grounds))return;
            Func<CargoItem[],bool> commit=null; // Practice only counts boxes.
            if(company?.Book.Trade!=null)commit=box=>CommitLanding(company.Book.Generation,LandingRevision,box);
            int before=squid.Boxes;
            squid.Stow(commit,seal);
            squidChanged|=before!=squid.Boxes;
        }
        // Host, straight after the crew tick on the same hull pose.
        void StepSquid(Frame pose)
        {
            if(sim.Fitted!=RailKit.Squid || sim.Grounds==null){squid=null;return;}
            if(squid==null || !squid.For(sim.Grounds))squid=new SquidRig(sim); // A new trip has new squid.
            squid.Step(pose,commands);
        }
        // Host, after the hull forces.
        void LoadSquid(Frame pose)=>
            // Vessel already weighs boxes that are in the company's books.
            squid?.Loads((at,kg)=>vessel.body.AddForceAtPosition(Physics.gravity*kg,pose.World(at).U()),company!=null);
        public void HandleSquid(ulong id,SquidAct act,int place,int seenEpoch)
        {
            if(squid==null || !net.IsServer || !Sailing || returnClock.Active || seenEpoch!=epoch || !squid.For(sim.Grounds))return;
            squidChanged|=squid.Request(id,act,place);
        }
        void ShareSquid()
        {
            if(squid==null){if(squidSeen.Tick!=0)squidSeen=new SquidState();return;}
            squidSeen=SquidState.From(squid,sim,tick,epoch);
            if(net.ConnectedClientsIds.Count<2)return;
            for(int n=0;n<6;n++)
                if(sentJig[n]!=squidSeen.Lines[n].Phase){sentJig[n]=squidSeen.Lines[n].Phase;squidChanged=true;}
            // Changes go reliably at once. In between, ten full copies a second may be lost safely.
            if(squidChanged){squidChanged=false;local.SquidChangeRpc(squidSeen.Write());}
            else if(tick%5==1)local.SquidMotionRpc(squidSeen.Write());
        }
        public void ReadSquid(byte[] data)
        {
            if(net.IsServer)return;
            var next=SquidState.Read(data);
            if(next!=null && next.Tick>squidSeen.Tick && next.Sea>=squidSeen.Sea)squidSeen=next;
        }

        // True when the gear used this frame's keys. The camera still works, because a line is jigged by looking up.
        // The mouse buttons are not read here: they travel in every Command and the host counts the pulls.
        bool SquidInput(Sailor self,Keyboard k)
        {
            var s=SquidNow;int seat=LineSeat();
            if(s==null || seat==0 || !Application.isFocused || self.Mode!=Mode.Deck)return false;
            if(net.IsHost && company==null && squid!=null && k.deleteKey.wasPressedThisFrame)
            {
                squid.SwitchedOff=!squid.SwitchedOff;squidChanged=true;
                return true;
            }
            if(!LineHandsFree(self))return false;
            // A person in trouble always comes before the squid.
            if(k.eKey.isPressed)
            {
                var person=Focus(self);
                if(CrewRules.Rescue(person)){StartGrip(self,person);return true;}
            }
            string words=SquidGuide.Find(self,s,seat-1,latest.Cargo,latest.Ice!=0,Menace.Stage is ThreatStage.Warning or ThreatStage.Attack,
                out var use,out var take,out var drop,out var cut,out int place);
            if(words==null)return false;
            bool Send(bool pressed,SquidAct act)
            {
                if(!pressed || act==SquidAct.None)return false;
                local.SquidOrderRpc(act,(sbyte)place,latest.Epoch);return true;
            }
            if(k.eKey.wasPressedThisFrame && s.Held[seat-1]>0 && latest.Ice==0 && Fishery.AtIce(self.Pos,latest.Cargo))
            {
                local.UseRpc(ActionKey.OpenIce);return true;
            }
            bool lamps=s.LampHand==seat,line=s.LineOf(seat-1)>=0; // What this player has in hand.
            if((lamps || line) && raised)CancelPass();            // Raised hands would keep the left button from the host.
            if(Send(k.eKey.wasPressedThisFrame,use) || Send(k.rKey.wasPressedThisFrame,take) || Send(k.gKey.wasPressedThisFrame,drop) ||
                Send(k.xKey.wasPressedThisFrame,cut))return true;
            if(lamps && (Send(k.wKey.wasPressedThisFrame,SquidAct.LampUp) || Send(k.sKey.wasPressedThisFrame,SquidAct.LampDown) ||
                Send(k.aKey.wasPressedThisFrame,SquidAct.LeanPort) || Send(k.dKey.wasPressedThisFrame,SquidAct.LeanStarboard)))return true;
            // E and R never reach the ballast, chest lid or rods behind the prompt, and the mouse belongs to the line.
            return lamps || line || k.eKey.wasPressedThisFrame || k.rKey.wasPressedThisFrame;
        }
        string SquidHint(Sailor self,string fallback)
        {
            var s=SquidNow;int seat=LineSeat();
            if(s==null || seat==0 || !LineHandsFree(self))return fallback;
            return SquidGuide.Find(self,s,seat-1,latest.Cargo,latest.Ice!=0,Menace.Stage is ThreatStage.Warning or ThreatStage.Attack,
                out _,out _,out _,out _,out _)??fallback;
        }
        // summary: Tab is held. The next step on top, then only what this player's own place on the boat can see:
        // the lamp hand reads the squid's depth and side and calls it out, a jigger reads their own line.
        void SquidHud(float w,bool summary)
        {
            var s=SquidNow;int seat=LineSeat();
            if(s==null || seat==0 || chartOpen || wheel)return;
            const float width=316;            // Same column width as the voice and caption tiles.
            float x=w-width-18,y=ColumnTop;
            void Row(string text,Color tint,DeckIcon icon){Tile(x,y,width,32,text,tint,icon,16);y+=37;}
            var self=latest.Get(Me);var at=latest.Hull.Origin;
            // With the harpoon in both hands, only that the power is gone.
            if((self.Mode==Mode.Helm || self.Mode==Mode.Deck) && (!s.Powered || !HarpoonMine && (!TipHidden || s.Scared)))
                Row(SquidGuide.Step(s,seat-1,latest.Pilot==Me,Harbor.Speed(latest.Hull),latest.Anchored==AnchorState.Holding),
                    s.Scared || !s.Powered?honey:seaGlass,DeckIcon.Fish);
            if(summary){Row($"Iced  {Prices.Count(MarketFish.Squid,s.Iced)} squid    {s.Boxes} boxed",seaGlass,DeckIcon.Ice);return;}
            if(!s.Near)
            {
                var g=SquidGround.All[SquidGround.Nearest(at)]; // Closest ground.
                Row($"Squid   {g.Name}   {Inlet.Range(at,g.Point):F0} m   {Soundings.Bearing(g.Point-at):000}°",seaGlass,DeckIcon.Fish);
                return;
            }
            int aboard=0;                     // Players on the boat. Alone, there is nobody to call the depth out.
            for(int i=0;i<6;i++)if(latest.At(i).Player)aboard++;
            int mine=s.LineOf(seat-1);
            if(s.LampHand==seat || aboard==1)
            {
                string side=s.Side<-.3f?"left side":s.Side>.3f?"right side":"both sides"; // Where the shadow lies now.
                Row($"Lamps  {s.Lit} of {SquidRig.Lamps}    Squid here  {s.Gather*100:F0}%",seaGlass,DeckIcon.Sun);
                if(s.Gather>.05f)Row($"Squid at {s.Deep} m, {side}",seaGlass,DeckIcon.Fish);
            }
            if(s.LampHand==seat && s.Gather>.05f)Row("A + D  Lean the lamps",seaGlass,DeckIcon.Sun); // Leaning does nothing before squid come.
            if(mine>=0)Row($"Your line  {s.Lines[mine].Depth:F0} m",seaGlass,DeckIcon.Hook);
        }
        // Ink on this player's face: dark spots that shrink as they run off. w, h: size of the screen in GUI units.
        void InkOverlay(float w,float h)
        {
            var s=SquidNow;int seat=LineSeat();
            if(s==null || seat==0 || s.Ink[seat-1]==0 || !disc || Event.current.type!=EventType.Repaint)return;
            float left=s.Ink[seat-1]*4f/SquidRig.InkTicks;  // Share of the ink still there.
            var old=GUI.color;GUI.color=new Color(.02f,.015f,.03f,Mathf.Clamp01(left*2.2f)*.94f);
            for(int i=0;i<11;i++)
            {
                // Fixed spots spread by the golden angle, the biggest near the middle.
                float turn=i*2.4f,far=.11f*Mathf.Sqrt(i)*h*1.5f,size=h*(.46f-.028f*i)*(.45f+.55f*left);
                GUI.DrawTexture(new Rect(w/2+Mathf.Cos(turn)*far*1.5f-size/2,h*.46f+Mathf.Sin(turn)*far+(1-left)*h*.1f-size/2,size,size),disc);
            }
            GUI.color=old;
        }
        // Beside a line that is in the water, or the right side of the boat when none is. Sharks circle there. World metres.
        V JigMiddle(out bool wet)
        {
            wet=false;var s=SquidNow;V at=new V(4.5f,0,-3);
            for(int n=0;s!=null && n<6;n++)
            {
                if(s.Lines[n].Phase!=JigPhase.Tangle && s.Lines[n].Depth<=.5f)continue;
                wet=true;at=new V(Deck.Socket(n).X*2.1f,0,Deck.Socket(n).Z);break;
            }
            return latest.Hull.World(at);
        }
        void ShowSquid()
        {
            var s=SquidNow;
            if(s==null || latest.DayClock<0 || latest.RecoveryClock.Active)
            {
                if(squidView!=null){squidView.Dispose();squidView=null;} // Puts the rods back.
                return;
            }
            if(squidView==null)squidView=new SquidView(view);
            squidView.Show(s,display,Me,eyes.transform,ocean);
            SquidSounds(s);
        }
        // Closes this player's hands on their squid line while it is out, on the tuna rod they wind, on the tail rope, the harpoon or the gaff, or on their tray of ice. False when they hold none. eye: the camera, in world metres.
        bool LineHands(Vector3 eye)
        {
            int n=SquidNow?.LineOf(LineSeat()-1)??-1;           // Rod socket of the line.
            bool rod=tunaView!=null && tunaView.Held && TunaNow?.Winds(LineSeat()-1)==true;
            bool spear=harpoonView!=null && harpoonView.Bar;    // The harpoon against sharks. The tuna gear has one of its own.
            bool gaff=krakenView!=null && krakenView.Bar;       // The gaff against the kraken. The tuna gear has one of its own.
            bool tray=tunaView!=null && tunaView.Tray,rope=gaff || spear || tunaView!=null && tunaView.Bar,tuna=rod || tray || rope; // rope: or a pole, which the hands hold the same way.
            if(!tuna && (n<0 || squidView==null || !squidView.Held(n)))return false;
            Vector3 left=gaff?krakenView.Grip(0):spear?harpoonView.Grip(0):tuna?tunaView.Grip(0):squidView.Grip(n,0),right=gaff?krakenView.Grip(1):spear?harpoonView.Grip(1):tuna?tunaView.Grip(1):squidView.Grip(n,1); // What each hand holds, world metres.
            var way=gaff?krakenView.BarWay:spear?harpoonView.BarWay:rope?tunaView.BarWay:default; // Way the rope or the pole runs.
            Vector3 up=view.hull.up,ahead=Vector3.ProjectOnPlane(tray || rope?left+right-2*eye:rod?tunaView.Holder-eye:left-eye,up); // The body faces the line, wherever the head looks. On the rod it faces the holder, because the crank goes round.
            // On the rod, the rope and a pole the body turns with the head, up to 90 degrees. Otherwise a shoulder stands in the middle of the view.
            if(rod || rope)ahead=Vector3.RotateTowards(ahead.normalized,Vector3.Cross(eyes.transform.right,up).normalized,90*Mathf.Deg2Rad,0);
            var body=Quaternion.LookRotation(ahead,up);
            armRenderer.transform.SetPositionAndRotation(eye,body);
            var along=(Quaternion.Inverse(body)*(right-left)).normalized; // The way the line runs through the fists.
            var knuckles=tray?V.UnitZ:Vector3.ProjectOnPlane(Vector3.forward,along).N(); // Square to it, so they close around it. Flat along the sides of a tray.
            oilskins.Begin();
            for(int side=-1;side<=1;side+=2)                    // Left, right.
            {
                V point=(Quaternion.Inverse(body)*((side<0?left:right)-eye)).N(),back=new V(side,0,0); // The line in the fist, and where the back of the hand faces.
                if(rod || rope)                                 // One hand is on the crank's knob and the other round the rod, or both are on the rope.
                {
                    int h=side<0?0:1;bool crank=!rope && h==tunaView.Crank; // This hand, and whether it winds.
                    var held=Quaternion.Inverse(body)*(rope?Quaternion.identity:tunaView.Rod); // The rod or the world, in the frame of the arms.
                    var thumb=held*(rope?way:ShipView.RodThumb(h,crank)); // Along what this hand holds.
                    var fingers=Vector3.ProjectOnPlane(held*(rope?ShipView.RopeFingers(h,up,way):ShipView.RodFingers(h,crank)),thumb).normalized; // Across it.
                    knuckles=fingers.N();back=(Vector3.Cross(fingers,thumb)*-side).N();
                }
                var hand=new SeaMotion.Palm(point+back*.047f-V.Normalize(knuckles)*.087f,knuckles,back,.95f); // The wrist lies this far from what the fist holds, see WinchMotion.Grip.
                var elbow=SeaMotion.Bend(side,hand.Wrist,0,out var shoulder);
                oilskins.Arm(side,shoulder,elbow,hand);
            }
            oilskins.FinishPair();ShowOwnArms();
            return true;
        }
        void SquidSounds(SquidState s)
        {
            bool first=heardSquid!=s.Sea+1;heardSquid=s.Sea+1;  // Nothing that happened before this player arrived is news.
            for(int n=0;n<6;n++)
            {
                var l=s.Lines[n];int bit=1<<n;bool mine=l.Owner!=0 && l.Owner==LineSeat();
                if(!first)
                {
                    if(l.Caught!=caughtHeard[n])Spot("Latch",Deck.Socket(n),mine?.5f:.2f);
                    if(l.Lost!=lostHeard[n])Spot("Splash",Deck.Socket(n),mine?.4f:.2f,Bus.Gear,mine?"Squid got off":null);
                    if(l.Phase==JigPhase.Tangle && (heardTangles&bit)==0)Spot("Slap2",Deck.Socket(n),1,Bus.Environment,"Shark fouled a line");
                }
                caughtHeard[n]=l.Caught;lostHeard[n]=l.Lost;
                heardTangles=l.Phase==JigPhase.Tangle?heardTangles|bit:heardTangles&~bit;
            }
            if(!first && s.Shining!=heardLit)Spot("Clunk",SquidRig.Box,.5f);
            if(!first && s.Iced>heardSquidIced)Spot("Ice",IceStation.Opening,.7f);
            heardLit=s.Shining;heardSquidIced=s.Iced;
        }
        // Squid trips are at night, and so is the way home from one. The harbor is always in daylight. place: the screen being shown.
        void ShowNight(PortView place)
        {
            if(local!=null && place==PortView.Waiting)return;   // Between a report and its snapshot. Keep the light as it is.
            bool night=local!=null && (Rigged==RailKit.Squid ||
                latest.RecoveryClock.Active && !Deck.Big && board!=null && board.Contract.Night);
            ocean.SetNight(night);view.DimDeck=night;
        }
    }
}
