using System;
using System.Collections.Generic;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow.Heron
{
    // How the Blue Heron's trawl, shrimp net and ring net look at this moment: the netting between the drum and the sea, and the bag that comes aboard.
    // Only for the picture. HeronWatch and HeronTrawl own the rules, and every screen works this out for itself, so nothing of it is in the packet.
    // Model metres, Z from the transom, like the rest of the boat. TrawlView draws it. The dredge has none of this.
    public sealed class HeronNets
    {
        public struct Strand {public V A,B;public float Radius;} // One straight piece of twine or rope: its ends, and half its thickness.
        public readonly List<Strand> Twine=new List<Strand>(),Rope=new List<Strand>(),Drops=new List<Strand>(); // Netting, ropes, and the water that runs off.
        public readonly List<(V At,float Size)> Corks=new List<(V,float)>(); // Orange floats: middle and diameter.
        // Tubes of cloth: rings of Sides points, one ring after the other, each turning so that corner, next corner, next ring faces out. Ends holds the number of rings of each tube.
        public sealed class Cloth {public readonly List<V> Points=new List<V>();public readonly List<int> Ends=new List<int>();}
        public const int Sides=14;
        public readonly Cloth Folds=new Cloth(),Heart=new Cloth(); // Gathered netting wherever a net is in the air, and the dark inside of the bag behind the fish.

        public const float Rise=5.5f,RingRise=5.5f; // Seconds before the end of a haul when the bag leaves the water, for the trawl and for the ring net.
        public const float Tail=11;              // Length of the trawl behind its headline.
        public const float Long=1.7f;            // Length of the bag from the rope that lifts it to the knot at its end.
        public static readonly V Hang=new V(HeronTrawl.Pour.X,2.95f,HeronTrawl.Pour.Y); // Where the lifting ropes hold the bag while it waits to be untied.
        public readonly HeronCrane Crane=new HeronCrane(); // Its block holds the bag, the ring net and the dredge's wire.
        static readonly V side_=new V(-3.2f,4.3f,-.1f),tow=new V(2.45f,4.4f,.9f); // Middle of that block while the ring net runs over it, and while it tows the dredge, where the wheel sees the wire.
        const float fall=.85f;                   // Rope between the block's middle and the ring of the bag, metres.
        static readonly V hub=new V(-2.07f,1.15f,1.07f),roller=new V(-2.05f,1,-.03f); // Middle of the net drum, and top of the roller on the transom behind it.
        const float drum=.8f,core=.66f;          // Radius of the drum with all its net, and how much smaller it is with the net out, as a share.
        const float Ring=HeronShip.RingRadius,near=-4,corner=-.05f; // The ring net's nearest edge lies here, metres to starboard, and it leaves the water this far forward of the transom.
        const float idle=.4f,carry=3.3f,leave=6.2f; // Seconds that the empty bag still hangs there, that the crane then takes to lay its neck on the drum, and until the drum has wound it up.
        const float wind=4.4f;                   // How far the drum turns for that, radians.

        // ---- What the last Step worked out. ----
        public float Wound {get;private set;}=1; // Size of the net on the drum, 1 with all of it.
        public float Turned {get;private set;}   // Turn of the drum, radians. It grows while the top goes forward, which brings a net in.
        public bool Bag {get;private set;}       // The bag is in sight: on its way up, hanging, or going back empty.
        public V Hook {get;private set;}         // Where the ropes hold it.
        public V Low=>chain[links-1];            // Its lower end, at the knot.
        public float Fat {get;private set;}      // Half its thickness where it is thickest, metres.
        public float Deep {get;private set;}     // How high the fish stand in it over the knot, metres.
        public float Gape {get;private set;}     // How far its mouth is open, 0 to 1.
        public int Mates {get;private set;}      // Fish drawn beside each counted one in this bag, see FishPour.
        public StockKind Kind {get;private set;}=StockKind.Mackerel; // What is in it.
        public bool Tied {get;private set;}      // The rope at its lower end still holds.
        public float Wet {get;private set;}=99;  // Seconds since it broke the surface.
        public V Broke {get;private set;}        // And where that was.
        public V Shoal {get;private set;}        // Middle of the fish that are still in the water.
        public float Room {get;private set;}     // Half the width of the net there. 0 when nothing of it is in the water.
        public bool Anew {get;private set;}=true; // The last Step was the first one of a trip. Whatever was seen before it is gone.

        float load;                              // Smoothed weight of the bag, in fish as large as a mackerel, with the ones that are only drawn.
        const int links=9;                       // Points of the line through the middle of the bag, from the hook to the knot.
        readonly V[] chain=new V[links],old=new V[links],side=new V[links]; // That line, where it was a hundredth of a second ago, and a way across the bag at each point.
        float bob,heave;                         // How far the ropes have stretched under the load, metres, and how fast.
        float spare;                             // Seconds that are not yet stepped.
        float time;                              // Seconds since the start, for everything that trembles.
        float gone=99;                           // Seconds since the last fish fell out of it, 99 before any did.
        float burst=99;                          // Seconds since it was untied.
        bool ring;                               // It is or was the ring net's bag.
        V path;                                  // Smoothed place of its ropes.
        float left;                              // Seconds left of the haul or the shooting, smoothed, because the winch only moves 50 times a second and a guest's is put right by packets.
        int phase;                               // HeronWatch.NetPhase in the last frame.
        int tick=int.MaxValue;                   // HeronWatch.Tick in the last frame.
        const int cells=10;                      // Diamonds across the trawl.
        V[] front=new V[cells+1],back=new V[cells+1]; // The row of knots that is being placed, and the one before it.
        float reeled;                            // Metres of net that were off the drum in the last frame.
        bool paid;                               // That is known, and it was the same net. False until a net has started to run.
        bool shed;                               // A new net goes out while the crane still holds the empty bag. That is its end, so the crane takes it out again.
        float lead=run_;                         // Seconds of the shooting until the end of the net is at the sea.
        const float run_=1,sheds=2.6f;           // Those seconds from the drum, and from the deck with the empty bag.
        bool was,hung;                           // There was a bag in the last frame, and it hung over the deck.

        /// <summary>One frame. mouth: middle of the trawl's headline, model metres. afloat: gives the place on the drawn sea straight above or below a point. dt: seconds since the last one.</summary>
        public void Step(HeronWatch w,V mouth,Func<V,V> afloat,float dt)
        {
            var t=w.Trawl;
            Twine.Clear();Rope.Clear();Drops.Clear();Corks.Clear();Folds.Points.Clear();Folds.Ends.Clear();Heart.Points.Clear();Heart.Ends.Clear();Room=0;Wound=1;
            time+=dt;Wet+=dt;burst+=dt;
            if(!shed){float was_=Wind(gone);gone+=dt;if(was)Turned+=Wind(gone)-was_;} // was_: how far the drum had wound the empty bag up before.
            Anew=w.Tick<tick-100;tick=w.Tick;    // The count starts again with each trip. A guest's own may run two seconds ahead at most.
            if(Anew){was=hung=ring=shed=false;gone=burst=Wet=99;Crane.Reset();}
            if(Anew || w.NetPhase==0)paid=false;
            if(phase!=w.NetPhase)
            {
                if(w.NetPhase!=2 || Anew)left=w.NetTime; // The last moment of the shooting runs out smoothly.
                lead=w.NetPhase==2?lead:run_;
                if(w.NetPhase!=0){if(was && gone<idle+carry && ring!=t.On)Shed(w);else gone=99;} // On the drum it is lost under the net that runs off.
            }
            phase=w.NetPhase;left+=(w.NetTime-left)*(1-MathF.Exp(-18*dt));
            if(shed && (w.NetPhase!=1 || Since(w)>=sheds)){shed=false;gone=99;}
            if(t.Dredging){Swing(w,afloat,false,dt);Bag=was=hung=shed=false;gone=99;return;}
            bool bait=t.Within.Count>0 && t.Within[0].Kind==(MarketFish)(byte)PoleRig.Nehu; // It goes into the tank, not on deck.
            bool catching=t.Bag>0 && !bait;      // A bag will come aboard.
            if(t.Within.Count>0)Kind=(StockKind)(byte)t.Within[0].Kind;
            else if(t.On && t.Shrimping)Kind=ShrimpGround.Kind;
            else if(Kind==ShrimpGround.Kind)Kind=StockKind.Mackerel;
            Swing(w,afloat,catching,dt);
            if(t.On)Towed(w,mouth,afloat,catching);
            else Ringed(w,afloat,catching);
            Lift(w,afloat,catching,dt);
        }

        float Since(HeronWatch w)=>(w.Trawl.On?HeronTrawl.ShootSeconds:HeronWatch.RingShoot)-left; // Winch seconds since the net started to run out.
        void Shed(HeronWatch w){shed=w.NetPhase==1;if(shed)lead=sheds;else gone=99;}

        // ---- The crane. ----
        // Where the ring of the bag is on its way aboard. left: seconds to the end of the haul.
        V Aboard(float left,Func<V,V> afloat)
        {
            float u=Ease(1-left/(ring?RingRise:Rise));
            V from=afloat(ring?new V(-4.2f,0,corner):new V(.5f,0,-2.1f))-V.UnitY*.3f;
            // The trawl's slides over the transom to starboard of the winch controls, the ring net's comes up behind the port corner and goes over the drum.
            return ring?Curve(from,new V(-4.4f,5.4f,-.6f),new V(-1.9f,5.9f,.2f),Hang,u):Curve(from,new V(.5f,3.4f,-1.6f),new V(.8f,4,-.4f),Hang,u);
        }
        // The neck of the empty bag on its way out again with a new net, see shed. since: as Since.
        V Out(float since,Func<V,V> afloat)
        {
            float u=Math.Clamp(since/sheds,0,1);
            return Aboard((ring?RingRise:Rise)*u,afloat)+(Away(gone)-Hang)*((1-u)*(1-u)); // The way it came, from where the crane has it now.
        }
        // The neck of the empty bag on its way to the drum. since: seconds since the last fish fell out. The crane takes it round over the stern and lays it on top, so that the bag lies behind it, and the drum winds it up from there.
        static V Away(float since)
        {
            float turn=Wind(since);
            return turn>0?hub+new V(0,MathF.Cos(turn),MathF.Sin(turn))*(drum-.02f):Curve(Hang,new V(.2f,4.4f,1.2f),new V(-2.3f,4.6f,-1.4f),hub+V.UnitY*(drum-.02f),Ease((since-idle)/carry));
        }
        // How far the drum has turned then to wind up the empty bag, radians. It starts gently.
        static float Wind(float since)
        {
            float on=Math.Clamp((since-idle-carry)/(leave-idle-carry),0,1);return wind*on*on*(1.6f-.6f*on);
        }
        // Sends the crane to where it is needed next. catching: as in Step.
        void Swing(HeronWatch w,Func<V,V> afloat,bool catching,float dt)
        {
            const float deg=.017453293f;
            var t=w.Trawl;
            V drop=HeronCrane.End-HeronCrane.Axle; // From the middle of the block up to the end of the boom.
            V pull=new V(-MathF.Sin(w.Roll*deg),-1,MathF.Sin(w.Pitch*deg)),way=V.Zero; // Straight down, as the leaning boat has it, and the way the net runs over the block.
            V? over=null;float quick=1.1f;       // See HeronCrane.Step.
            bool hauls=w.NetPhase==3,holds=(t.Landed || t.Open) && !t.Dredging,hooked=was && (holds || hauls || shed || gone<idle+carry) && Hook.Y>0; // hooked: the weight of the bag is on the block.
            if(t.Dredging)
            {
                if(w.NetPhase>0)over=tow+drop;
                if(w.NetPhase==1 || hauls)Crane.Feed(HeronTrawl.Warp*(hauls?left/HeronTrawl.HaulSeconds:1-left/HeronTrawl.ShootSeconds)); // The wire runs out or in over the sheave.
                if(hauls && left<=HeronTrawl.Hang+.6f){var hung=HeronTrawl.Hung(left-.3f,t.Sway);over=new V(hung.X,5.9f,MathF.Max(hung.Y,-.5f));quick=3.5f;} // Over the dredge, see ScallopView.Aloft.
            }
            else if(holds || hauls && catching && (t.On || left<RingRise+.3f))
            {
                if(hauls)ring=!t.On;
                // It waits over the place where the bag comes up, then goes a little ahead of it, and stays over the deck until the bag is empty.
                V bag=holds?Hang:Aboard(MathF.Min(t.On?Rise-1:RingRise,left-.35f),afloat);
                over=new V(bag.X,MathF.Max(bag.Y+fall,3.3f),MathF.Max(bag.Z,-.6f))+drop;quick=holds || left<Rise?4:1.1f;
            }
            else if(shed){V bag=Out(Since(w)+.35f,afloat);over=new V(bag.X,MathF.Max(bag.Y+fall,3.3f),MathF.Max(bag.Z,-.6f))+drop;quick=4;}
            else if(!t.On && w.NetPhase>0)over=side_+drop;
            else if(gone<idle+carry){over=Away(MathF.Min(gone+.35f,idle+carry))+V.UnitY*fall+drop;quick=4;} // It carries the empty bag to the drum.
            if(ring || !t.On && w.NetPhase>0){way=new V(hub.X-Crane.Hub.X,0,hub.Z-Crane.Hub.Z);if(way.LengthSquared()<.6f)way=V.Zero;} // The ring net runs on to the drum.
            if(hooked){V lean=Hook-Crane.Tip;if(lean.Y<-.5f)pull=lean;}
            Crane.Step(over,quick,hooked?-.7f*bob:0,pull,way,dt);
        }
        // The rope from a point up over the block and down to it again. radius: half its thickness.
        void Reeve(V from,float radius)
        {
            V hub_=Crane.Hub,gap=from-hub_,level=Crane.Level; // gap: from the middle of the block to that point.
            V before=from;
            for(int i=0;i<=8;i++)
            {
                float a=MathF.PI*i/8;            // Round the upper half of the sheave.
                V p=hub_+level*(HeronCrane.Groove*MathF.Cos(a))+V.UnitY*(HeronCrane.Groove*MathF.Sin(a));
                Line(Rope,before,p,radius);before=p;
            }
            Line(Rope,before,from,radius);Crane.Feed(-gap.Length());
        }

        // ---- The bag. ----
        void Lift(HeronWatch w,Func<V,V> afloat,bool catching,float dt)
        {
            var t=w.Trawl;
            float start=t.On?Rise:RingRise;
            bool coming=w.NetPhase==3 && left<=start && catching,hangs=t.Landed || t.Open;
            if(coming || hangs)ring=!t.On;
            if(coming)gone=99;
            else if(hung && !hangs && t.Bag==0){gone=0;if(w.NetPhase!=0)Shed(w);} // The last fish has just left it.
            hung=hangs;
            bool leaving=!coming && !hangs && gone<leave;
            Bag=coming || hangs || leaving;
            if(!Bag){was=ring=false;load=Gape=0;return;}
            // Where its ropes hold it.
            V to=Hang;
            bool laid=leaving && !shed && gone>idle+carry; // Its neck is on the drum, and the crane has let go.
            if(coming)to=Aboard(left,afloat);
            else if(leaving)to=shed?Out(Since(w),afloat):Away(gone);
            if(!was)
            {
                path=Hook=to;burst=99;heave=spare=0;
                Mates=FishPour.Mates(t.Bag+t.Loose.Count,Kind);load=t.Bag*(1+Mates)*FishPour.Bulk(Kind);bob=-sag*MathF.Min(1,load/heavy);
                for(int i=0;i<links;i++)chain[i]=old[i]=to-V.UnitY*(Long*i/(links-1));
            }
            load+=(t.Bag*(1+Mates)*FishPour.Bulk(Kind)-load)*(1-MathF.Exp(-9*dt));
            if(t.Open && Tied){burst=0;heave-=.5f;} // It jerks when the knot goes.
            Tied=!t.Open && !leaving;
            Gape+=((Tied?0:laid?.1f:leaving?.45f:1)-Gape)*(1-MathF.Exp(-(Tied?60:14)*dt));
            path=(to-path).Length()>1?to:V.Lerp(path,to,1-MathF.Exp(-25*dt));if(laid)heave=bob=0;
            // The ropes give under the weight and spring back when it runs out. The bag hangs from them like a heavy, limp sausage and swings with the boat.
            const float beat=8,rest=2.6f,h=.01f; // Its bobs, radians a second, how fast they die out, 1/s, and seconds in one step.
            const float deg=.017453293f;
            V pull=new V(-MathF.Sin(w.Roll*deg),-1,MathF.Sin(w.Pitch*deg))*9.81f; // Down, as the leaning boat has it.
            const float piece=Long/(links-1);    // Metres from one point of the line to the next.
            const float calm=.986f;              // Share of its speed that it keeps in each step.
            V slow=path+V.UnitY*bob;             // Where the hook is before these steps.
            spare=MathF.Min(spare+dt,.06f);
            int steps=(int)(spare/h);spare-=steps*h;
            for(int n=1;n<=steps;n++)
            {
                heave+=((-sag*MathF.Min(1,load/heavy)-bob)*beat*beat-rest*heave)*h;bob+=heave*h;
                Hook=V.Lerp(slow,path+V.UnitY*bob,n/(float)steps);
                for(int i=1;i<links;i++)
                {
                    bool sunk=chain[i].Y<afloat(chain[i]).Y;
                    V speed=(chain[i]-old[i])*(sunk?.93f:calm);
                    old[i]=chain[i];chain[i]+=speed+pull*(h*h*(sunk?.15f:1));
                }
                for(int k=0;k<12;k++)
                {
                    chain[0]=Hook;
                    for(int i=1;i<links;i++)
                    {
                        V way=chain[i]-chain[i-1];way*=1-piece/MathF.Max(.01f,way.Length());
                        if(i==1)chain[1]-=way;else{chain[i-1]+=way*.5f;chain[i]-=way*.5f;}
                        // A full bag does not fold: three points in a row stay nearly straight where the fish are.
                        if(i<2)continue;
                        float stiff=.3f*Math.Clamp((Deep-Long*(1-(i-1f)/(links-1)))*4,0,1);
                        V bend=(chain[i-2]+chain[i])*.5f-chain[i-1];chain[i-1]+=bend*stiff;chain[i]-=bend*(stiff*.5f);
                    }
                    for(int i=1;i<links;i++)if(Rail(ref chain[i],Thick(Long*(1-i/(links-1f)))))old[i]=V.Lerp(old[i],chain[i],.15f); // It does not slide far over the drum.
                }
            }
            // Its shape follows the fish: round where they are, and drawn together above them.
            float shake=t.Open?MathF.Min(1,load/40):0;
            Fat=.44f*MathF.Pow(MathF.Min(1.15f,load/200),1/3f);Deep=Fat<.02f?0:.1f+2.25f*Fat;
            V over=V.UnitZ;
            for(int i=0;i<links;i++) // The ways across, each as near to the one above it as it can be.
            {
                V along=V.Normalize(chain[Math.Min(i+1,links-1)]-chain[Math.Max(i-1,0)]+V.UnitY*-1e-4f);
                over=V.Normalize(over-along*V.Dot(over,along)+V.UnitX*1e-4f);side[i]=over;
            }
            const int rows=22;                   // Rows of knots round the bag.
            float skirt=.24f*(1-Wind(leaving?gone:0)/wind); // Metres of loose netting under the knot.
            V Knot(int n,int k)                  // Knot k of row n, counted from the lower edge.
            {
                float d=(Long+skirt)*n/rows-skirt,a=(k+.5f*(n&1))*(2*MathF.PI)/Sides;
                Surface(d,a,.012f*MathF.Sin(a*3+n*1.9f)+.02f*shake*MathF.Sin(time*31+a*2-d*9),out V p,out _,out _,out _);
                return p;
            }
            for(int n=0;n<rows;n++)for(int k=0;k<Sides;k++)
            {
                V p=Knot(n,k);
                Line(Twine,p,Knot(n+1,k),.0065f);Line(Twine,p,Knot(n+1,(n&1)==0?k+Sides-1:k+1),.0065f);
            }
            // The dark heart behind the fish, and the gathered netting over them.
            void Tube(Cloth to_,float from,float until,float inset)
            {
                const int rings=9;
                if(until-from<.05f)return;
                for(int n=0;n<rings;n++)for(int k=0;k<Sides;k++)
                {
                    float u=n/(rings-1f),shut=MathF.Min(1,MathF.Min(u,1-u)*6+.05f); // Closed at both ends.
                    float d=until+(from-until)*u,a=k*(2*MathF.PI)/Sides;
                    Surface(d,a,-inset-(1-shut)*(Thick(d)-inset)*.95f+(inset<.02f?.02f*MathF.Sin(a*4+d*3):.025f*MathF.Sin(k*2.6f+n*2.1f)),out V p,out _,out _,out _);to_.Points.Add(p);
                }
                to_.Ends.Add(rings);
            }
            if(Fat>.13f)Tube(Heart,.09f,Deep*.97f,.1f);
            Tube(Folds,MathF.Min(Deep*1.02f+.1f,Long-.3f),Long+.02f,.012f);
            // Ropes: round the neck, two round its belly, and the knot with its loose end.
            void Loop(float d,float more,float thick)
            {
                V before=default;
                for(int k=0;k<=Sides;k++){Surface(d,k*(2*MathF.PI)/Sides,more,out V p,out _,out _,out _);if(k>0)Line(Rope,before,p,thick);before=p;}
            }
            for(int k=0;k<3;k++)Loop(Long-.03f*k,.012f,.014f);
            if(Fat>.2f){Loop(Deep*.3f,.012f,.011f);Loop(Deep*.68f,.012f,.011f);}
            if(Tied)
            {
                for(int k=0;k<3;k++)Loop(.022f*k-.02f,.018f,.014f);
                Surface(0,.6f,.03f,out V knot,out V down,out _,out V away);
                for(int k=0;k<5;k++)Line(Rope,knot+down*(.07f*k)+away*(.03f*MathF.Sin(k*1.3f)),knot+down*(.07f*(k+1))+away*(.03f*MathF.Sin((k+1)*1.3f)),.011f);
            }
            else Loop(-skirt*.9f,0,.012f);      // The rope in the edge of its open mouth.
            V top=Hook+V.UnitY*.06f;if(!laid)Loopless(top);
            float sea=afloat(Low).Y;
            if(coming && Hook.Y-.5f<afloat(Hook).Y)Wet=99;
            else if(coming && Wet>90){Wet=0;Broke=afloat(Hook);}
            if(!laid)Reeve(top,.016f);
            // The slack net from the drum or the block to the hook.
            line.Clear();
            float slip=leaving?Ease(gone/.9f)*(shed?1-Ease(Since(w)/.9f):1):0; // The empty net slides off the block, and back onto it when it goes out again.
            bool block=ring && slip<1;           // It still runs over that. Then only the neck of the bag hangs from there, and the rest goes on to the drum.
            V start_=block?V.Lerp(Crane.Hub+V.UnitY*(HeronCrane.Groove+.05f),top,slip):OnDrum(laid?Hook:V.Lerp(roller,top,Ease(top.Y-.9f)),1,laid?.16f*MathF.Min(1,Wind(gone)/2.2f):0); // For the trawl the net still comes over the roller while the bag is low.
            float gap=(top-start_).Length(),hangs_=.28f*MathF.Min(1,gap/4);
            if(laid && Wind(gone)<2.2f)Bundle(0); // It goes round with the drum and gets lost between the other layers.
            else if(!laid)
            {
                const int bits=16;               // Pieces along it.
                // Where it would sink under the roller on the transom, that holds it up. knee: how far along it the roller is, 0 to 1. lift: how far it is held up there, metres.
                float knee=start_.Z>roller.Z && top.Z<roller.Z?(start_.Z-roller.Z)/(start_.Z-top.Z):0;
                float lift=knee>0 && !block?MathF.Max(0,roller.Y+.1f-start_.Y-(top.Y-start_.Y)*knee+hangs_*4*knee*(1-knee)):0;
                if(block)line.Clear();
                for(int n=1;n<=bits;n++)
                {
                    float u=n/(float)bits;V p=V.Lerp(start_,top,u)-V.UnitY*(hangs_*4*u*(1-u)+.02f*MathF.Sin(time*1.7f+u*9)*u*(1-u)*4);
                    if(lift>0)p.Y+=lift*(u<knee?u/knee:(1-u)/(1-knee));
                    line.Add((p,.085f+(block?.06f:lay-.085f)*MathF.Pow(1-u,5),.085f,V.UnitX));
                }
                if(gap>.3f)Bundle(-gap);
                if(block && !coming) // The rest of the ring net still runs from there down to the drum.
                {
                    line.Clear();
                    V end_=OnDrum(start_,1);
                    for(int n=1;n<=12;n++){float u=n/12f;line.Add((V.Lerp(end_,start_,u)-V.UnitY*((.16f+.12f*slip)*4*u*(1-u)),.14f-.05f*slip+(lay-.14f)*MathF.Pow(1-u,4),.12f-.03f*slip,V.UnitX));}
                    Bundle(0);
                }
            }
            // The sea runs out of it: streams at first, drops at the end.
            const float dry=12;                  // Seconds until it stops dripping.
            float full=Wet<dry?(1-Wet/dry)*(1-Wet/dry):0;
            int many=Wet<dry && !leaving?(int)(70*full)+4:0;
            for(int i=0;i<many;i++)
            {
                float every=.5f+.3f*Any(i,1),clock=(time+i*.37f)/every,age=(clock-MathF.Floor(clock))*every,a=i*2.4f+MathF.Floor(clock)*1.7f; // Time between two of these drops, seconds since this one fell, and where round the bag.
                float fell=4.905f*age*age,high=Any(i,3)*Any(i,2)*Deep;
                Surface(high,a,.01f,out V at,out _,out _,out V away);
                at+=away*(.25f*age)-V.UnitY*fell;
                float floor=at.Z<0 || at.X<-3.1f?sea:0,tall=MathF.Min(.03f+(.25f+.5f*full)*age,at.Y-floor); // It ends on the deck or on the sea.
                if(tall>0)Line(Drops,at,at-V.UnitY*tall,.0025f+.0025f*full);
            }
            was=true;
        }
        const float sag=.2f,heavy=170;           // How far a full bag stretches its ropes, metres, and the load that counts as full.
        readonly List<(V At,float Wide,float Tall,V Flat)> line=new List<(V,float,float,V)>(); // The line that Bundle follows: each point, half the thickness of the netting there along Flat and across it, and that way.
        const float lay=.7f;                     // Half the width of a net where it lies on the drum.
        // Starts line with the piece of a net that lies on the drum, and returns where it leaves the drum towards a point. much: how much of that piece there is, 0 to 1. sunk: how deep it lies in the net that is there already, metres.
        V OnDrum(V to,float much,float sunk=0)
        {
            float y=to.Y-hub.Y,z=to.Z-hub.Z,far=MathF.Sqrt(y*y+z*z),round=drum*Wound-.06f-sunk; // That point from the axle, and how far from the axle the net lies.
            float turn=MathF.Atan2(z,y)+MathF.Acos(MathF.Min(1,round/MathF.Max(.01f,far))); // Where the net meets the drum, as an angle from its top that grows forward. Every net goes on in that way, over the top and down the front.
            float x=Math.Clamp(to.X-hub.X,-.12f,.12f);
            V P(float a)=>hub+new V(x,MathF.Cos(a)*round,MathF.Sin(a)*round);
            line.Clear();
            for(int n=0;n<=8;n++){float u=n/8f;line.Add((P(turn+1.7f*much*(1-u)),lay,.045f,V.UnitX));}
            return P(turn);
        }
        void Loopless(V top)                     // The steel ring that the two ropes lift the bag by.
        {
            for(int k=0;k<8;k++)
            {
                float a=k*MathF.PI/4,b=(k+1)*MathF.PI/4;
                Line(Rope,top+new V(MathF.Cos(a),MathF.Sin(a),0)*.07f,top+new V(MathF.Cos(b),MathF.Sin(b),0)*.07f,.016f);
            }
        }
        // Keeps a point of the bag, which is r thick there, over the transom and the port bulwark, and off the drum and the deck. True when it touches the drum.
        static bool Rail(ref V p,float r)
        {
            const float aft=.05f,port=-3.38f;    // Middle of the transom and of the bulwark.
            float off=MathF.Abs(p.Z-aft);
            if(MathF.Abs(p.X)<3.5f && off<r && p.Y>.2f)p.Y=MathF.Max(p.Y,.82f+MathF.Sqrt(r*r-off*off)*.9f);
            off=MathF.Abs(p.X-port);
            if(p.Z>0 && off<r && p.Y>.2f)p.Y=MathF.Max(p.Y,HeronHull.Bulwark+MathF.Sqrt(r*r-off*off)*.9f);
            float y=p.Y-hub.Y,z=p.Z-hub.Z,far=MathF.Sqrt(y*y+z*z),round=drum-.07f+r; // From the axle of the drum, and how near it may come.
            bool touch=MathF.Abs(p.X-hub.X)<1 && far<round && far>.01f;
            if(touch){p.Y=hub.Y+y*round/far;p.Z=hub.Z+z*round/far;}
            if(p.Z>.2f && MathF.Abs(p.X)<3.3f)p.Y=MathF.Max(p.Y,r*.6f);
            return touch;
        }
        /// <summary>Half the thickness of the bag d metres over its knot. Below 0 it is the loose netting under that.</summary>
        public float Thick(float d)
        {
            float open=.06f+.2f*Gape,bag;        // open: half the width of its mouth.
            if(d<0)return Tied?.03f+.35f*-d:open+.25f*-d*Gape;
            float u=Deep>0?d/Deep:2;             // 1 at the top of the fish.
            if(u<.42f)bag=Fat*MathF.Sqrt(MathF.Max(0,1-MathF.Pow((.42f-u)/.42f,2.3f)));
            else if(u<1)bag=Fat*(1-.5f*MathF.Pow((u-.42f)/.58f,1.8f));
            else bag=.05f+MathF.Max(0,.5f*Fat-.05f)*MathF.Exp(-(d-Deep)/(.3f*MathF.Max(.1f,Long-Deep)+.05f));
            return MathF.Max(MathF.Max(bag,.05f),(Tied?.03f:open)*MathF.Exp(-d/(Tied?.1f:.22f)));
        }
        /// <summary>Keeps a fish that pours out from going through the netting. p: one ball of it. r: half the width of that ball. False once it is under the mouth.</summary>
        public bool Within(ref V p,float r)
        {
            float best=99,d=0;V axis=default;    // Nearest place on the line through the bag: how far off it is, squared, metres over the knot, and where.
            for(int i=links-1;i>0;i--)
            {
                V piece=chain[i-1]-chain[i];float u=V.Dot(p-chain[i],piece)/MathF.Max(1e-6f,piece.LengthSquared()); // u: how far up this piece, 0 to 1.
                if(i==links-1 && u<0)return false;
                V on=chain[i]+piece*Math.Clamp(u,0,1);float far=V.DistanceSquared(p,on);
                if(far<best){best=far;axis=on;d=Long*(links-1-i+Math.Clamp(u,0,1))/(links-1);}
            }
            float room=MathF.Max(.01f,Thick(d)-r);
            if(best>room*room)p=axis+(p-axis)*(room/MathF.Sqrt(best));
            return true;
        }
        /// <summary>A place on the bag. d: as in Thick. a: angle round it. more: metres outside the netting. down: along the bag to the knot. around: the way a grows. away: straight out of it.</summary>
        public void Surface(float d,float a,float more,out V at,out V down,out V around,out V away)
        {
            float s=Math.Clamp((Long-d)/Long,0,1)*(links-1);
            int i=Math.Min((int)s,links-2);
            V p=chain[i],q=chain[i+1];
            V before=i>0?chain[i-1]:p+p-q,after=i<links-2?chain[i+2]:q+q-p;
            float u=s-i;
            V mid=.5f*(2*p+(q-before)*u+(2*before-5*p+4*q-after)*(u*u)+(3*p-before-3*q+after)*(u*u*u)); // Smooth through the four points.
            down=V.Normalize(V.Lerp(q-before,after-p,u)+V.UnitY*-1e-4f);
            if(d<0)mid+=down*-d;
            V across=V.Normalize(V.Lerp(side[i],side[i+1],u)),other=V.Cross(down,across);
            a+=.35f*MathF.Sin(time*.6f);         // It turns a little on its ropes.
            away=across*MathF.Cos(a)+other*MathF.Sin(a);around=other*MathF.Cos(a)-across*MathF.Sin(a);
            at=mid+away*(Thick(d)+more);
        }
        // Gathered netting along line, which is where a net goes through the air: folds of dark cloth with twine over them. from: metres of net from its end to the first point, so that the folds travel with the net.
        void Bundle(float from)
        {
            const int twines=6;                  // Strands that wind each way round it.
            float m=from;
            V[] last=null;
            for(int n=0;n<line.Count;n++)
            {
                var (at,w,h,flat)=line[n];
                V along=V.Normalize(line[Math.Min(n+1,line.Count-1)].At-line[Math.Max(n-1,0)].At);
                V one=flat-along*V.Dot(flat,along);one=V.Normalize(one.LengthSquared()<1e-5f?V.Cross(along,MathF.Abs(along.X)<.7f?V.UnitX:V.UnitZ):one); // A net that runs along flat itself takes another way across.
                V two=V.Cross(along,one);
                if(n>0)m+=(at-line[n-1].At).Length();
                float Fold(float a)=>.8f+.13f*MathF.Sin(a*3+m*2.3f+MathF.Sin(m*1.9f))+.1f*MathF.Sin(a*5-m*3.1f)+.07f*MathF.Sin(m*7.3f+a);
                V On(float a,float r)=>at+one*(MathF.Cos(a)*w*r)+two*(MathF.Sin(a)*h*r);
                for(int k=0;k<Sides;k++){float a=k*(2*MathF.PI)/Sides;Folds.Points.Add(On(a,Fold(a)));}
                var now=new V[2*twines];
                for(int k=0;k<2*twines;k++){float a=(k%twines)*(2*MathF.PI)/twines+(k<twines?1:-1)*m*4.1f;now[k]=On(a,Fold(a)+.05f);}
                for(int k=0;last!=null && k<2*twines;k++)Line(Twine,last[k],now[k],.008f);
                last=now;
            }
            if(line.Count>0)Folds.Ends.Add(line.Count);
        }
        // Turns the drum by the net that runs off it. out_: metres of net that are off it now.
        void Reel(float out_)
        {
            if(paid)Turned+=(reeled-out_)/(drum*Wound);
            reeled=out_;paid=true;
        }

        // ---- The trawl and the shrimp net astern. ----
        void Towed(HeronWatch w,V mouth,Func<V,V> afloat,bool catching)
        {
            var t=w.Trawl;
            if(w.NetPhase==0)return;
            float end=catching?Rise:.15f;        // Seconds left when all of it is in. With a catch the bag goes on alone.
            bool again=lead==sheds && w.NetPhase!=3; // The crane takes the empty bag out first. Then the net goes on from there.
            float share=w.NetPhase==3?Math.Clamp((left-end)/(HeronTrawl.HaulSeconds-end),0,1):again?Math.Clamp((Since(w)-lead)/(HeronTrawl.ShootSeconds-lead),0,1):1-left/HeronTrawl.ShootSeconds; // Share of net and ropes that is out.
            V entry=afloat(new V(roller.X+.1f,0,-1.7f)),flat=mouth-entry; // Where it goes into the water.
            flat.Y=0;
            float reach=flat.Length();           // From there to the mouth, metres.
            V dir=reach<.5f || flat.Z>0?-V.UnitZ:flat/reach,top=hub+new V(0,.72f,-.66f)*(drum*(1+(core-1)*share)); // The way it trails, and where it leaves the drum.
            if(reach<.5f || flat.Z>0)reach=MathF.Min(reach,.5f);
            float a=(roller-top).Length(),b=a+(entry-roller).Length(),all=b+reach+Tail; // Metres of net from the drum to the roller, to the sea, and to its far end.
            bool lifts=catching && w.NetPhase==3; // The crane takes the cod end over at the stern.
            float part=lifts?MathF.Min(1,left/Rise):again?MathF.Min(1,Since(w)/lead):1; // Share of the net between the drum and the stern that is still out while the crane has the bag.
            float far=lifts || again?MathF.Max(all*share,(b+.4f)*part):all*share; // The cod end is this far from the drum. A full one waits at the stern until the crane has it.
            Wound=1+(core-1)*MathF.Min(1,far/(b+Tail));Reel(far); // The long ropes at the end take no room on the drum.
            if(far<=0 || lifts && left<=Rise || shed)return; // Lift draws the rest.
            float aside=lifts?Ease(1-(left-Rise)/1.5f):again?Ease(1-(Since(w)-lead)/1.5f):0; // How far its end is drawn to where the crane takes the bag, 0 to 1.
            float open=Math.Clamp(reach/HeronTrawl.Warp,0,1)*MathF.Min(1,share*1.3f); // It opens as it goes out.
            float spread=MathF.Max(t.Bag>0?.27f:.12f,open*(t.Shut?.5f:1))*t.Half/HeronTrawl.HalfMouth;
            V across=V.Normalize(V.Cross(V.UnitY,-dir)),over=V.UnitX; // To starboard, out there and at the transom.
            float deep=t.Shrimping?t.Deep:0;
            // Middle of the net s metres from the drum. wet: the share of the way down to the depth it works at.
            V Middle(float s,out V side,out float most)
            {
                if(s<a){side=over;most=.78f;return V.Lerp(top,roller,s/a);}
                if(s<b){float u=(s-a)/(b-a);side=over;most=.78f;var p=V.Lerp(roller,entry,u);p.X+=(.5f-entry.X)*aside*u;p.Y+=.35f*4*u*(1-u)*.5f;return p;}
                float out_=s-b;side=V.Normalize(V.Lerp(over,across,MathF.Min(1,out_/4)));most=.78f+.42f*out_;
                return entry+V.UnitX*((.5f-entry.X)*aside)+dir*out_-V.UnitY*(deep*Math.Clamp(out_/MathF.Max(3,reach),0,1));
            }
            // Half the width of the net m metres from its cod end.
            float Wide(float m)
            {
                float bag=(.34f+.3f*MathF.Min(1,t.Bag/40f))*MathF.Sqrt(MathF.Min(1,m/.5f+.05f)); // The cod end is round with fish.
                return MathF.Max(bag,m<1.8f?0:HeronTrawl.HalfMouth*MathF.Pow((m-1.8f)/(Tail-1.8f),.8f)*spread);
            }
            // Over the roller and down to the sea it is one gathered bundle, wide where it lies on the drum and the roller.
            {
                float dry=MathF.Min(far,b+.5f);  // Metres of net that are in the air.
                int pieces=Math.Max(2,(int)(dry/.16f)); // The line has this many points after the ones on the drum.
                top=OnDrum(roller,Math.Clamp((far-a)/1.5f,.05f,1)); // The piece on the drum gets longer as the net starts to run.
                // Counted in whole numbers, here and in Ringed. Unity's Mono reckons floats in double precision, so a length that grows by a step may never reach its end.
                for(int n=1;n<=pieces;n++)
                {
                    float s=n==pieces?dry:dry*n/pieces,loose=Math.Clamp((s-a)/MathF.Max(.3f,b-a),0,1); // loose: the share of the way from the roller to the sea.
                    V p=Middle(s,out _,out _);
                    if(s>b)p=afloat(p)-V.UnitY*.06f;
                    float wide=(.62f-.3f*MathF.Sin(MathF.PI*MathF.Min(1,loose*1.1f)))*MathF.Min(1,.25f+(far-s)*.5f),tall=.05f+.05f*MathF.Min(1,s/a)+.05f*MathF.Sin(MathF.PI*loose);
                    line.Add((p+V.UnitY*(.1f*MathF.Min(1,s/a)+(s>a && s<b?.05f*MathF.Sin(time*2.3f+s*3):0)),wide,tall,V.UnitX));
                }
                if(far>a)Bundle(-far);
            }
            const float every=.34f;              // Metres from one row of knots to the next.
            int rows=(int)(Tail/every);
            for(int n=0;n<=rows;n++)
            {
                float m=n*every,s=far-m;         // Metres from the cod end, and from the drum.
                if(s<0)break;                    // The rest is still wound up.
                bool air=s<b;                    // It is in the bundle.
                V mid=Middle(s,out V side,out float most);
                float wide=MathF.Min(Wide(m),most);
                var row=front;
                bool sea=s>b && deep<=0;
                V port=mid-side*wide,right=mid+side*wide;
                if(sea){mid=afloat(mid);port=afloat(port);right=afloat(right);}
                float hump=MathF.Min(.3f,wide*.55f)*(m<2.6f?1:.35f); // How far its back stands out of the water.
                for(int k=0;k<=cells;k++)
                {
                    float u=2f*k/cells-1;        // -1 at the port edge, 1 at the starboard one.
                    row[k]=V.Lerp(mid,u<0?port:right,MathF.Abs(u))+V.UnitY*(s<b?.03f:.02f+hump*(1-u*u)-.16f*u*u+.03f*MathF.Sin(time*2.1f+m*1.7f+k*2.3f));
                }
                if(n>0 && !air)for(int k=0;k<cells;k++)
                {
                    float thick=m<3?.012f:.009f; // Twine, drawn thicker than life so that it shows from the deck.
                    Line(Twine,back[k],row[k+1],thick);Line(Twine,back[k+1],row[k],thick);
                }
                if(n>0 && !air){Line(Rope,back[0],row[0],.014f);Line(Rope,back[cells],row[cells],.014f);} // The edges are laced to a rope.
                if(n==0 && s>.5f)Corks.Add((mid+V.UnitY*(hump+.12f),.42f)); // The float on the cod end.
                front=back;back=row;
                if(n<rows)continue;
                // The headline with its floats, and from its ends the two ropes back to the boat.
                for(int k=0;k<8;k++)
                {
                    float u=k/4f-1,v=(k+1)/4f-1;
                    V p=V.Lerp(mid,u<0?port:right,MathF.Abs(u)),q=V.Lerp(mid,v<0?port:right,MathF.Abs(v));
                    Line(Rope,p,q,.022f);Corks.Add((p+V.UnitY*.07f,.3f));if(k==7)Corks.Add((q+V.UnitY*.07f,.3f));
                }
                for(int side_=-1;side_<=1;side_+=2)
                {
                    V edge=side_<0?port:right,rail=roller+V.UnitX*(.7f*side_);
                    if(s>a){Line(Rope,edge,rail,.018f);Line(Rope,rail,top+V.UnitX*(.7f*side_),.018f);}
                    else Line(Rope,edge,top+V.UnitX*(.7f*side_),.018f);
                }
            }
            float where=far-MathF.Min(5,5*open+1.6f); // The fish are in the belly, and in the cod end once it comes near.
            if(where>b+.8f){Shoal=Middle(where,out _,out float most2);Room=MathF.Max(.8f,MathF.Min(Wide(far-where),most2));}
        }

        // ---- The ring net on the port side. ----
        void Ringed(HeronWatch w,Func<V,V> afloat,bool catching)
        {
            if(w.NetPhase==0)return;
            float end=catching?RingRise-.5f:2.3f; // As in Towed. Then the last of it leaves the water.
            float share=w.NetPhase==3?Math.Clamp((left-end)/(HeronWatch.RingHaul-end),0,1):Math.Clamp((Since(w)-lead)/(HeronWatch.RingShoot-lead),0,1);
            Wound=1+(core-1)*share;
            float r=Ring*share;                  // The ring is as large as the net that is out.
            V middle=new V(near-r,0,corner+(2-corner)*MathF.Min(1,r/4)),side=afloat(new V(near-.1f,0,corner)),level=new V(hub.X-Crane.Hub.X,0,hub.Z-Crane.Hub.Z); // Where it leaves the water, and the level way from the block to the drum.
            level=level.LengthSquared()<.01f?V.UnitZ:V.Normalize(level);
            Shoal=new V(near-MathF.Max(r,.8f),0,middle.Z);Room=r;
            // The way of the net through the air: up out of the water, over the sheave, down to the drum and round it.
            road.Clear();mile.Clear();
            const float groove=HeronCrane.Groove+.05f;
            V over=V.Cross(V.UnitY,level);       // The way the axle of the sheave lies, and the way the net is spread there.
            V up=Crane.Hub-level*groove,off=Crane.Hub+level*groove; // Where it meets the sheave and where it leaves it.
            for(int n=0;n<10;n++){float u=n/10f;Road(V.Lerp(side,up,u)+new V(-.28f*4*u*(1-u),0,.05f*MathF.Sin(time*2.6f+u*8)*4*u*(1-u)));}
            float a=0,b;                         // Metres from the water to the top of the block, and to the drum.
            for(int n=0;n<=6;n++){float turn=MathF.PI*n/7.5f;Road(Crane.Hub-level*(groove*MathF.Cos(turn))+V.UnitY*(groove*MathF.Sin(turn)));if(n==3)a=mile[mile.Count-1];}
            off=road[road.Count-1];
            V down=OnDrum(Crane.Hub,w.NetPhase==1?Math.Clamp(Since(w)*2,.05f,1):1);          // Where it meets the drum.
            for(int n=1;n<8;n++){float u=n/8f;Road(V.Lerp(off,down,u)-V.UnitY*(.14f*4*u*(1-u)+.03f*MathF.Sin(time*2.1f+u*7)*u*(1-u)*4));}
            b=mile[mile.Count-1]+(road[road.Count-1]-down).Length();
            for(int n=8;n>=0;n--)Road(line[n].At);
            float whole_=mile[mile.Count-1];     // All of that way.
            float tail=w.NetPhase==3?Math.Clamp((end-left)/2.2f,0,1)*(catching?a:b):Math.Clamp(1-Since(w)/lead,0,1)*b; // Metres from the water to the end of it: on its way out from the drum, or in again, as far as the block with a bag behind it.
            V Spread(float s)=>s<a?over:V.Normalize(V.Lerp(over,V.UnitX,MathF.Min(1,(s-a)/(b-a)))+V.UnitX*1e-3f); // The way the net is spread there.
            // A place on the cork line. d: metres of net from the far side of the ring, below 0 for its aft half.
            V At(float d)
            {
                float m=MathF.Abs(d),s=m-MathF.PI*r+tail,aft=d<0?-1:1; // s: metres that it is out of the water already.
                if(s<=0)
                {
                    float turn=r<.01f?MathF.PI:m/r,pull=MathF.Pow(.5f-.5f*MathF.Cos(turn),8); // pull: how much the crane draws this part of the ring to the corner of the boat.
                    return afloat(middle+new V(-MathF.Cos(turn),0,aft*MathF.Sin(turn))*r+new V(-.1f,0,corner-middle.Z)*pull)+V.UnitY*.04f;
                }
                float wide=Half(s);              // The two halves hang side by side, each on its side of the bundle.
                return Way(s)+Spread(s)*(aft*wide*.8f*MathF.Min(1,s))+V.UnitY*(s>a?.1f:0)-V.UnitX*(s<a?.1f:0);
            }
            // Half the width of the bundle. It is pinched in the sheave, spreads in the water, and lies wide on the drum.
            float Half(float s)=>.2f+.4f*MathF.Exp(-s*1.6f)-.06f*MathF.Exp(-(s-a)*(s-a)*4)+(lay-.2f)*MathF.Exp(-MathF.Max(0,b-s)*1.8f);
            const int floats=44;                 // Corks on the line, and pieces of netting between them.
            float whole=MathF.PI*Ring,gap=2*whole/floats; // Half the length of the net, and metres from one cork to the next.
            float run=whole-MathF.PI*r+tail;     // Metres of each half that are out of the water.
            if(!was)Crane.Feed(run);
            Reel(-run);                          // What is out of the water comes off the metres in it.
            if(shed)return;                      // Lift draws it from the bag to the drum.
            // In the air both halves hang in one thick bundle, up over the block and down to the drum.
            if(run>.3f)
            {
                line.Clear();
                float until=MathF.Min(run,whole_); // Metres from the water to the end of it in the air, or all of the way.
                int pieces=Math.Max(2,(int)((until-tail)/.17f)); // The line has one point more than that.
                for(int n=0;n<=pieces;n++)
                {
                    float s=tail+(until-tail)*n/pieces,wide=Half(s)*(run<whole_?MathF.Min(1,.15f+(until-s)*1.5f):1)*(tail>0?MathF.Min(1,.2f+(s-tail)*1.5f):1); // Both its ends are narrow in the air.
                    line.Add((Way(s),wide,.15f-.05f*MathF.Exp(-(s-a)*(s-a)*6)-.1f*MathF.Exp(-MathF.Max(0,b-s)*2.4f),Spread(s)));
                }
                if(until-tail>.3f)Bundle(MathF.PI*r);
            }
            V q=default;bool known=false;        // The end of the last piece, where the next one starts, and whether that was worked out.
            for(int i=0;i<floats;i++)
            {
                float d=-whole+i*gap,e=d+gap,out_=MathF.Min(MathF.Abs(d),MathF.Abs(e))-MathF.PI*r+tail; // The two ends of this piece, and how far its first one is from the water.
                if(out_>b+.5f){known=false;continue;} // On the drum.
                V p=known?q:At(d);q=At(e);known=true;
                Line(Rope,p,q,.016f);Corks.Add((p,.2f));
                if(out_>0)continue;              // Its netting is in the bundle.
                // Netting hangs down from it.
                const float fall=.5f;
                V P(V x)=>x+new V(middle.X-x.X,0,middle.Z-x.Z)*(.3f/MathF.Max(.3f,r))-V.UnitY*fall;
                V p1=P(p),q1=P(q);
                for(int k=0;k<3;k++)for(int j=0;j<2;j++)
                {
                    float u=k/3f,v=(k+1)/3f,g=j/2f,h=(j+1)/2f;
                    V p00=V.Lerp(V.Lerp(p,q,u),V.Lerp(p1,q1,u),g),p11=V.Lerp(V.Lerp(p,q,v),V.Lerp(p1,q1,v),h);
                    V p01=V.Lerp(V.Lerp(p,q,u),V.Lerp(p1,q1,u),h),p10=V.Lerp(V.Lerp(p,q,v),V.Lerp(p1,q1,v),g);
                    Line(Twine,p00,p11,.008f);Line(Twine,p01,p10,.008f);
                }
            }
            for(int i=1;i<road.Count && mile[i]<=b;i++)if(mile[i-1]>=tail)Line(Rope,road[i-1],road[i],.018f); // The purse line, which also holds the ring while it lies there.
        }
        readonly List<V> road=new List<V>();     // The way of the ring net through the air, from the water to the drum and round it. See Ringed.
        readonly List<float> mile=new List<float>(); // Metres from the start of road to each of its points.
        void Road(V p){mile.Add(road.Count==0?0:mile[mile.Count-1]+(p-road[road.Count-1]).Length());road.Add(p);}
        // The place s metres along road.
        V Way(float s)
        {
            int i=1;while(i<road.Count-1 && mile[i]<s)i++;
            return V.Lerp(road[i-1],road[i],Math.Clamp((s-mile[i-1])/MathF.Max(1e-4f,mile[i]-mile[i-1]),0,1));
        }

        static void Line(List<Strand> to,V a,V b,float radius)=>to.Add(new Strand{A=a,B=b,Radius=radius});
        static float Ease(float u){u=Math.Clamp(u,0,1);return u*u*(3-2*u);} // Starts and stops gently.
        static V Curve(V a,V b,V c,V d,float u){float v=1-u;return a*(v*v*v)+b*(3*v*v*u)+c*(3*v*u*u)+d*(u*u*u);}
        static float Any(int n,int k){float a=MathF.Sin(n*12.9898f+k*78.233f+1)*43758.5453f;return a-MathF.Floor(a);} // The same number from 0 to 1 every time. k: which of n's numbers.
    }
}
