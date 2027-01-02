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

        public const float Rise=4,RingRise=2.2f; // Seconds before the end of a haul when the bag leaves the water, for the trawl and for the ring net.
        public const float Tail=11;              // Length of the trawl behind its headline.
        public static readonly V Hang=new V(HeronTrawl.Pour.X,1.95f,HeronTrawl.Pour.Y); // Middle of the full bag where it hangs to be untied.
        public static readonly V[] Hoists={new V(-2.95f,3.35f,1.85f),new V(3.15f,4.1f,1.16f)}; // The port power block and the starboard post, which both lift the bag.
        static readonly V hub=new V(-2.07f,1.15f,1.07f),roller=new V(-2.05f,1,-.03f); // Middle of the net drum, and top of the roller on the transom behind it.
        const float drum=.8f,core=.66f;          // Radius of the drum with all its net, and how much smaller it is with the net out, as a share.
        const float half=.95f;                   // Half the length of the bag.
        const float Ring=HeronShip.RingRadius,near=-4; // The ring net's nearest edge lies here, metres to starboard.
        const float leave=1.7f;                  // Seconds that the empty bag takes back to the drum.

        // ---- What the last Step worked out. ----
        public float Wound {get;private set;}=1; // Size of the net on the drum, 1 with all of it.
        public bool Bag {get;private set;}       // The bag is in sight: on its way up, hanging, or going back empty.
        public V BagAt {get;private set;}        // Its middle.
        public Q BagTurn {get;private set;}=Q.Identity; // 0 while it hangs straight down.
        public float Girth {get;private set;}    // How thick it is, 1 for a good haul.
        public float Stretch {get;private set;}=1; // How long it is, 1 as the model.
        public bool Tied {get;private set;}      // The rope at its lower end still holds.
        public float Wet {get;private set;}=99;  // Seconds since it broke the surface.
        public V Broke {get;private set;}        // And where that was.
        public V Shoal {get;private set;}        // Middle of the fish that are still in the water.
        public float Room {get;private set;}     // Half the width of the net there. 0 when nothing of it is in the water.

        float load;                              // Smoothed number of fish in the bag.
        float time;                              // Seconds since the start, for everything that trembles.
        float gone=99;                           // Seconds since the last fish fell out of it, 99 before any did.
        float burst=99;                          // Seconds since it was untied.
        bool ring;                               // It is or was the ring net's bag.
        V sway,swing,path,pace;                  // How far it has swung from under its ropes and how fast, and where its ropes were in the last frame and how fast they moved.
        float left;                              // Seconds left of the haul or the shooting, smoothed, because the winch only moves 50 times a second and a guest's is put right by packets.
        int phase;                               // HeronWatch.NetPhase in the last frame.
        const int cells=6;                       // Diamonds across the trawl.
        V[] front=new V[cells+1],back=new V[cells+1]; // The row of knots that is being placed, and the one before it.
        bool was,hung;                           // There was a bag in the last frame, and it hung over the deck.

        /// <summary>One frame. mouth: middle of the trawl's headline, model metres. afloat: gives the place on the drawn sea straight above or below a point. dt: seconds since the last one.</summary>
        public void Step(HeronWatch w,V mouth,Func<V,V> afloat,float dt)
        {
            var t=w.Trawl;
            Twine.Clear();Rope.Clear();Drops.Clear();Corks.Clear();Room=0;Wound=1;
            time+=dt;Wet+=dt;gone+=dt;burst+=dt;
            if(phase!=w.NetPhase)left=w.NetTime;
            phase=w.NetPhase;left+=(w.NetTime-left)*(1-MathF.Exp(-18*dt));
            if(t.Dredging){Bag=was=hung=false;gone=99;return;}
            bool bait=t.Within.Count>0 && t.Within[0].Kind==(MarketFish)(byte)PoleRig.Nehu; // It goes into the tank, not on deck.
            bool catching=t.Bag>0 && !bait;      // A bag will come aboard.
            if(t.On)Towed(w,mouth,afloat,catching);
            else Ringed(w,afloat,catching);
            Lift(w,afloat,catching,dt);
        }

        // ---- The bag. ----
        void Lift(HeronWatch w,Func<V,V> afloat,bool catching,float dt)
        {
            var t=w.Trawl;
            float start=t.On?Rise:RingRise;
            bool coming=w.NetPhase==3 && left<=start && catching,hangs=t.Landed || t.Open;
            if(coming || hangs)ring=!t.On;
            if(coming)gone=99;
            else if(hung && !hangs && t.Bag==0)gone=0; // The last fish has just left it.
            hung=hangs;
            bool leaving=!coming && !hangs && gone<leave;
            Bag=coming || hangs || leaving;
            if(!Bag){was=false;load=0;return;}
            // Where its ropes hold it.
            V to=Hang;
            if(coming)
            {
                float u=Ease(1-left/start);
                V from=afloat(ring?new V(-4.3f,0,3):new V(-1.5f,0,-1.9f))-V.UnitY*1.3f;
                // The trawl's comes over the transom between the drum and the post of the life ring, the ring net's over the port side behind the canopy.
                to=ring?Curve(from,new V(-4.9f,4.9f,3),new V(-1.2f,4.9f,2.9f),Hang,u):Curve(from,new V(-1.2f,4.4f,-2.6f),new V(.2f,4.7f,.5f),Hang,u);
            }
            else if(leaving)
            {
                float u=Ease(gone/leave);
                to=Curve(Hang,Hang+new V(-.3f,1.3f,0),new V(-1.9f,3.6f,1.2f),hub+V.UnitY*(drum+.1f),u); // Over the controls and onto the drum.
            }
            if(!was){path=to;pace=sway=swing=V.Zero;load=t.Bag;burst=99;}
            load+=(t.Bag-load)*(1-MathF.Exp(-8*dt));
            if(t.Open && Tied)burst=0;
            Tied=!t.Open && !leaving;
            // It swings under its ropes: with the boat, and because they pull it along.
            const float wire=2.1f,calm=.55f;     // Length of the pendulum, and how fast it comes to rest, a share each second.
            if(dt>0)
            {
                V move=(to-path)*(1-MathF.Exp(-25*dt)); // Of its ropes in this frame.
                V now=move.Length()>.3f?pace:V.Lerp(pace,move/dt,1-MathF.Exp(-12*dt)),push=now-pace; // A jump after a lost packet is no pull.
                path+=move;pace=now;
                const float deg=.017453293f;
                for(float rest=MathF.Min(dt,.1f);rest>1e-5f;rest-=.02f) // A slow frame must not throw it about.
                {
                    float step=MathF.Min(rest,.02f);
                    swing+=((new V(-MathF.Sin(w.Roll*deg),0,MathF.Sin(w.Pitch*deg))*wire-sway)*(9.81f/wire)-swing*calm)*step;
                    sway+=swing*step;
                }
                swing-=new V(push.X,0,push.Z)*.45f;
                float far=sway.Length();if(far>.7f){sway*=.7f/far;swing*=.5f;}
            }
            float full=MathF.Pow(Math.Clamp(load/45,0,1.6f),1/3f); // A haul of 45 fills it well.
            Girth=.3f+.72f*full;
            // It jerks when the knot goes and while the fish rush out, and then hangs long and thin.
            float jerk=MathF.Exp(-burst*2.4f)*MathF.Sin(burst*17)*.14f,shake=t.Open?MathF.Min(1,load/12):0;
            Stretch=1.28f-.28f*MathF.Min(1,full)+jerk;
            Girth+=(MathF.Sin(time*23)*.02f+MathF.Sin(time*37)*.015f)*shake-.3f*jerk;
            BagAt=path+sway+V.UnitY*(.08f*jerk+.02f*shake*MathF.Sin(time*29)+half*(Stretch-1)*-.5f);
            BagTurn=Q.CreateFromYawPitchRoll(.12f*MathF.Sin(time*.7f),-sway.Z/wire,sway.X/wire); // It leans the way that it has swung.
            if(leaving)Girth*=1-.5f*gone/leave;
            V top=BagAt+V.Transform(V.UnitY*(half*Stretch),BagTurn),low=BagAt-V.Transform(V.UnitY*(half*Stretch),BagTurn); // Its upper and lower end.
            float sea=afloat(low).Y;
            if(coming && top.Y<afloat(top).Y)Wet=99;
            else if(coming && Wet>90){Wet=0;Broke=afloat(top);}
            foreach(var hoist in Hoists)if(hoist.X>0?top.Y>1.4f:!leaving)Line(Rope,hoist,top,.018f);
            Neck(V.Lerp(ring?Hoists[0]:hub+V.UnitY*(drum*Wound),hub+V.UnitY*(drum*Wound),leaving?Ease(gone*2):0),top,Girth);
            // The sea runs out of it: a lot at first, drops at the end.
            const float dry=9;                   // Seconds until it stops dripping.
            int many=Wet<dry?(int)(26*(1-Wet/dry)*(1-Wet/dry))+3:0;
            for(int i=0;i<many;i++)
            {
                float every=.5f+.3f*Any(i,1),age=(time+i*.37f)%every,a=i*2.4f+MathF.Floor((time+i*.37f)/every)*1.7f; // Time between two of these drops, seconds since this one fell, and where round the bag.
                float r=.42f*Girth*MathF.Sqrt(Any(i,2)),fell=4.905f*age*age;
                var at=low+new V(MathF.Cos(a)*r,.25f*Any(i,3)-fell,MathF.Sin(a)*r);
                float floor=at.Z<0 || at.X<-3.1f?sea:0,tall=MathF.Min(.03f+.5f*age,at.Y-floor); // It ends on the deck or on the sea.
                if(tall>0)Line(Drops,at,at-V.UnitY*tall,.006f);
            }
            was=true;
        }
        // The slack net between the drum or the block and the top of the bag.
        void Neck(V from,V to,float girth)
        {
            const int bits=9,round=5;            // Pieces along it, and strands round it.
            V way=to-from;
            if(way.Length()<.3f)return;
            V side=V.Normalize(V.Cross(way,V.UnitY)+V.UnitX*1e-3f),up=V.Normalize(V.Cross(side,way));
            V Knot(int n,int k)
            {
                float u=n/(float)bits,wide=.11f+.06f*MathF.Sin(u*11)+.25f*girth*u*u*u,a=(k+.5f*(n&1))*(2*MathF.PI)/round;
                return from+way*u-V.UnitY*(.55f*MathF.Min(1,way.Length()/4)*4*u*(1-u))+(side*MathF.Cos(a)+up*MathF.Sin(a))*wide;
            }
            for(int n=0;n<bits;n++)for(int k=0;k<round;k++)
            {
                Line(Twine,Knot(n,k),Knot(n+1,k),.012f);Line(Twine,Knot(n,k),Knot(n+1,(n&1)==0?k+round-1:k+1),.012f);
            }
        }

        // ---- The trawl and the shrimp net astern. ----
        void Towed(HeronWatch w,V mouth,Func<V,V> afloat,bool catching)
        {
            var t=w.Trawl;
            if(w.NetPhase==0)return;
            float end=catching?Rise:.15f;        // Seconds left when all of it is in. With a catch the bag goes on alone.
            float share=w.NetPhase==1?1-left/HeronTrawl.ShootSeconds:w.NetPhase==3?Math.Clamp((left-end)/(HeronTrawl.HaulSeconds-end),0,1):1; // Share of net and ropes that is out.
            V entry=afloat(new V(roller.X+.1f,0,-1.7f)),flat=mouth-entry; // Where it goes into the water.
            flat.Y=0;
            float reach=flat.Length();           // From there to the mouth, metres.
            V dir=reach<.5f || flat.Z>0?-V.UnitZ:flat/reach,top=hub+new V(0,drum*(1+(core-1)*share),-.25f); // The way it trails, and the top of the drum.
            if(reach<.5f || flat.Z>0)reach=MathF.Min(reach,.5f);
            float a=(roller-top).Length(),b=a+(entry-roller).Length(),all=b+reach+Tail; // Metres of net from the drum to the roller, to the sea, and to its far end.
            float far=all*share;                 // The cod end is this far from the drum.
            if(share<=0)return;
            Wound=1+(core-1)*MathF.Min(1,far/(b+Tail)); // The long ropes at the end take no room on the drum.
            float open=Math.Clamp(reach/HeronTrawl.Warp,0,1)*MathF.Min(1,share*1.3f); // It opens as it goes out.
            float spread=MathF.Max(t.Bag>0?.27f:.12f,open*(t.Shut?.5f:1))*t.Half/HeronTrawl.HalfMouth;
            V across=V.Normalize(V.Cross(V.UnitY,-dir)),over=V.UnitX; // To starboard, out there and at the transom.
            float deep=t.Shrimping?t.Deep:0;
            // Middle of the net s metres from the drum. wet: the share of the way down to the depth it works at.
            V Middle(float s,out V side,out float most)
            {
                if(s<a){side=over;most=.78f;return V.Lerp(top,roller,s/a);}
                if(s<b){float u=(s-a)/(b-a);side=over;most=.78f;var p=V.Lerp(roller,entry,u);p.Y+=.35f*4*u*(1-u)*.5f;return p;}
                float out_=s-b;side=V.Normalize(V.Lerp(over,across,MathF.Min(1,out_/4)));most=.78f+.42f*out_;
                return entry+dir*out_-V.UnitY*(deep*Math.Clamp(out_/MathF.Max(3,reach),0,1));
            }
            // Half the width of the net m metres from its cod end.
            float Wide(float m)
            {
                float bag=(.34f+.3f*MathF.Min(1,t.Bag/40f))*MathF.Sqrt(MathF.Min(1,m/.5f+.05f)); // The cod end is round with fish.
                return MathF.Max(bag,m<1.8f?0:HeronTrawl.HalfMouth*MathF.Pow((m-1.8f)/(Tail-1.8f),.8f)*spread);
            }
            const float every=.5f;               // Metres from one row of knots to the next.
            int rows=(int)(Tail/every);
            for(int n=0;n<=rows;n++)
            {
                float m=n*every,s=far-m;         // Metres from the cod end, and from the drum.
                if(s<0)break;                    // The rest is still wound up.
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
                if(n>0)for(int k=0;k<cells;k++)
                {
                    float thick=m<3?.016f:.012f; // Twine, drawn thicker than life so that it shows from the deck.
                    Line(Twine,back[k],row[k+1],thick);Line(Twine,back[k+1],row[k],thick);
                }
                if(n>0){Line(Rope,back[0],row[0],.014f);Line(Rope,back[cells],row[cells],.014f);} // The edges are laced to a rope.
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
            float end=catching?RingRise-.5f:.15f; // As in Towed.
            float share=w.NetPhase==1?1-left/4:w.NetPhase==3?Math.Clamp((left-end)/(6-end),0,1):1;
            Wound=1+(core-1)*share;
            float r=Ring*share;                  // The ring is as large as the net that is out.
            V middle=new V(near-r,0,2),block=Hoists[0]+new V(0,.28f,0),top=hub+new V(0,drum*Wound,.1f),side=afloat(new V(near,0,2));
            Shoal=new V(near-MathF.Max(r,.8f),0,2);Room=r;
            float a=(block-side).Length(),b=a+(top-block).Length(); // Metres from the water to the block, and to the drum.
            // A place on the cork line. d: metres of net from the far side of the ring, below 0 for its aft half.
            V At(float d)
            {
                float m=MathF.Abs(d),s=m-MathF.PI*r,aft=d<0?-1:1; // s: metres that it is out of the water already.
                if(s<=0){float turn=r<.01f?0:m/r;return afloat(middle+new V(-MathF.Cos(turn),0,aft*MathF.Sin(turn))*r)+V.UnitY*.04f;}
                float apart=.2f*aft*MathF.Min(1,s);  // The two halves hang side by side.
                if(s<a){float u=s/a;return V.Lerp(side,block,u)+new V(-.35f*4*u*(1-u)*.6f,0,apart+.05f*MathF.Sin(time*3+u*5)*u*(1-u)*4);}
                return V.Lerp(block,top,MathF.Min(1,(s-a)/(b-a)))+V.UnitX*apart;
            }
            const int floats=44;                 // Corks on the line, and pieces of netting between them.
            float whole=MathF.PI*Ring,gap=2*whole/floats; // Half the length of the net, and metres from one cork to the next.
            V q=default;bool known=false;        // The end of the last piece, where the next one starts, and whether that was worked out.
            for(int i=0;i<floats;i++)
            {
                float d=-whole+i*gap,e=d+gap,out_=MathF.Min(MathF.Abs(d),MathF.Abs(e))-MathF.PI*r; // The two ends of this piece, and how far its first one is from the water.
                if(out_>b){known=false;continue;} // On the drum.
                V p=known?q:At(d);q=At(e);known=true;
                Line(Rope,p,q,.02f);Corks.Add((p,.2f));
                // Netting hangs down from it. In the air the two halves and their netting hang in one bundle.
                bool air=out_>0;
                float fall=air?.55f:.5f;
                V P(V x){V inward=air?new V(.16f,0,0):new V(middle.X-x.X,0,middle.Z-x.Z)*(.3f/MathF.Max(.3f,r));return x+inward-V.UnitY*fall*(out_>a?.25f:1);}
                V p1=P(p),q1=P(q);
                for(int k=0;k<3;k++)for(int j=0;j<2;j++)
                {
                    float u=k/3f,v=(k+1)/3f,g=j/2f,h=(j+1)/2f;
                    V p00=V.Lerp(V.Lerp(p,q,u),V.Lerp(p1,q1,u),g),p11=V.Lerp(V.Lerp(p,q,v),V.Lerp(p1,q1,v),h);
                    V p01=V.Lerp(V.Lerp(p,q,u),V.Lerp(p1,q1,u),h),p10=V.Lerp(V.Lerp(p,q,v),V.Lerp(p1,q1,v),g);
                    Line(Twine,p00,p11,.01f);Line(Twine,p01,p10,.01f);
                }
            }
            Line(Rope,side,block,.018f);Line(Rope,block,top,.018f); // The purse line, which also holds the ring while it lies there.
        }

        static void Line(List<Strand> to,V a,V b,float radius)=>to.Add(new Strand{A=a,B=b,Radius=radius});
        static float Ease(float u){u=Math.Clamp(u,0,1);return u*u*(3-2*u);} // Starts and stops gently.
        static V Curve(V a,V b,V c,V d,float u){float v=1-u;return a*(v*v*v)+b*(3*v*v*u)+c*(3*v*u*u)+d*(u*u*u);}
        static float Any(int n,int k){float a=MathF.Sin(n*12.9898f+k*78.233f+1)*43758.5453f;return a-MathF.Floor(a);} // The same number from 0 to 1 every time. k: which of n's numbers.
    }
}
