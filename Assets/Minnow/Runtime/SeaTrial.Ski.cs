using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Water skiing on this screen: keys, words, sounds and the rider's own hands. Core/Ski.cs holds the rules, SkiView draws.
    // Everything here is worked out from the riders in the snapshot, or from the guest's own prediction for themselves.
    public sealed partial class SeaTrial
    {
        const float Dunked=.98f;        // Metres a fallen rider lies lower than a standing one.
        const float Deck0=.03f;         // Height of the board's top above the water, metres. The board is 7 cm thick, so it sits in the water.
        const int SkiDrops=44;          // Drops in the air at once behind one board.
        const int BoilDrops=40;         // Drops in the air at once where water boils up.
        const float DuckEye=1.25f;      // Eyes of a rider on the rubber duck above their feet, metres. They look over its head.
        const float Trophy=1.5f;        // Seconds a grabbed fish is held up.
        bool grab;                      // This player clicked to grab a fish, or to chop at the bait bench. Goes out with the next command.
        V skiFrom;                      // Guest only. Where the own rider was one tick before predicted.Pos.
        readonly float[] sunk=new float[7];    // How far each crew place has sunk, metres, eased. 6 is this player's own eyes.
        readonly bool[] skiing=new bool[6],skiDown=new bool[6],skiAir=new bool[6],skiDuck=new bool[6]; // What each place was doing in the last frame.
        readonly byte[] skiCaught=new byte[6]; // Fish each place had grabbed in the last frame.
        readonly float[] skiTrophy=new float[6]; // Time.time until which each place holds a fish up.
        readonly float[] skiRise=new float[6];   // Upward speed of each place in the last frame, m/s. Tells a bounce of the duck.
        Sailor skiSelf;                 // This player as drawn, already on the waves.
        SkiView skiers;                 // Boards, ropes and fish. Built at the first ride.
        float skiTilt;                  // Lean of the own view in a carve, degrees. The movement slider in the F1 menu turns it down.
        float skiSwing;                 // Which way the own rope pulled in the last frame, degrees from the bow.
        AudioSource skiWash;            // Rush of water under this player's own board.

        void RemoveSki()
        {
            skiers?.Dispose();skiers=null;grab=false;
            if(skiWash)Destroy(skiWash.gameObject);
            for(int i=0;i<6;i++)skiing[i]=false;
            System.Array.Clear(sunk,0,7);
        }
        // The view from outside, behind the rider. The mouse turns it round them.
        void ChaseSkier(Sailor s,Frame hull)
        {
            var focus=s.World(hull).U()+Vector3.up*(Ski.Down(s)?1.7f:1.2f); // Their chest, also while they are dragged.
            eyes.transform.position=focus+Quaternion.Euler(orbitHeight,hull.Heading+yaw,0)*Vector3.back*5;
            eyes.transform.LookAt(focus);
        }

        // Every frame at sea. True while this player skis, so no other key does anything.
        bool SkiInput(Sailor self,Keyboard k,Mouse mouse)
        {
            if(self.Mode!=Mode.Ski)return false;
            if(k.spaceKey.wasPressedThisFrame)jump=true;
            if(k.cKey.wasPressedThisFrame)exterior=!exterior;
            if(k.eKey.wasPressedThisFrame)local.UseRpc(ActionKey.Use);
            if(mouse!=null && mouse.leftButton.wasPressedThisFrame)grab=true;
            if(k.leftCtrlKey.wasPressedThisFrame && (self.Duck!=0 || DuckHome))local.UseRpc(ActionKey.Duck);
            return true;
        }
        // The crew has the giant rubber duck, and nobody rides it.
        bool DuckHome
        {
            get
            {
                for(int i=0;i<6;i++)if(Ski.OnDuck(latest.At(i)))return false;
                return (JunkNow.Kept>>(int)JunkPrize.Duck&1)!=0;
            }
        }
        string SkiHint(Sailor self,float w)
        {
            if(self.Lift>0)Tile(w/2-60,71,120,40,self.Lift.ToString(),honey,DeckIcon.Fish,23);
            return !Ski.Down(self) && Ski.Fish(self,latest.Hull,out var at,out _) && V.Distance(at,self.Pos+V.UnitY)<Ski.Reach ? "LMB  Grab the fish":
                !Ski.Down(self) && self.Rescue==0 && self.SignalTicks<900 && DuckHome ? "Ctrl  Ride the duck     Space  Jump":Ski.Prompt(self,latest.Hull);
        }

        // Skiers are kept level with the water. Before drawing, this puts them on the waves of this screen. self: this player as drawn.
        void FloatSkiers(ref Sailor self)
        {
            Float(ref display.A,0);Float(ref display.B,1);Float(ref display.C,2);
            Float(ref display.D,3);Float(ref display.E,4);Float(ref display.F,5);
            Float(ref self,6);skiSelf=self;
            float lean=self.Mode==Mode.Ski && !Ski.Down(self)?SkiView.Lean(self,display.Hull)*.22f*motion:0;
            skiTilt=Mathf.Lerp(skiTilt,lean,1-Mathf.Exp(-Time.deltaTime*8));
        }
        void Float(ref Sailor s,int place)
        {
            if(s.Mode!=Mode.Ski){sunk[place]=0;return;}
            sunk[place]=Mathf.MoveTowards(sunk[place],Ski.Down(s)?Dunked:0,Time.deltaTime*4);
            s.Pos.Y+=ocean.DisplayHeight(s.World(display.Hull))+Deck0-sunk[place];
        }

        // Every frame while the crew is drawn, after their poses.
        void ShowSki(Sailor self)
        {
            bool any=false;
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);
                if(s.Id==Me)s=self;                     // Their own ride is ahead of the host's word.
                any|=s.Id!=0 && s.Mode==Mode.Ski;
                SkiEvents(i,s);
            }
            bool own=self.Mode==Mode.Ski;
            if(own && !skiWash){skiWash=Emitter("Board wash",transform,V.Zero);skiWash.clip=library["Water"];skiWash.loop=true;skiWash.spatialBlend=0;}
            if(skiWash)
            {
                bool wet=own && !skiAir[Mathf.Max(0,ownSlot)]; // The sound stops in the air.
                float pace=Mathf.Clamp01(Fishery.Flat(self.Velocity).Length()/9);
                Mix(skiWash,wet?Level(Bus.Gear)*(.15f+.5f*pace):0,.8f+.5f*pace);
            }
            if(!any){skiers?.Hide();return;}
            skiers??=new SkiView(view);
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);bool me=s.Id==Me && s.Id!=0;
                if(me)s=self;
                bool rides=s.Id!=0 && s.Mode==Mode.Ski;
                skiers.Rider(i,rides,s,display.Hull,me && !exterior?eyes.transform:null,Time.time<skiTrophy[i],rides && !Ski.Down(s) && s.Duck==0 && s.Velocity.Y==0?Slope(s):0);
                if(!rides)continue;
                bool leaping=Ski.Fish(s,display.Hull,out var at,out _);
                var spot=Ski.World(display.Hull,at);    // On the water under the fish.
                skiers.Fish(i,leaping,new Vector3(spot.X,ocean.DisplayHeight(spot),spot.Z),at.Y,s,display.Hull);
            }
        }
        // Rise of the drawn water along a rider's board, degrees. The board lies along the wave, so its nose does not hang over a trough.
        float Slope(Sailor s)
        {
            const float half=.6f;                       // From the middle of the board to its nose, metres.
            var way=(SkiView.Facing(s,display.Hull)*Vector3.forward*half).N();var p=s.World(display.Hull);
            return Mathf.Clamp(Mathf.Atan2(ocean.DisplayHeight(p+way)-ocean.DisplayHeight(p-way),2*half)*Mathf.Rad2Deg,-20,20);
        }
        // Splashes and sounds of the rider in place i, from what changed since the last frame.
        void SkiEvents(int i,Sailor s)
        {
            bool rides=s.Id!=0 && s.Mode==Mode.Ski,down=rides && Ski.Down(s);
            bool air=rides && !down && s.Velocity.Y!=0;
            if(rides && skiing[i] && presenceActive)
            {
                var feet=s.World(display.Hull);
                var p=feet.U();p.y=ocean.DisplayHeight(feet);
                if(down && !skiDown[i])
                {
                    Burst(i,p,1,true,s);Sound(i,FootCue.Splash,p,.65f,.85f);
                    Caption("Splash · "+NameOf(s.Id));
                }
                ref var splash=ref foam[2*i];           // The big burst of place i. The rope drags a fallen rider on, so it goes with them.
                if(down && splash.fine){splash.centre=p;splash.drift=V.Zero;}
                if(skiAir[i] && !air && !down){Burst(i,p,.45f,true,s);Sound(i,FootCue.Splash,p,.3f,1.2f);}
                if(Ski.OnDuck(s) && !down && skiRise[i]<-.5f && s.Velocity.Y>.5f || (s.Duck!=0)!=skiDuck[i]) // It bounced, or they got on or off.
                {
                    Burst(i,p,.6f,true,s);Spot("Squeak",display.Hull.Local(feet),.8f);
                }
                if(s.Lift>skiCaught[i]){skiTrophy[i]=Time.time+Trophy;Spot("Fish0",display.Hull.Local(feet),.7f);}
            }
            if(down || rides && !skiing[i])skiTrophy[i]=0; // A fall takes both hands.
            skiing[i]=rides;skiDown[i]=down;skiAir[i]=air;skiCaught[i]=rides?s.Lift:(byte)0;
            skiRise[i]=rides?s.Velocity.Y:0;skiDuck[i]=Ski.OnDuck(s);
        }

        // Fine drops thrown up and out by both edges of every board, most of them on the outside of a carve. Runs while the spray mesh is filled.
        void SkiSpray()
        {
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);
                if(s.Id==Me && s.Id!=0)s=skiSelf;
                var v=Fishery.Flat(s.Velocity).U();         // Over the ground, m/s.
                float pace=Mathf.Clamp01(v.magnitude/8);    // 1 at about 16 knots.
                bool down=s.Mode==Mode.Ski && Ski.Down(s);
                if(s.Id!=0 && s.Mode==Mode.Ski)
                {
                    Ski.Fish(s,display.Hull,out var leap,out float hint); // hint: 0 to 1, how close its leap is.
                    var spot=Ski.World(display.Hull,leap);
                    if(hint>0)Boil(new Vector3(spot.X,ocean.DisplayHeight(spot),spot.Z),hint);
                }
                if(s.Id==0 || s.Mode!=Mode.Ski || pace<.15f || !down && s.Velocity.Y!=0)continue;
                var turn=SkiView.Facing(s,display.Hull);
                var board=s.World(display.Hull).U();
                if(down)board.y=ocean.DisplayHeight(board.N()); // They lie under it.
                float carve=down?0:SkiView.Lean(s,display.Hull)/32; // -1 to 1. Above 0 they lean to port.
                for(int j=0;j<SkiDrops;j++)
                {
                    float beat=Time.time*(2.1f+Chance(j,0))+Chance(j,1),t=beat-Mathf.Floor(beat); // t: share of this drop's flight, 0 to 1.
                    int n=j+SkiDrops*((int)beat%997);       // A new drop on every flight.
                    int side=j%2==0?-1:1;
                    float edge=Mathf.Clamp(1+side*carve,.25f,1.8f)*(down?1.4f:1); // How hard this edge digs in.
                    float age=t*.5f;                        // Seconds since it left the board.
                    float up=(1+1.9f*Chance(n,2))*(.4f+.6f*pace)*edge,high=age*(up-4.905f*age);
                    if(high<0)continue;
                    var speed=turn*new Vector3(side*(.5f+1.5f*Chance(n,3))*edge,0,0)-v*(.25f+.4f*Chance(n,4)); // Seen from the board, which leaves it behind.
                    var p=board+turn*new Vector3(side*(down?.25f:.37f),0,-.5f+.8f*Chance(n,5))+speed*age+Vector3.up*(high-(down?0:.06f));
                    FlyingDrop(p,speed+Vector3.up*(up-9.81f*age),(.005f+.012f*Chance(n,6))*(1-t)*Mathf.Clamp01(t*12));
                }
            }
        }
        // White water boils up at top, world metres. force: 0 to 1, how high and wide.
        void Boil(Vector3 top,float force,float size=1)
        {
            for(int k=0;k<BoilDrops;k++)
            {
                float beat=Time.time*(1.5f+Chance(k,0))+Chance(k,1),t=beat-Mathf.Floor(beat); // t: share of this drop's flight, 0 to 1.
                int n=k+BoilDrops*((int)beat%997);      // A new drop on every flight.
                float turn=Chance(n,2)*6.2832f,age=t*.6f,up=(1.4f+1.7f*Chance(n,3))*(.4f+.6f*force),high=age*(up-4.905f*age); // Its bearing, seconds in the air, first speed and height.
                if(high<0)continue;
                var way=new Vector3(Mathf.Cos(turn),0,Mathf.Sin(turn));
                FlyingDrop(top+way*((.2f+.5f*Chance(n,4))*(.4f+.6f*force)+.5f*age)+Vector3.up*high,way*.5f+Vector3.up*(up-9.81f*age),(.015f+.035f*Chance(n,5))*size*(1-t));
            }
        }
        // One drop at p, world metres, drawn out along its speed v. r: its radius in metres. stretch: half its length, in radii.
        void FlyingDrop(Vector3 p,Vector3 v,float r,float stretch=2.6f)
        {
            float far=(p-eyes.transform.position).magnitude;
            r=Mathf.Min(far*.0035f,r)*Mathf.Clamp01((far-.3f)*3); // Never a big blot near the eyes.
            if(r<.0004f)return;
            var along=v.normalized;
            var across=Vector3.Cross(along,Mathf.Abs(along.y)>.9f?Vector3.right:Vector3.up).normalized;
            spray.Drop(p,across*r,Vector3.Cross(along,across)*r,along*(r*stretch));
        }
        // The same number from 0 to 1 every time for drop n and use k.
        static float Chance(int n,int k)=>Mathf.Repeat(Mathf.Sin(n*12.9898f+k*78.233f)*43758.547f,1);

        // This player's own gloves on the handle. False when they are not skiing.
        bool SkiHands(Sailor s)
        {
            if(s.Mode!=Mode.Ski || skiers==null || !presenceActive || exterior)return false;
            var eye=eyes.transform.position;
            var toBoat=SkiView.Facing(s,display.Hull);
            armRenderer.enabled=true;armRenderer.transform.SetPositionAndRotation(eye,toBoat);
            oilskins.Begin();
            for(int side=-1;side<=1;side+=2)
            {
                bool up=side>0 && Time.time<skiTrophy[Mathf.Max(0,ownSlot)],down=Ski.Down(s); // The right hand holds the fish up. In the water both hang on.
                float high=down?SkiView.Low.y+.01f:s.Duck!=0?-.23f:-.36f; // The handle below the eyes, metres.
                var hand=new SeaMotion.Palm(up?new V(.24f,-.12f,.5f):new V(side*.13f,high,s.Duck!=0 && !down?.48f:.4f),up?new V(-.1f,1,.25f):new V(0,-.05f,1),
                    up?new V(1,0,0):V.UnitY,1);
                oilskins.Arm(side,SkiShoulder(side,hand.Wrist,out var elbow),elbow,hand);
            }
            oilskins.FinishPair();
            ShowOwnArms();
            return true;
        }
        static V SkiShoulder(int side,V wrist,out V elbow){elbow=SeaMotion.Bend(side,wrist,0,out var shoulder);return shoulder;}
    }
}
