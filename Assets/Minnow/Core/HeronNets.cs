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
        static readonly V hub=HeronSpool.Hub,roller=new V(-2.05f,1,-.03f); // Middle of the net drum, and top of the roller on the transom behind it.
        const float drum=HeronSpool.Brim;        // Radius of the drum with all its net.
        const float Ring=HeronShip.RingRadius,near=-4,corner=-.05f; // The ring net's nearest edge lies here, metres to starboard, and it leaves the water this far forward of the transom.
        const float idle=.4f,carry=3.3f,leave=6.2f; // Seconds that the empty bag still hangs there, that the crane then takes to lay its neck on the drum, and until the drum has wound it up.
        const float wind=4.4f;                   // How far the drum turns for that, radians.

        // ---- What the last Step worked out. ----
        public readonly HeronSpool Spool=new HeronSpool(); // The net on the drum.
        readonly HeronSpool.Coil trawl,seine;    // All of the trawl, and all of the ring net, wound up there.
        float on;                                // Metres of net on the drum.
        float aim,miss;                          // Metres that should be there, and how many fewer there are because the net has just passed from one hand to the next, such as from the winch to the crane. That evens out within a second.
        bool known;                              // These belong to this net. False before its first frame.
        public bool Bag {get;private set;}       // The bag is in sight: on its way up, hanging, or going back empty.
        public bool Afloat {get;private set;}    // A bag with fish still lies in the water at the end of the net, and the crane has not taken it yet. Bag is false then.
        readonly V[] trail=new V[links];         // Where the line through its middle lies there, as in chain. Towed and Ringed work that out.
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
        const int cells=16;                      // Diamonds across the trawl.
        V[] front=new V[cells+1],back=new V[cells+1]; // The row of knots that is being placed, and the one before it.
        bool shed;                               // A new net goes out while the crane still holds the empty bag. That is its end, so the crane takes it out again.
        float lead=run_;                         // Seconds of the shooting until the end of the net is at the sea.
        const float run_=1.4f;                   // Those seconds from the drum.
        static float Sheds(HeronTrawl t)=>t.On?2.6f:1.7f; // And from the deck with the empty bag.
        float ajar;                              // How far the mouth of the trawl is open, half with too little speed, 1 with enough. Smoothed.
        float let=99;                            // Seconds since the crane let the end of a new net go at the sea.
        bool was,hung;                           // There was a bag in the last frame, and it hung over the deck.

        /// <summary>One frame. mouth: middle of the trawl's headline, model metres. afloat: gives the place on the drawn sea straight above or below a point. dt: seconds since the last one.</summary>
        public void Step(HeronWatch w,V mouth,Func<V,V> afloat,float dt)
        {
            var t=w.Trawl;
            if(float.IsNaN(mouth.LengthSquared()) || float.IsInfinity(mouth.LengthSquared()))mouth=V.Zero; // From a damaged packet.
            Twine.Clear();Rope.Clear();Drops.Clear();Corks.Clear();Folds.Points.Clear();Folds.Ends.Clear();Heart.Points.Clear();Heart.Ends.Clear();Room=0;
            time+=dt;Wet+=dt;burst+=dt;
            float wound=Wind(gone);if(!shed)gone+=dt;wound=Wind(gone)-wound; // wound: how much farther the drum has wound the empty bag up now, radians.
            Anew=w.Tick<tick-100;tick=w.Tick;    // The count starts again with each trip. A guest's own may run two seconds ahead at most.
            if(Anew){burst=Wet=99;Crane.Reset();}
            var net=t.On?trawl:seine;
            bool fresh=Anew || Spool.Net!=net;   // Nothing of this net was seen before.
            if(fresh){Spool.Fit(net);was=hung=ring=shed=known=false;gone=let=99;lies=wound=0;} // An empty bag of the last net goes away with that net.
            if(wound>0 && was){Spool.Spin(wound);on=aim=Spool.On;miss=0;known=true;}
            bool hangs=t.Landed || t.Open,empty=hung && !hangs && t.Bag==0; // The bag hangs over the deck, and the last fish has just left it.
            if(empty)gone=0;
            hung=hangs;
            if(phase!=w.NetPhase || empty)
            {
                if(phase!=w.NetPhase && (w.NetPhase!=2 || Anew))left=w.NetTime; // The last moment of the shooting runs out smoothly.
                lead=w.NetPhase==2?lead:run_;
                if(w.NetPhase!=0)                // The empty bag of the same net goes out with it. Any other is gone, and on the drum it is lost under the net that runs off.
                {
                    shed=w.NetPhase==1 && was && gone<idle+carry && ring!=t.On;
                    if(shed)lead=Sheds(t);else gone=99;
                }
            }
            phase=w.NetPhase;left+=(w.NetTime-left)*(1-MathF.Exp(-18*dt));
            if(shed && (w.NetPhase!=1 || Since(w)>=lead)){shed=false;gone=99;}
            if(t.Dredging){Swing(w,afloat,false,dt);Bag=Afloat=was=hung=shed=false;gone=99;Rest(dt);Floats(Spool.Coiled);return;}
            bool bait=t.Within.Count>0 && t.Within[0].Kind==(MarketFish)(byte)PoleRig.Nehu; // It goes into the tank, not on deck.
            bool catching=t.Bag>0 && !bait;      // A bag will come aboard.
            if(t.Within.Count>0)Kind=(StockKind)(byte)t.Within[0].Kind;
            else if(t.On && t.Shrimping)Kind=ShrimpGround.Kind;
            else if(Kind==ShrimpGround.Kind)Kind=StockKind.Mackerel;
            Swing(w,afloat,catching,dt);Afloat=false;
            if(t.On)Towed(w,mouth,afloat,catching,dt);
            else Ringed(w,afloat,catching,dt);
            Lift(w,afloat,catching,dt);
            if(w.NetPhase==0 && !Bag)Rest(dt);
            if(t.On || w.NetPhase==0 || shed)Floats(Spool.Coiled); // Ringed has its own.
        }
        // All of the net belongs on the drum now. What is missing comes on within a second.
        void Rest(float dt)
        {
            float full=Spool.Net.Full;if(MathF.Abs(full-aim)>.01f)miss+=full-aim;
            miss=known?miss*MathF.Exp(-3*dt):0;aim=full;on=aim-miss;Spool.Hold(on);known=true;
        }
        // The floats that are wound up. until: the turn up to which they are.
        void Floats(float until){foreach(var c in Spool.Net.Corks)if(c.Turn<=until)Corks.Add((Spool.Net.Edge(c.Turn,c.Side,Spool.Turned),c.Size));if(Spool.Net==trawl && until>trawl.Most-.05f && !Corks.Exists(c=>c.Size>=Buoy))Corks.Add((trawl.Edge(trawl.Most,0,Spool.Turned),Buoy));}
        // Winds the net so far that to metres of it are on the drum. from: where it comes from. dt: seconds since the last time.
        void Reel(float to,V from,float dt)
        {
            if(known && MathF.Abs(to-aim)>14*dt)miss+=to-aim; // No winch is that quick.
            miss*=known?MathF.Exp(-3*dt):0;aim=to;on=to-miss;
            Spool.Wind(on,from,known?dt:-1);known=true;
        }
        public HeronNets()
        {
            trawl=new HeronSpool.Coil(true,HeronTrawl.Warp+5-Brail,Tail+Brail);
            for(int k=0;k<=8;k++){float u=k/4f-1;trawl.Corks.Add((trawl.Angle(trawl.Lead+Brail*(1-MathF.Abs(u))),u*.8f,.24f));}
            seine=new HeronSpool.Coil(false,0,Held+whole+Long);
            for(int i=0;i<floats;i++){float d=-whole+i*gap;seine.Corks.Add((seine.Angle(Held+whole-MathF.Abs(d)),d<0?-.8f:.8f,.2f));}
            Spool.Fit(seine);
        }
        const float Held=10.5f;                  // Metres of the ring net without corks, between the drum and the sea while it is out.
        public const float Buoy=.32f;            // Size of the float on the cod end, the largest one of the trawl.
        const float Brail=1.5f;                  // The ends of the trawl's headline come aboard that many metres before its middle.
        const int floats=44;                     // Corks on the line of the ring net, and pieces of netting between them.
        const float whole=MathF.PI*Ring,gap=2*whole/floats; // Half the length of the ring net, and metres from one cork to the next.

        float Since(HeronWatch w)=>(w.Trawl.On?HeronTrawl.ShootSeconds:HeronWatch.RingShoot)-left; // Winch seconds since the net started to run out.

        // ---- The crane. ----
        // Where the ring of the bag is on its way aboard. left: seconds to the end of the haul.
        V Aboard(float left,Func<V,V> afloat)
        {
            float u=Ease(1-left/(ring?RingRise:Rise));
            V from=afloat(ring?new V(-4.2f,0,corner):new V(.5f,0,-2.1f));
            // The trawl's slides over the transom to starboard of the winch controls, the ring net's comes up behind the port corner and goes over the drum.
            return ring?Curve(from,new V(-4.4f,5.4f,-.6f),new V(-1.9f,5.9f,.2f),Hang,u):Curve(from,new V(.5f,3.4f,-1.6f),new V(.8f,4,-.4f),Hang,u);
        }
        // The neck of the empty bag on its way out again with a new net, see shed. since: as Since.
        V Out(float since,Func<V,V> afloat)
        {
            float u=Math.Clamp(since/lead,0,1);
            return Aboard((ring?RingRise:Rise)*u,afloat)+(Away(gone)-Hang)*((1-u)*(1-u)); // The way it came, from where the crane has it now.
        }
        // The neck of the empty bag on its way to the drum. since: seconds since the last fish fell out. The crane takes it round over the stern and lays it on top, so that the bag lies behind it, and the drum winds it up from there.
        V Away(float since)
        {
            var net=Spool.Net;float neck=net.Angle(net.Full-Long); // Turn of the drum's net at which the bag starts.
            return since>idle+carry?net.Edge(neck,0,Spool.Turned):Curve(Hang,new V(.2f,4.4f,1.2f),new V(-2.3f,4.6f,-1.4f),net.Edge(neck,0,neck),Ease((since-idle)/carry));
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
            if(coming || hangs || Afloat)ring=!t.On;
            if(coming || Afloat)gone=99;
            bool leaving=!coming && !hangs && !Afloat && gone<leave;
            Bag=coming || hangs || leaving;
            if(!Bag)
            {
                // The bare hook goes down to the net before the crane lifts it, and comes up again after a net went out with it.
                let+=dt;
                float low=w.NetPhase==3 && catching?Ease((start+.9f-left)/.9f):1-Ease(let/.9f); // 1 with the hook at the sea.
                if(w.NetPhase!=0 && low>0){V end=V.Lerp(Crane.Hub-V.UnitY*fall,w.NetPhase==3?afloat(t.On?new V(.5f,0,-2.1f):new V(-4.2f,0,corner)):Hook,low);Loopless(end);Reeve(end,.016f);}
                if(!Afloat){was=ring=false;load=Gape=0;return;}
            }
            if(Bag)let=shed?0:99;
            // Where its ropes hold it.
            V to=Hang;
            bool laid=leaving && !shed && gone>idle+carry; // Its neck is on the drum, and the crane has let go.
            if(Afloat)to=trail[0];
            else if(coming)to=Aboard(left,afloat);
            else if(leaving)to=shed?Out(Since(w),afloat):Away(gone);
            bool lies_=!was && coming && to.Y<afloat(to).Y+.5f; // Somebody who has just come sees it for the first time, and it still floats.
            if(!was)
            {
                path=Hook=to;burst=99;heave=spare=0;
                Mates=FishPour.Mates(t.Bag+t.Loose.Count,Kind);load=t.Bag*(1+Mates)*FishPour.Bulk(Kind);bob=-sag*MathF.Min(1,load/heavy);
                V away=!lies_?-V.UnitY:ring?-V.UnitX:-V.UnitZ; // The way from its neck to its knot.
                for(int i=0;i<links;i++)chain[i]=old[i]=to+away*(Long*i/(links-1));
            }
            if(Afloat){path=Hook=to;bob=heave=spare=0;for(int i=0;i<links;i++)chain[i]=old[i]=trail[i];} // It goes where the net pulls it.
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
            V slow=Hook;                         // Where the hook is before these steps.
            const float longest=.3f;             // Most seconds that are stepped in one frame.
            if(dt>longest){V carry_=(path+V.UnitY*bob-Hook)*(1-longest/dt);slow+=carry_;for(int i=0;i<links;i++){chain[i]+=carry_;old[i]+=carry_;}} // After a hitch the bag comes along with its hook. Else it would be thrown up.
            spare=Afloat?0:MathF.Min(spare+dt,longest);
            int steps=(int)(spare/h);spare-=steps*h;
            for(int n=1;n<=steps;n++)
            {
                heave+=((-sag*MathF.Min(1,load/heavy)-bob)*beat*beat-rest*heave)*h;bob+=heave*h;
                Hook=V.Lerp(slow,path+V.UnitY*bob,n/(float)steps);
                bool lying=coming && Hook.Y<afloat(Hook).Y+.3f; // With fresh fish in it, it floats until the crane has its neck out of the water.
                for(int i=1;i<links;i++)
                {
                    bool sunk=chain[i].Y<afloat(chain[i]).Y;
                    V speed=(chain[i]-old[i])*(sunk?.93f:calm);
                    old[i]=chain[i];chain[i]+=speed+pull*(h*h*(!sunk?1:lying?-.1f:.4f));
                    if(shed){V down=(Hook+V.Normalize(pull)*(piece*i)-chain[i])*.06f;chain[i]+=down;old[i]+=down*.9f;} // The crane is in a hurry. The wet net stays under its hook all the same.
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
            V over=was?side[0]:Afloat || lies_?V.UnitX:V.UnitZ; // As in the last frame, or the bag would spin where it lies along that way.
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
            V top=Hook+V.UnitY*.06f;if(!laid && !Afloat)Loopless(top);
            float sea=afloat(Low).Y;
            if(Afloat || coming && Hook.Y-.5f<afloat(Hook).Y)Wet=99;
            else if(coming && Wet>90){Wet=0;Broke=afloat(Hook);}
            if(!laid && !Afloat)Reeve(top,.016f);
            // The slack net from the drum or the block to the hook.
            line.Clear();
            float slip=leaving?Ease(gone/.9f)*(shed?1-Ease(Since(w)/.9f):1):0; // The empty net slides off the block, and back onto it when it goes out again.
            bool block=ring && slip<1 && !Afloat;         // It still runs over that. Then only the neck of the bag hangs from there, and the rest goes on to the drum.
            V peak=block && !coming?V.Lerp(Crane.Hub+V.UnitY*(HeronCrane.Groove+.05f),top,slip):top; // The highest point of the net between the drum and the bag.
            float gap=(top-peak).Length(),last=0; // last: metres of net up to peak, 0 while Ringed draws that.
            if(!laid && !Afloat && !(ring && coming))     // The net between the drum and that point. Ringed draws it while the ring net comes in.
            {
                V from=block?peak:V.Lerp(roller,top,Ease(top.Y-.9f)); // The trawl still comes over the roller while the bag is low.
                Reel(Spool.Net.Full-Long-(Spool.End-peak).Length()-gap,from,dt);
                V start_=Spool.Leave(line,from,out float ring_); // ring_: metres of net up to the first ring of line.
                float far=(peak-start_).Length(),hangs_=(.12f+.12f*slip)*MathF.Min(1,far/4),wide=line[line.Count-1].Wide,tall=line[line.Count-1].Tall; // How long it is, how far it sags, and half its width and thickness at the drum.
                const int bits=16;               // Pieces along it.
                float off_=(peak.X-start_.X)/MathF.Max(.1f,far),turns=line.Count==1?Ease((MathF.Abs(off_)-.4f)/.5f):0; // How far it runs off sideways, -1 to 1, and how far its rows should turn for that, 0 to 1. They only do where it folds back over the coils.
                lies=was?lies+Math.Clamp(turns-lies,-2.5f*dt,2.5f*dt):turns;
                bool folded=line.Count==1;
                V sideways=V.UnitZ*(off_<0?-1:1); // The way its rows lie once they have turned.
                V Rows(float much)=>V.Normalize(V.Lerp(V.UnitX,sideways,Ease(much*lies)));
                float flat_=wide;wide+=(.17f-wide)*lies; // flat_: half its width on the coils.
                if(folded && lies>0)line[0]=(start_-V.Normalize(start_-hub-V.UnitX*(start_.X-hub.X))*(.07f*lies),wide,tall,Rows(1)); // Its end is tucked into the coils there.
                // Where it would sink under the roller on the transom, that holds it up. knee: how far along it the roller is, 0 to 1. lift: how far it is held up there, metres.
                float knee=start_.Z>roller.Z && peak.Z<roller.Z?(start_.Z-roller.Z)/(start_.Z-peak.Z):0;
                float lift=knee>0 && !block?MathF.Max(0,roller.Y+.1f-start_.Y-(peak.Y-start_.Y)*knee+hangs_*4*knee*(1-knee)):0;
                for(int n=1;n<=bits;n++)
                {
                    float u=n/(float)bits,thin=.14f-.055f*(block?slip:1);V p=V.Lerp(start_,peak,u)-V.UnitY*(hangs_*4*u*(1-u)+.02f*MathF.Sin(time*1.7f+u*9)*u*(1-u)*4);
                    if(lift>0)p.Y+=lift*(u<knee?u/knee:(1-u)/(1-knee));
                    if(knee>0 && !block)p.X+=(start_.X+(peak.X-start_.X)*MathF.Max(0,u-knee)/(1-knee)-p.X)*(1-Ease(peak.Y-1.4f)); // It runs straight off the drum to the roller, and turns to the bag from there.
                    float out_=MathF.Sqrt((p.Y-hub.Y)*(p.Y-hub.Y)+(p.Z-hub.Z)*(p.Z-hub.Z)),side_x=MathF.Abs(p.X-hub.X); // From the axle, and to the side of the drum's middle.
                    float clear_=.9f-.5f*Ease((MathF.Abs(side_x-.87f)-.1f)/.7f); // So far from the axle it has to be there. It rises gently to the cheeks of the drum and lies over them.
                    if(out_<clear_){p.Y=hub.Y+(p.Y-hub.Y)*clear_/MathF.Max(.01f,out_);p.Z=hub.Z+(p.Z-hub.Z)*clear_/MathF.Max(.01f,out_);}
                    float near_=MathF.Pow(1-u,4); // 1 at the drum.
                    float from_=folded?wide:flat_+(wide-flat_)*Ease(u*5); // Half its width if it did not get thinner.
                    line.Add((p,thin+(from_-thin)*near_,thin*.9f+(tall-thin*.9f)*near_,Rows(folded?1:Ease(u*5))));
                }
                Gather(line,ring_,Folds,Twine);last=Lace(ring_,gap<=.3f);
            }
            if(gap>.3f)                          // And from the block to the bag.
            {
                line.Clear();
                float sea_=Math.Clamp((gap-fall)/4,0,1); // 1 with the bag down at the sea, where Ringed goes on from this.
                V level=Crane.Hub-hub,flat=V.Normalize(V.Lerp(V.UnitX,V.Normalize(new V(-level.Z,0,level.X+1e-4f)),sea_)); // The way the net is spread.
                int pieces=Math.Max(8,(int)(gap/.17f));
                for(int n=0;n<=pieces;n++)
                {
                    float u=n/(float)pieces;
                    line.Add((V.Lerp(peak,top,u)+V.UnitX*(-.38f*sea_*4*u*(1-u)),.085f+.055f*(1-u)+.4f*sea_*MathF.Exp(-1.6f*(1-u)*gap),.085f+.065f*sea_,flat));
                }
                Gather(line,-gap,Folds,Twine);if(last>0)Lace(last,true);
            }
            // The sea runs out of it: streams at first, drops at the end.
            const float dry=12;                  // Seconds until it stops dripping.
            float full=Wet<dry?(1-Wet/dry)*(1-Wet/dry):0;
            int many=Wet<dry && !leaving?(int)(70*full)+4:0;
            for(int i=0;i<many;i++)
            {
                float age=Drop(i,out float round),a=i*2.4f+round*1.7f,high=Any(i,3)*Any(i,2)*Deep; // age: seconds since this one fell. a: where round the bag.
                Surface(high,a,.01f,out V at,out _,out _,out V away);
                Fall(at+away*(.25f*age),age,full,at.Z<0 || at.X<-3.1f?sea:0);
            }
            if(!ring)                            // The float on the knot of the trawl's cod end. It stays on the sea until the knot comes up to it, except with the net far below.
            {
                V knot=Low-V.UnitY*.16f;float under=knot.Z<0?afloat(knot).Y+.05f-knot.Y:0; // under: metres from there up to the sea.
                if(under>0)knot.Y+=under*(1-Ease((under-Long-.2f)/2));
                Corks.Add((knot,Buoy));
            }
            was=true;
        }
        // Seconds since drop i fell. Each falls again and again. round: how often it has.
        float Drop(int i,out float round){float every=.5f+.3f*Any(i,1),clock=(time+i*.37f)/every;round=MathF.Floor(clock);return (clock-round)*every;}
        // Draws a drop that left at age seconds ago. full: how wet that still is, 0 to 1. floor: the height of the deck or the sea under it.
        void Fall(V at,float age,float full,float floor)
        {
            at.Y-=4.905f*age*age;
            float tall=MathF.Min(.03f+(.25f+.5f*full)*age,at.Y-floor);
            if(tall>0)Line(Drops,at,at-V.UnitY*tall,.0025f+.0025f*full);
        }
        // Water runs out of a net that the winch draws out of the sea. place: where the middle of the net is, for 0 at the sea to 1 where it has run dry. wide: half its width, to starboard and to port.
        void Drip(Func<float,V> place,float wide,Func<V,V> afloat)
        {
            for(int i=0;i<30;i++)
            {
                float age=Drop(i,out float round),u=Any(i+(int)round*31,4);u*=u; // u: most of it runs out close to the sea.
                V at=place(u)+V.UnitX*(wide*(2*Any(i+(int)round*31,5)-1));
                if(at.Z<0 || at.X<-3.4f)Fall(at,age,1-u,afloat(at).Y);
            }
        }
        const float sag=.2f,heavy=170;           // How far a full bag stretches its ropes, metres, and the load that counts as full.
        float lies;                              // How far the rows of the net to the hanging bag have turned where it folds back over the coils, 0 to 1.
        readonly List<(V At,float Wide,float Tall,V Flat)> line=new List<(V,float,float,V)>(); // The line that Gather follows: each point, half the thickness of the netting there along Flat and across it, and that way.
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
            // Under the edge it lies against the wall, and over that it rolls round it. off: how far from the wall, d: from the edge, metres.
            static void Wall(ref float off,ref float y,float edge,float r)
            {
                if(MathF.Abs(off)>=r || y>=edge+r)return;
                if(y<edge){off=off<0?-r:r;return;}
                float d=MathF.Sqrt(off*off+(y-edge)*(y-edge));
                if(d<r && d>.001f){off*=r/d;y=edge+(y-edge)*r/d;}
            }
            float away=p.Z-aft;
            if(MathF.Abs(p.X)<3.5f){Wall(ref away,ref p.Y,.82f,r);p.Z=aft+away;}
            away=p.X-port;
            if(p.Z>0){Wall(ref away,ref p.Y,HeronHull.Bulwark,r);p.X=port+away;}
            float y=p.Y-hub.Y,z=p.Z-hub.Z,far=MathF.Sqrt(y*y+z*z),round=drum-.05f+r; // From the axle of the drum, and how near it may come.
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
        // The two ropes along the edges of the netting in line, and the floats that are not on the drum yet. from: metres of net up to the first point. all: the floats of the rest are at the last point. Returns the metres up to there.
        float Lace(float from,bool all)
        {
            var net=Spool.Net;
            V port=default,right=default;        // Where the ropes are at the last point.
            for(int n=0;n<line.Count;n++)
            {
                var (at,wide,tall,flat)=line[n];
                V along=Ahead(line,n),one=Across(along,flat,ref wide,tall),up=V.Normalize(V.Cross(one,along))*(tall*.6f+.012f); // The ways along and across it, and out of it.
                V a=at-one*(wide*.8f)+up,b=at+one*(wide*.8f)+up;
                if(n>0)
                {
                    Line(Rope,port,a,.013f);Line(Rope,right,b,.013f);
                    float until=from+(at-line[n-1].At).Length();
                    foreach(var c in net.Corks)
                    {
                        float m=net.Metres(c.Turn);
                        if(c.Turn>Spool.Coiled && m>=from && (m<until || all && n==line.Count-1)){float u=MathF.Min(1,(m-from)/MathF.Max(1e-4f,until-from));Corks.Add((c.Side<0?V.Lerp(port,a,u):V.Lerp(right,b,u),c.Size));}
                    }
                    from=until;
                }
                port=a;right=b;
            }
            return from;
        }
        // The way that line runs at its point n. Straight up if the points next to that lie in one place.
        static V Ahead(List<(V At,float Wide,float Tall,V Flat)> line,int n)
        {
            V way=line[Math.Min(n+1,line.Count-1)].At-line[Math.Max(n-1,0)].At;return way.LengthSquared()<1e-10f?V.UnitY:V.Normalize(way);
        }
        // The way across a net that runs along some direction. flat: the way it is spread. Where it runs off sideways, its rows slide past each other instead of turning. So a bend makes it narrower, and its inner edge does not cross itself. w: half its width, which this makes smaller. h: half its thickness, the least that w can be.
        static V Across(V along,V flat,ref float w,float h)
        {
            float lean=V.Dot(flat,along);        // How far it runs along flat, -1 to 1.
            V one=flat-along*(lean*Ease((MathF.Abs(lean)-.5f)/.45f));float size=one.Length();
            w=MathF.Max(MathF.Min(w,h),w*size);
            return size<.01f?V.Normalize(V.Cross(along,MathF.Abs(along.X)<.7f?V.UnitX:V.UnitZ)):one/size; // One that runs along flat itself takes another way across.
        }
        public const int Twines=6;               // Strands that wind each way round gathered netting.
        // Gathered netting along line, which is where a net goes through the air or lies on the drum: folds of dark cloth, with strands of twine over them. from: metres of net from its inner end to the first point, so that the folds travel with the net. wound: so many of the first points have twine round them.
        internal static void Gather(List<(V At,float Wide,float Tall,V Flat)> line,float from,Cloth folds,List<Strand> twine,int wound=int.MaxValue)
        {
            float m=from;
            V[] last=null;
            for(int n=0;n<line.Count;n++)
            {
                var (at,w,h,flat)=line[n];
                V along=Ahead(line,n);
                V one=Across(along,flat,ref w,h),two=V.Normalize(V.Cross(along,one));
                if(n>0)m+=(at-line[n-1].At).Length();
                float Fold(float a)=>.8f+.13f*MathF.Sin(a*3+m*2.3f+MathF.Sin(m*1.9f))+.1f*MathF.Sin(a*5-m*3.1f)+.07f*MathF.Sin(m*7.3f+a);
                float pleat=w>h*2?.3f:.1f;       // Wide netting lies in pleats.
                V On(float a,float r)=>at+one*(MathF.Cos(a)*w*r)+two*(MathF.Sin(a)*h*(r+pleat*MathF.Cos(a*Sides/2)*MathF.Sin(m*1.3f+a*2)));
                for(int k=0;k<Sides;k++){float a=k*(2*MathF.PI)/Sides;folds.Points.Add(On(a,Fold(a)));}
                bool winds=twine!=null && n<wound;V[] now=winds?new V[2*Twines]:null; // Twine runs up to this point.
                for(int k=0;winds && k<2*Twines;k++){float a=(k%Twines)*(2*MathF.PI)/Twines+(k<Twines?1:-1)*m*4.1f;now[k]=On(a,Fold(a)+.05f);}
                for(int k=0;last!=null && winds && k<2*Twines;k++)Line(twine,last[k],now[k],.008f);
                last=now;
            }
            if(line.Count>0)folds.Ends.Add(line.Count);
        }
        // ---- The trawl and the shrimp net astern. ----
        void Towed(HeronWatch w,V mouth,Func<V,V> afloat,bool catching,float dt)
        {
            float half=w.NetPhase==3?.5f:.4f;    // Share of the time that the net itself takes, and not its ropes.
            var t=w.Trawl;
            if(w.NetPhase==0)return;
            float end=catching?Rise:.15f;        // Seconds left when all of it is in. With a catch the bag goes on alone.
            bool again=lead>run_ && w.NetPhase!=3; // The crane takes the empty bag out first. Then the net goes on from there.
            float share=w.NetPhase==3?Math.Clamp((left-end)/(HeronTrawl.HaulSeconds-end),0,1):again?Math.Clamp((Since(w)-lead)/(HeronTrawl.ShootSeconds-lead),0,1):1-left/HeronTrawl.ShootSeconds; // Share of net and ropes that is out.
            V entry=afloat(new V(roller.X+.1f,0,-1.7f)),flat=mouth-entry; // Where it goes into the water.
            flat.Y=0;
            float off=flat.Length(),sure=Ease((off-1)/6)*Ease(-flat.Z/3),reach=MathF.Max(Brail,1+(off-1)*sure); // Metres from there to the mouth, how much the net points to it, 0 to 1, and metres to where the mouth is drawn. Close by it hangs straight astern.
            V dir=V.Normalize(-V.UnitZ*(1-sure)+flat*(sure/MathF.Max(.1f,off))),top=Spool.End; // The way it trails, and where it leaves the drum.
            const float a=.75f;float b=a+(entry-roller).Length(); // Metres of net from the drum to the roller, and to the sea.
            if(shed || catching && w.NetPhase==3 && left<=Rise)return; // Lift draws the rest.
            bool lifts=catching && w.NetPhase==3; // The crane takes the cod end over at the stern.
            float net=b+Tail+Brail,far=share<half?net*share/half:net+(HeronTrawl.Warp-Brail)*(share-half)/(1-half); // Metres from the drum to the cod end when the headline lies on the drum, and now. The winch hauls the thin ropes quicker than the net.
            float gape=t.Shut?.5f:1;
            ajar=known?ajar+(gape-ajar)*(1-MathF.Exp(-2*dt)):gape;
            // With a bag the drum already stops, or only starts, at the length that Lift has there, and the crane draws the net aside in the meantime. Else the drum would turn back.
            Reel(trawl.Full-(lifts || again?MathF.Max(far,Long+(Spool.End-Aboard(Rise,afloat)).Length()):far),roller,dt); // It turns as the winch pays out, not as the boat moves.
            if(lifts || again)far=MathF.Max(far,b+(lifts?Long+.3f:.4f)); // A full cod end waits at the stern until the crane has it.
            Afloat=lifts;
            float cod=lifts?Long:0;              // Metres at its end that Lift draws, which are the bag with the fish.
            far=MathF.Min(far,b+reach+Tail);     // The ropes are slack until the boat has drawn them out.
            if(far<=0)return;
            float aside=lifts?Ease(1-(left-Rise)/1.5f):again?Ease(1-(Since(w)-lead)/1.5f):0; // How far its end is drawn to where the crane takes the bag, 0 to 1.
            float open=Math.Clamp(reach/HeronTrawl.Warp,0,1)*MathF.Min(1,share*1.3f); // It opens as it goes out.
            float spread=MathF.Max(t.Bag>0?.27f:.12f,open*ajar)*t.Half/HeronTrawl.HalfMouth;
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
                float bag=(.34f+.3f*MathF.Min(1,t.Bag/40f))*MathF.Sqrt(Math.Clamp(m/.5f+.05f,0,1)); // The cod end is round with fish.
                return MathF.Max(bag,m<1.8f?0:HeronTrawl.HalfMouth*MathF.Pow((m-1.8f)/(Tail-1.8f),.8f)*spread)*(lifts?.2f+.8f*Ease((m-Long)/1.5f):1); // It is drawn together at the neck of a bag.
            }
            float mouth_=MathF.Max(0,far-Tail-b),near=MathF.Min(Wide(Tail),.78f+.42f*mouth_),drawn=MathF.Max(Ease((b+3-far+Tail)/3),1-Ease((near-.6f)/2.6f)); // Metres from the sea at the stern to the middle of the headline, half the width there, and how far the headline is drawn out along the net, 0 to 1: at the boat, and as long as the net has not opened.
            float ends=far-Tail-Brail,tip=ends+Brail*Ease(ends/Brail); // Metres from the drum to the ends of the headline, below 0 while they are wound up, and to where the cloth starts. Once the ends are off the drum, that draws back to the middle of the headline, and the two halves of that stand out ahead of it.
            float Neck(float m)=>(.48f-.34f*aside)*MathF.Min(1,.25f+m*.5f)*(tip<0?1:Math.Clamp(.3f+(b-tip)*.6f,.3f,1)); // Half its width where it comes out of the water, which is where the bundle in the air has it.
            float Hump(float m,float wide)=>MathF.Min(.3f,wide*.55f)*(.35f+.65f*Ease((3.6f-m)/2)); // How far its back stands out of the water.
            // Over the roller and down to the sea it is one gathered bundle.
            bool sea=deep<=0;                    // It floats.
            line.Clear();
            float ring_=on+MathF.Max(0,tip);     // Metres of net up to the first ring of line.
            if(tip<b+.3f)
            {
                float dry=MathF.Min(far,b);      // Metres of net that are in the air.
                int pieces=Math.Max(2,(int)((dry-MathF.Max(0,tip))/.16f)); // The line has this many points after the first one.
                float wide_=.5f,tall_=.06f;      // Half its width and thickness where it starts.
                if(tip<0){top=Spool.Leave(line,roller,out ring_);(_,wide_,tall_,_)=line[line.Count-1];}
                // Counted in whole numbers, here and in Ringed. Unity's Mono reckons floats in double precision, so a length that grows by a step may never reach its end.
                float from=MathF.Max(0,tip);     // Metres from the drum to where it starts.
                for(int n=tip<0?1:0;n<=pieces;n++)
                {
                    float s=n==pieces?dry:from+(dry-from)*n/pieces,loose=Math.Clamp((s-a)/MathF.Max(.3f,b-a),0,1),clear=Math.Clamp(s/.7f,0,1); // loose: the share of the way from the roller to the sea. clear: 0 where it leaves the drum.
                    V p=Middle(s,out _,out _);
                    float wide=(.48f-.18f*MathF.Sin(MathF.PI*MathF.Min(1,loose*1.1f)))*MathF.Min(1,.25f+(far-s)*.5f),tall=.1f+.05f*MathF.Sin(MathF.PI*loose);
                    wide+=(MathF.Min(wide,.14f)-wide)*aside*loose; // The crane draws it together to the bag's neck.
                    if(tip>=0)wide*=MathF.Min(1,.3f+(s-tip)*.6f); // It starts narrow.
                    line.Add((p+V.UnitY*(.1f*MathF.Min(1,s/a)+(s>a && s<b?.05f*MathF.Sin(time*2.3f+s*3):0)),tip<0?wide_+(wide-wide_)*clear:wide,tip<0?tall_+(tall-tall_)*clear:tall,V.UnitX));
                }
                if(line.Count>1 && dry-from>.05f)Lace(99,false);else line.Clear();
            }
            // In the water it opens. Where it is narrow, near the boat and at the cod end, it is the same gathered netting as in the air. Where it is wide, only its middle seam, its two edges and its headline are gathered, with open meshes between them.
            {
                float from=MathF.Max(b,tip);     // Metres from the drum to where the cloth starts.
                int dry_=line.Count;             // Points of line that are in the air.
                int pieces=far-cod>from+.3f?(int)((far-cod-from)/.17f):0; // As short as in the air, or the twine would cut through the folds that it winds round.
                for(int n=line.Count==0?0:1;pieces>0 && n<=pieces;n++)
                {
                    float s=from+(far-cod-from)*n/pieces,m=far-s; // Metres from the drum and from the cod end.
                    V p=Middle(s,out V side,out float most);if(sea)p=afloat(p);
                    float wide=MathF.Min(Wide(MathF.Min(m,Tail)),most),full=1-Ease((wide-.6f)/1.1f),hump=Hump(m,wide); // full: 1 where all of it is gathered, 0 where that is only the seam.
                    wide=(wide*full+.11f*(1-full))*MathF.Min(1,.3f+(s-from)*.8f+Math.Clamp((b+.5f-from)*3,0,1));
                    float tall=MathF.Max(.05f,hump*full*.7f),join=Math.Clamp((s-b)/.9f,0,1); // join: 0 where it comes out of the air.
                    line.Add((p+V.UnitY*(hump-tall*(1-.5f*(1-join))+.01f),Neck(m)*(1-join)+wide*.92f*join,.1f*(1-join)+tall*join,side)); // The meshes lie over it.
                }
                if(line.Count>1)Gather(line,ring_,Folds,Twine,dry_+1); // In the water the meshes below take the place of the twine.
            }
            float clear_=Ease((tip-b)/.3f);      // 1 once all of it is in the water.
            const float every=.34f;              // Metres from one row of knots to the next.
            int rows=(int)((Tail+Brail*drawn-cod)/every);
            for(int k=0;k<2;k++)rims[k].Clear();
            for(int n=0;n<=rows;n++)
            {
                float m=cod+n*every,s=far-m;         // Metres from the cod end, and from the drum.
                if(s<0)break;                    // The rest is still wound up.
                if(n>0 && s<b && s>b-every){s=b;m=far-b;} // The last row in the water is where the bundle comes out of it.
                bool air=s<b;                    // It is in the bundle.
                V mid=Middle(s,out V side,out float most);
                float wide=MathF.Min(Wide(MathF.Min(m,Tail)),most),cut=(m-Tail)/MathF.Max(1e-4f,Brail*drawn),join=clear_+(1-clear_)*Math.Clamp((s-b)/.9f,0,1); // cut: the headline crosses this row so far from the middle, 0 to 1.
                wide=Neck(m)*.8f*(1-join)+wide*join; // join: 0 where it comes out of the water. There its edges meet the ropes of the bundle.
                var row=front;
                V port=mid-side*wide,right=mid+side*wide;
                V half1=(port+mid)/2,half2=(mid+right)/2; // Halfway to each edge. The five places each ride on the waves.
                if(sea && !air){mid=afloat(mid);port=afloat(port);right=afloat(right);half1=afloat(half1);half2=afloat(half2);}
                float hump=Hump(m,wide),full=1-Ease((wide-.6f)/1.1f),rim=MathF.Max(.13f*Ease((wide-.5f)/1.2f),.17f*Ease(cut*3)); // full: as above. rim: half the width of the gathered edges, which are thicker ahead of the headline's middle.
                for(int k=0;k<=cells;k++)
                {
                    float u=2f*k/cells-1;        // -1 at the port edge, 1 at the starboard one.
                    row[k]=(MathF.Abs(u)<.5f?V.Lerp(mid,u<0?half1:half2,MathF.Abs(u)*2):V.Lerp(u<0?half1:half2,u<0?port:right,MathF.Abs(u)*2-1))+V.UnitY*(.03f+hump*((1-u*u)*(1-full)+MathF.Sqrt(1-u*u+1e-6f)*full)+.02f*MathF.Sin(time*2.1f+m*1.7f+k*2.3f));
                }
                if(n>0 && !air)for(int k=0;k<cells;k++)
                {
                    if(MathF.Min(MathF.Abs(2f*k/cells-1),MathF.Abs(2f*(k+1)/cells-1))<cut-.01f)continue; // Ahead of the headline.
                    const float thick=.011f;     // Twine, drawn thicker than life so that it shows from the deck.
                    Line(Twine,back[k],row[k+1],thick);Line(Twine,back[k+1],row[k],thick);
                }
                if(!air && rim>.01f)for(int k=0;k<2;k++)rims[k].Add((row[k*cells],rim,.05f,side));
                if(n>0 && !air)for(int k=0;k<2;k++)Line(Rope,back[k*cells]+V.UnitY*.06f,row[k*cells]+V.UnitY*.06f,.013f); // The edges are laced to a rope.
                if(n==0 && s>0 && !lifts)Corks.Add((mid+V.UnitY*(hump+.1f),Buoy)); // The float on the cod end.
                front=back;back=row;
            }
            for(int k=0;k<2;k++)if(rims[k].Count>1)Gather(rims[k],k*3,Folds,null);
            // The headline with its floats, and from its ends the two ropes back to the boat. At sea it stretches from edge to edge. Towards the boat it is drawn out along the net.
            {
                float s_=far-Tail;               // Metres from the drum to its middle.
                V Float(float u,out bool wound)  // A place on it. u: -1 at the port end, 1 at the starboard one. wound: it lies on the drum.
                {
                    float s=s_-Brail*MathF.Abs(u)*drawn;wound=s<=0;
                    if(wound)return trawl.Edge(trawl.Angle(trawl.Full-Tail-Brail*MathF.Abs(u)),u*.8f,Spool.Turned);
                    V p=Middle(s,out V side,out float most)+side*(u*MathF.Min(Wide(Tail),most)*(1-.25f*drawn*(1-Ease((s-b)/1.5f))));
                    if(s>b && sea)p=afloat(p);
                    return p+V.UnitY*(.07f+.1f*MathF.Min(1,s/a)*drawn);
                }
                line.Clear();
                for(int k=0;k<=16;k++)           // It is gathered too, and its floats lie on that.
                {
                    V p=Float(k/8f-1,out bool wound);if(!wound)line.Add((p-V.UnitY*.07f,.02f+.08f*Ease(ends),.05f,dir)); // It swells as it comes off the drum.
                }
                if(line.Count>1 && ends>0)Gather(line,0,Folds,null);
                V last_=default;bool was_=true;  // The float before, and that it was on the drum.
                for(int k=0;k<=8;k++)
                {
                    V p=Float(k/4f-1,out bool wound);
                    if(!wound)Corks.Add((p,.24f));
                    if(k>0 && !(wound && was_))Line(Rope,last_,p,.022f);
                    last_=p;was_=wound;
                }
                for(int side_=-1;side_<=1;side_+=2)
                {
                    V edge=Float(side_,out bool wound),rail=roller+V.UnitX*(.6f*side_)+V.UnitY*.03f,coil=trawl.Edge(Spool.Coiled,side_*.8f,Spool.Turned);
                    if(wound)continue;
                    if(s_-Brail*drawn>a){Line(Rope,edge,rail,.018f);Line(Rope,rail,coil,.018f);}
                    else Line(Rope,edge,coil,.018f);
                }
            }
            if(lifts)for(int i=0;i<links;i++)
            {
                V p=Middle(far-Long+Long*i/(links-1),out _,out _);if(sea)p=afloat(p);
                trail[i]=p-V.UnitY*(Fat*.4f*Ease(i/4f)); // A little more than half of the fish is under water, and its neck is on top.
            }
            float foot=MathF.Min(far,b),head=MathF.Max(a,tip); // The netting hangs in the air from here to there, metres from the drum. Ahead of it there are only the two ropes.
            if(w.NetPhase==3 && foot>head+.1f)Drip(u=>Middle(foot+(head-foot)*u,out _,out _),.4f-.26f*aside,afloat);
            float where=far-MathF.Min(5,5*open+1.6f); // The fish are in the belly, and in the cod end once it comes near.
            if(where>b+.8f){Shoal=Middle(where,out _,out float most2);Room=MathF.Max(.8f,MathF.Min(Wide(far-where),most2));}
        }

        // ---- The ring net on the port side. ----
        void Ringed(HeronWatch w,Func<V,V> afloat,bool catching,float dt)
        {
            if(w.NetPhase==0 || shed)return;     // Lift draws it from the bag to the drum.
            float end=catching?RingRise-.5f:2.3f; // As in Towed. Then the last of it leaves the water.
            float share=w.NetPhase==3?Math.Clamp((left-end)/(HeronWatch.RingHaul-end),0,1):Math.Clamp((Since(w)-lead)/(HeronWatch.RingShoot-lead),0,1);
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
            V down=Spool.End;                    // Where it meets the drum.
            b=mile[mile.Count-1]+(off-down).Length();
            float tail=w.NetPhase==3?catching?left<=RingRise && was?Math.Clamp((Hook.Y-side.Y)/(up.Y-side.Y),0,1)*a:0:Math.Clamp((end-left)/2.2f,0,1)*(b+Long):Math.Clamp(1-Since(w)/lead,0,1)*(lead>run_?b:b+Long); // Metres from the water to the end of it: on its way out from the drum, or in again, or as far as the neck of the bag.
            Reel(Held+whole-MathF.PI*r+tail-b,Crane.Hub,dt);down=Spool.End; // What is out of the water and not on its way there lies on the drum.
            var (_,wide_,tall_,_)=seine.Ring(Spool.Coiled,0); // Half its width and thickness there.
            V rise=V.Normalize(new V(0,down.Y-hub.Y,down.Z-hub.Z)); // Straight out of the drum there.
            for(int n=1;n<=8;n++){float u=n/8f;Road(V.Lerp(off,down,u)-V.UnitY*(.14f*4*u*(1-u)+.03f*MathF.Sin(time*2.1f+u*7)*u*(1-u)*4));}
            b=mile[mile.Count-1];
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
                if(s>=b)return seine.Edge(seine.Angle(Held+whole-m),aft*.8f,Spool.Turned);
                float wide=Half(s);              // The two halves hang side by side, each on its side of the bundle.
                return Way(s)+Spread(s)*(aft*wide*.8f*MathF.Min(1,s))+(s>a?V.Lerp(V.UnitY,rise,(s-a)/(b-a))*(.1f-.04f*(s-a)/(b-a)):V.UnitX*-.1f);
            }
            // Half the width of the bundle. It is pinched in the sheave, spreads in the water, and lies wide on the drum.
            float Half(float s)=>.2f+.4f*MathF.Exp(-s*1.6f)-.06f*MathF.Exp(-(s-a)*(s-a)*4)+(wide_-.2f)*MathF.Exp(-MathF.Max(0,b-s)*1.8f);
            float run=whole-MathF.PI*r+tail;     // Metres of each half that are out of the water.
            if(!was || catching && w.NetPhase==3 && left>RingRise)Crane.Feed(run); // Until the crane lifts the bag.
            // In the air both halves hang in one thick bundle, up over the block and down to the drum.
            if(b-tail>.3f)
            {
                Spool.Leave(line,Crane.Hub,out float ring_); // Metres of net up to the first ring of line.
                int pieces=Math.Max(2,(int)((b-tail)/.17f)); // Pieces of it in the air.
                for(int n=1;n<=pieces;n++)
                {
                    float s=b+(tail-b)*n/pieces,wide=Half(s)*(tail>0?MathF.Min(1,.2f+(s-tail)*1.5f):1); // Its end is narrow.
                    line.Add((Way(s),wide,.15f-.05f*MathF.Exp(-(s-a)*(s-a)*6)+(tall_-.15f)*MathF.Exp(-(b-s)*2.4f),Spread(s)));
                }
                Gather(line,ring_,Folds,Twine);
            }
            if(w.NetPhase==3 && tail<a*.8f)Drip(u=>Way(MathF.Max(0,tail)+(a*.85f-MathF.Max(0,tail))*u),.18f,afloat);
            // The bag with the fish comes up inside the ring as that closes, and lies there from the corner of the boat outward.
            Afloat=catching && w.NetPhase==3 && left>RingRise && r<2.2f;
            // It lies past the last small ring, so that its fish are seen on top of the water and not under it.
            for(int i=0;Afloat && i<links;i++)trail[i]=afloat(side-V.UnitX*(Long*i/(links-1)))-V.UnitY*(Fat*.4f*Ease(i/4f)+1.8f*Ease((r-.7f)/1.5f));
            V q=default;bool begun=false;        // The end of the last piece, where the next one starts, and whether that was worked out.
            for(int i=0;i<floats;i++)
            {
                float d=-whole+i*gap,e=d+gap,wet=MathF.PI*r-tail,out_=MathF.Min(MathF.Abs(d),MathF.Abs(e))-wet; // The two ends of this piece, how far from the far side the net is in the water, and how far the first end is from that.
                V p=begun?q:At(d);q=At(e);begun=true;
                Corks.Add((p,.2f));if(out_<b)Line(Rope,p,q,.016f); // The coils have their own rope.
                if(MathF.Max(MathF.Abs(d),MathF.Abs(e))>wet)continue; // Its netting is in the bundle, or on its way there.
                // Netting hangs down from it.
                const float fall=1.5f;           // It can be seen that far down.
                V P(V x)=>x+new V(middle.X-x.X,0,middle.Z-x.Z)*MathF.Min(.5f,.5f/MathF.Max(.3f,r))-V.UnitY*fall;
                V p1=P(p),q1=P(q);
                Line(Rope,p1,q1,.014f);          // Its lower edge.
                for(int k=0;k<4;k++)for(int j=0;j<5;j++)
                {
                    float u=k/4f,v=(k+1)/4f,g=j/5f,h=(j+1)/5f;
                    V p00=V.Lerp(V.Lerp(p,q,u),V.Lerp(p1,q1,u),g),p11=V.Lerp(V.Lerp(p,q,v),V.Lerp(p1,q1,v),h);
                    V p01=V.Lerp(V.Lerp(p,q,u),V.Lerp(p1,q1,u),h),p10=V.Lerp(V.Lerp(p,q,v),V.Lerp(p1,q1,v),g);
                    Line(Twine,p00,p11,.009f);Line(Twine,p01,p10,.009f);
                }
            }
            // Along the corks the netting is gathered, as it is everywhere on deck. It floats on the inside of the ring, and the smaller the ring, the more of it bunches up there.
            line.Clear();
            float band=MathF.Min(.2f+.4f*MathF.Exp(-r/2.5f),.1f+r*.4f); // Half the width of that.
            float span=MathF.Min(whole,MathF.PI*r-tail); // Metres of each half that are in the water. The rest is in the bundle.
            int parts=(int)(2*span/(gap*.5f))+2; // Pieces of the band.
            for(int i=0;i<=parts && span>.1f;i++)
            {
                float d=-span+2*span*i/parts;
                V p=At(d),into=new V(middle.X-p.X,0,middle.Z-p.Z); // A place on the cork line, and the level way from there into the ring.
                float wide=band*(1+.25f*MathF.Sin(d*1.7f)),far=into.Length(); // It is not as wide everywhere.
                into=far<.05f?V.UnitX:into/far;
                float tall=.07f+.1f*band;        // Half its thickness.
                V slope=V.Normalize(into-V.UnitY*.12f),mid=p+into*wide-V.UnitY*.05f; // It slopes down into the ring. mid: its middle, which stands higher the more of it there is.
                mid.Y+=.07f*band;line.Add((mid,wide*.95f,tall,slope));
                // Meshes lie over it, as on the trawl.
                const int across=5;              // Meshes from its outer edge to its inner one.
                var row=front;
                for(int k=0;k<=across;k++){float u=2f*k/across-1;row[k]=mid+slope*(wide*u)+V.UnitY*(tall*MathF.Sqrt(1-u*u+1e-6f)+.015f);} // u: -1 at the outer edge, 1 at the inner one.
                if(i>0)for(int k=0;k<across;k++){Line(Twine,back[k],row[k+1],.01f);Line(Twine,back[k+1],row[k],.01f);}
                front=back;back=row;
            }
            if(line.Count>1)Gather(line,whole-span,Folds,null);
            for(int i=1;i<road.Count && mile[i]<=b;i++)if(mile[i-1]>=tail)Line(Rope,road[i-1],road[i],.018f); // The purse line, which also holds the ring while it lies there.
        }
        readonly List<(V At,float Wide,float Tall,V Flat)>[] rims={new List<(V,float,float,V)>(),new List<(V,float,float,V)>()}; // The two gathered edges of the trawl, as in line.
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
