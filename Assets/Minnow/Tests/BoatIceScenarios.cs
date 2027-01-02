using System;
using System.Collections.Generic;
using System.Linq;
using Minnow.Icing;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void EveryBoat(Action test){test();OnHeron(test);OnNorthbound(test);}
        // A crew of one aboard with ice fitted. f: a level hull in open water, away from the pier.
        static Watch IcyTrip(out Frame f)
        {
            f=NavHull(IceStrait.P(1560,780));
            var w=new Watch();w.Join(1);w.FitIce(true);
            return w;
        }
        // Every spot on deck a person can walk to from the tool rack.
        static List<V> Footing()
        {
            const float cell=.1f; // Grid spacing, metres.
            V At(int x,int z)=>BoatIce.Rack+new V(x*cell,0,z*cell);
            var seen=new HashSet<(int,int)>{(0,0)};var open=new Queue<(int,int)>(seen);var spots=new List<V>();
            while(open.Count>0)
            {
                var (x,z)=open.Dequeue();V p=At(x,z);
                if(!Deck.Supported(p) || Deck.Blocked(p,1.78f,0) || MathF.Abs(Deck.Floor(p))>.01f)continue; // Main deck only. Unity rounds its height to 0.00000006.
                spots.Add(p);
                foreach(var (dx,dz) in new[]{(1,0),(-1,0),(0,1),(0,-1)})if(seen.Add((x+dx,z+dz)))open.Enqueue((x+dx,z+dz));
            }
            return spots;
        }
        static float YawTo(V from,double s,double f)=>MathF.Atan2((float)s-from.X,(float)f-from.Z)*57.29578f;

        static void BoatIceDeck()=>EveryBoat(()=>
        {
            var spots=Footing();
            Check(spots.Count>100 && Deck.Nearby(BoatIce.Rack,Mode.Deck,0)==Fixture.None,"Tool rack is blocked or shares a prompt");
            var plan=BoatIce.Plan;
            for(int i=0;i<plan.Patches.Length;i++)
            {
                var p=plan.Patches[i];
                Check(spots.Exists(v=>BoatIce.InReach(v,YawTo(v,p.S,p.F),i)),"Nobody can reach "+p.Id);
                var ice=new IceField(plan);ice.Place(i,plan.Bite);
                Check(ice.Strike(i)==Icing.Hit.Broke && ice.Attached[i]==0,"Strike "+p.Id);
                for(int t=0;t<400;t++)ice.Step(0,0);
                if(Math.Abs(p.S)>=plan.Half(p.F)){Check(ice.Removed[i]==plan.Bite,p.Id+" should fall outboard");continue;}
                // Ice from above lies on deck until someone pushes it over one side or the other.
                var heap=Array.Find(ice.Loose,c=>c.Grams>0);
                Check(ice.Removed[i]==0 && heap.Grams==plan.Bite && spots.Exists(v=>V.Distance(v,new V((float)heap.S,0,(float)heap.F))<.6f),p.Id+" lands out of reach");
                bool cleared=false;
                foreach(int side in new[]{-1,1})
                {
                    V at=new V((float)heap.S-side*1.05f,0,(float)heap.F);
                    if(!spots.Exists(v=>V.Distance(v,at)<.12f))continue;
                    var w=IcyTrip(out var f);w.Ice.Loose[0]=heap;
                    w.Crew[0].Pos=at;w.IceHands[0]=new IceHand{Has=true,Tool=Tool.Pusher,Down=true};
                    var input=new Command[6];
                    for(int t=1;t<=250;t++){input[0]=new Command{Seq=t,Z=1,Yaw=side*90};w.Tick(input,f,f,sea);}
                    cleared|=w.Ice.Removed[heap.From]==heap.Grams;
                }
                Check(cleared,"Cannot push ice from "+p.Id+" over the side");
            }
        });

        // Ice pushed forward along the Northbound's rail stops short of her davit, and stays out of it when she leans.
        static void BoatIceDavit()=>OnNorthbound(()=>
        {
            var davit=NorthboundHull.Blocks.Single(b=>b.Name=="Davit");
            var w=IcyTrip(out var f);var input=new Command[6];
            int from=Array.FindIndex(BoatIce.Plan.Patches,p=>p.Id=="RK1"); // The starboard half of the pot stack.
            w.Ice.Loose[0]=new Chunk{Grams=20000,From=(byte)from,S=4,F=0};
            w.Crew[0].Pos=new V(3.9f,0,-1.05f);w.IceHands[0]=new IceHand{Has=true,Tool=Tool.Pusher,Down=true};
            void Out()
            {
                var heap=w.Ice.Loose[0];
                Check(heap.Grams>0 && !davit.Contains(new V((float)heap.S,0,(float)heap.F),0,.4f),$"Ice in the davit at {heap.S:F2} {heap.F:F2}");
            }
            for(int t=1;t<=200;t++){input[0]=new Command{Seq=t,Z=1};w.Tick(input,f,f,sea);Out();}
            Check(w.Ice.Loose[0].F>.8,"Never reached the corner");
            for(int t=0;t<500;t++){w.Ice.Step(.3,-.3);Out();} // Starboard rail and bow down, radians.
        });

        // Wherever a leaning boat leaves ice, somebody can get behind it and push it on. On the Blue Heron it used to end beside the wheelhouse, where nobody fits.
        static void BoatIceCorners()=>EveryBoat(()=>
        {
            var spots=Footing();var plan=BoatIce.Plan;var rest=new Dictionary<(int,int),Chunk>(); // rest: one heap for each place where they stop, by quarter metre.
            for(int lean=0;lean<8;lean++)for(double s=.1-plan.Half(0);s<=plan.Half(0);s+=.6)for(double at=plan.Stern;at<=plan.Bow;at+=.6)
            {
                double roll=.25*Math.Round(Math.Sin(lean*Math.PI/4)),pitch=.25*Math.Round(Math.Cos(lean*Math.PI/4)); // Radians. All eight directions.
                var ice=new IceField(plan);ice.Loose[0]=new Chunk{Grams=4000,S=s,F=at};
                Chunk before=default;
                for(int t=0;t<500;t++){before=ice.Loose[0];ice.Step(roll,pitch);}
                var heap=ice.Loose[0];
                if(heap.S==before.S && heap.F==before.F)Check(Math.Abs(heap.VS)+Math.Abs(heap.VF)<.2,$"Gathers speed against a fitting at {heap.S:F2} {heap.F:F2}");
                heap.VS=heap.VF=0;rest[((int)Math.Round(heap.S*4),(int)Math.Round(heap.F*4))]=heap;
            }
            var w=IcyTrip(out var f);var input=new Command[6];int seq=0;
            foreach(var heap in rest.Values)
            {
                bool moved=false;                       // Somebody pushed it half a metre, or over the side.
                for(int n=0;n<64 && !moved;n++)
                {
                    double yaw=n%16*Math.PI/8,back=n/16%2==0?1.15:.8;                       // Which way they push, radians, and how far behind the ice they stand, metres.
                    V feet=new V((float)(heap.S-Math.Sin(yaw)*back),0,(float)(heap.F-Math.Cos(yaw)*back))+(n<32?0:.4f)*new V((float)Math.Cos(yaw),0,-(float)Math.Sin(yaw));
                    if(Deck.Blocked(feet,1.78f,0) || !spots.Exists(v=>V.Distance(v,feet)<.12f))continue;
                    Array.Clear(w.Ice.Loose,0,w.Ice.Loose.Length);w.Ice.Loose[0]=heap;
                    w.Crew[0].Board(feet);w.IceHands[0]=new IceHand{Has=true,Tool=Tool.Pusher,Down=true};
                    for(int t=0;t<100 && !moved;t++)
                    {
                        input[0]=new Command{Seq=++seq,Z=1,Yaw=(float)(yaw*57.29578)};w.Tick(input,f,f,sea);
                        var now=w.Ice.Loose[0];moved=now.Grams==0 || Math.Pow(now.S-heap.S,2)+Math.Pow(now.F-heap.F,2)>.25;
                    }
                }
                Check(moved,$"Nobody can push ice from {heap.S:F2} {heap.F:F2}");
            }
        });

        // A deck full of broken ice stops strikes that would land on it, not the ones that fall straight into the sea.
        static void BoatIceFull()=>EveryBoat(()=>
        {
            var w=IcyTrip(out _);var plan=BoatIce.Plan;
            for(int i=0;i<plan.Patches.Length;i++)w.Ice.Place(i,2*plan.Bite);
            for(int k=0;k<IceField.Slots-1;k++)w.Ice.Loose[k]=new Chunk{Grams=5000,S=0,F=k*.6-12,Glide=9};
            int landed=0; // Strikes that owe a slot on deck. One slot is free.
            for(int i=0;i<plan.Patches.Length;i++)
            {
                bool sea=Math.Abs(plan.Patches[i].S)>=plan.Half(plan.Patches[i].F);
                Check(w.Ice.Strike(i)==(sea || landed++==0?Icing.Hit.Broke:Icing.Hit.Choked),"Full deck, "+plan.Patches[i].Id);
            }
            Check(landed>1,"Nothing lands on deck");
            int inboard=Array.FindLastIndex(plan.Patches,x=>Math.Abs(x.S)<plan.Half(x.F));var mallet=new IceHand{Has=true};
            Check(IceGuide.Hint(w.ShowIce(1,1),mallet,inboard,BoatIce.Rack).Contains("Push the loose ice overboard"),"Offered ice with nowhere to land");
            for(int t=0;t<IceField.FallTicks;t++)w.Ice.Step(0,0);
            // The smallest piece a strike can leave can still be aimed at and broken.
            int port=Array.FindIndex(plan.Patches,x=>x.Id=="PR2");V feet=new V((float)plan.Patches[port].S+1,0,(float)plan.Patches[port].F);
            w.Ice.Place(port,IceField.Skin-w.Ice.Attached[port]);
            Check(IceGuide.Aim(w.ShowIce(1,1),feet,270,20,1.63f)==port && IceGuide.Hint(w.ShowIce(1,1),mallet,port,feet).Contains("under 1 kg") && w.Ice.Strike(port)==Icing.Hit.Broke,"Last 200 g");
            w.Ice.Place(port,IceField.Skin-1);
            Check(IceGuide.Aim(w.ShowIce(2,1),feet,270,20,1.63f)==-1 && w.Ice.Strike(port)==Icing.Hit.Bare,"Bare metal");
        });

        // The drawn ice grows out of the boat, hangs down, faces outward and is the same on every screen.
        static void BoatIceShapes()=>EveryBoat(()=>
        {
            var plan=BoatIce.Plan;
            for(int i=0;i<plan.Patches.Length;i++)
            {
                var c=new IceCrust(i);var again=new IceCrust(i);string id=plan.Patches[i].Id;
                Check(c.Base.Count<65000 && c.Base.SequenceEqual(again.Base) && c.Grow.SequenceEqual(again.Grow),id+" differs between screens");
                Check(c.Grow.All(g=>g.Length()<.9f),id+" flies off the boat");
                V Full(int k)=>c.Base[k]+c.Grow[k];                       // a point at fullness 1
                int wrong=0;                                               // crust triangles whose visible side turns towards the boat
                for(int k=0;k<c.Crust.Count;k+=3)
                {
                    int a=c.Crust[k],b=c.Crust[k+1],d=c.Crust[k+2];
                    if(V.Dot(V.Cross(Full(b)-Full(a),Full(d)-Full(a)),c.Grow[a]+c.Grow[b]+c.Grow[d])<0)wrong++;
                }
                Check(wrong<c.Crust.Count/3*.03,id+" is inside out: "+wrong+" of "+c.Crust.Count/3);
                var skin=c.Crust.Distinct().ToArray();                      // the crust's points
                Check(skin.Select(k=>c.Base[k]).Distinct().Count()==skin.Length,id+" has a seam in its lighting");
                const int each=75;                                         // point numbers in one icicle: 25 triangles. The first is its top, 3 cm over its root
                float held=0;                                              // m^3 times 6 inside the icicles. Negative when they are inside out
                for(int k=0;k<c.Icicles.Count;k+=3)
                {
                    V o=c.Base[c.Icicles[k/each*each]];                    // one point for each icicle
                    held+=V.Dot(Full(c.Icicles[k])-o,V.Cross(Full(c.Icicles[k+1])-o,Full(c.Icicles[k+2])-o));
                }
                Check(c.Icicles.Count>0 && held>0 && c.Icicles.Min(k=>c.Grow[k].Y)<-.05f,id+" icicles");
                foreach(float full in new[]{.05f,.3f,1f})
                    for(int k=0;k<c.Icicles.Count;k+=each)
                    {
                        V root=c.Base[c.Icicles[k]]+(c.Grow[c.Icicles[k]]-.03f*V.UnitY)*full;
                        float Off(int q)                                   // m from the root to the ice standing on crust point q
                        {
                            V up=c.Grow[q]*full,to=root-c.Base[q];
                            return (to-up*Math.Min(1,Math.Max(0,V.Dot(to,up)/Math.Max(1e-9f,up.LengthSquared())))).Length();
                        }
                        Check(skin.Min(Off)<.035f,id+" icicle hangs in the air at "+full);
                    }
            }
            Check(IceCrust.Fullness(0,2)==0 && IceCrust.Fullness(150000,2)==1 && IceCrust.Fullness(9000000,2)<1.5f,"Fullness");
        });

        static void BoatIceTools()=>EveryBoat(()=>
        {
            var w=IcyTrip(out var f);var input=new Command[6];
            void Wait(int ticks){for(int t=0;t<ticks;t++)w.Tick(input,f,f,sea);}
            w.Ice.Place(0,100000);
            var p=BoatIce.Plan.Patches[0];V stand=Footing().Find(v=>BoatIce.InReach(v,YawTo(v,p.S,p.F),0));
            w.Crew[0].Pos=stand;
            Check(w.WorkIce(1,IceAct.TakeMallet)==Reply.TooFar || BoatIce.AtRack(stand),"Took a tool from across the deck");
            Check(w.WorkIce(1,IceAct.Strike,0,0)==Reply.WrongTool && w.WorkIce(9,IceAct.TakeMallet)==Reply.Refused,"Bare hands or a stranger");
            w.Crew[0].Pos=BoatIce.Rack;
            Check(w.WorkIce(1,IceAct.TakeMallet)==Reply.Done && w.WorkIce(1,IceAct.Lower)==Reply.WrongTool && w.WorkIce(1,IceAct.TakeMallet)==Reply.Refused,"Mallet");
            w.Crew[0].Pos=stand;w.Crew[0].Yaw=YawTo(stand,p.S,p.F)+180;
            Check(w.WorkIce(1,IceAct.Strike,0,0)==Reply.TooFar,"Hit ice behind the back");
            w.Crew[0].Yaw-=180;
            int before=w.Ice.Attached[0];
            Check(w.WorkIce(1,IceAct.Strike,0,0)==Reply.Broke && w.Ice.Attached[0]==before-BoatIce.Plan.Bite,"One bite");
            Check(w.WorkIce(1,IceAct.Strike,0,1)==Reply.TooSoon,"Swung too fast");
            input[0].Yaw=w.Crew[0].Yaw;Wait(IceTrial.Swing);
            Check(w.WorkIce(1,IceAct.Strike,0,0)==Reply.Gone && w.WorkIce(1,IceAct.Strike,99,0)==Reply.Refused,"Stale or unknown ice");
            // Putting the mallet away does not shorten the wait between swings.
            Wait(IceTrial.Swing);int strikes=w.Ice.Revision[0];
            for(int n=0;n<3;n++)
            {
                w.WorkIce(1,IceAct.Strike,0,w.Ice.Revision[0]);w.Crew[0].Pos=BoatIce.Rack;
                w.WorkIce(1,IceAct.PutAway);Check(w.WorkIce(1,IceAct.TakeMallet)==Reply.Done,"Took the mallet back");w.Crew[0].Pos=stand;
            }
            Check(w.Ice.Revision[0]==strikes+1,"Skipped the wait between swings");
            // Anything else that needs the hands puts the tool away.
            w.Line=new Ring{State=RingMode.Held,User=1};Wait(1);
            Check(!w.IceHands[0].Has,"Kept the mallet with the life ring");
            // The next person in the slot starts without the last one's answer.
            w.WorkIce(1,IceAct.Strike,0,0);w.Leave(1);w.Join(1);
            Check(w.IceHands[0].Said==Reply.None,"Kept the last player's answer");
            w.Reset();Check(w.Ice==null && w.WorkIce(1,IceAct.TakeMallet)==Reply.Refused,"Ice after reset");
        });

        static void BoatIceGrowth()=>EveryBoat(()=>
        {
            // Grams after a minute of heading through ice. at: where. squall: a storm is over the boat.
            int Minute(V at,float heading,bool squall,out double pull)
            {
                var w=IcyTrip(out _);var turn=System.Numerics.Quaternion.CreateFromAxisAngle(V.UnitY,heading*.017453293f);
                V go=V.Transform(V.UnitZ,turn)*4.5f;
                var f=new Frame(at+V.UnitY*.8f,turn,go,V.Zero,at);
                if(squall)w.Risk=new Danger{Enabled=1,Until=-1};
                for(int t=0;t<3000;t++){if(squall)w.Risk.Until=-1;w.Tick(new Command[6],f,f,sea);}
                Check(w.Ice.Imbalance==0,"Lost track of ice");
                pull=w.Ice.Weigh().S;
                return w.Ice.Aboard;
            }
            try
            {
                Region.Use(RegionId.IceStrait);
                V open=IceStrait.P(1560,780);
                int fair=Minute(open,340,false,out var lean),storm=Minute(open,340,true,out _),cove=Minute(IceStrait.Cove,340,false,out _);
                Check(fair>1000 && storm>fair*1.3 && cove<fair*.35,$"Open {fair} storm {storm} cove {cove}");
                Check(lean>0,"Ice belongs on the windward side, starboard here");
                Minute(open,160,false,out lean);Check(lean<0,"Port side to the wind");
                Check(Minute(Harbor.Berth,340,true,out _)==0,"Ice at the pier");
                var tied=IcyTrip(out _);var dock=NavHull(Harbor.Berth);tied.Tick(new Command[6],dock,dock,sea);
                Check(tied.IceSpray==0,"Spray at the pier");
                var gone=NavHull(open);tied.Tick(new Command[6],gone,gone,sea);
                Check(tied.IceSpray>.02,"The readout says sheltered while ice grows");
                // One person striking has to win against the worst weather, with time over to fish.
                double strike=BoatIce.Plan.Bite*50.0/IceTrial.Swing*60; // Grams a minute.
                Check(storm<strike*.35 && storm>strike*.08,$"Storm {storm} against {strike} struck a minute");
            }
            finally{Region.Use(RegionId.GullInlet);}
        });

        static void BoatIceWash()=>EveryBoat(()=>
        {
            var w=IcyTrip(out var f);var input=new Command[6];
            w.Risk=new Danger{Enabled=1,Until=100000};
            var p=BoatIce.Plan.Patches[0];
            w.Ice.Place(0,(int)(BoatIce.Awash/p.S*900));
            for(int t=0;t<100;t++)w.Tick(input,f,f,sea);
            Check(w.IceWash==0 && w.Risk.Water.Total==0,"Flooded with the rail still up");
            w.Ice.Place(0,(int)(BoatIce.Awash/p.S*300));
            for(int t=0;t<500;t++)w.Tick(input,f,f,sea);
            Check(w.IceWash==Bilge.Starboard && w.Risk.Water.Right>200 && w.Risk.Water.Left==0,"Iced side stays dry");
            w.Risk.Water.Pump=1;
            for(int t=0;t<500;t++)w.Tick(input,f,f,sea);
            Check(w.Risk.Water.Total<5,"One pump should keep up");
            double kg=0,right=0; // Total weight handed to the hull, and the part at the heavy patch.
            w.IceLoads((at,load)=>{kg+=load;if(V.Distance(at,new V((float)p.S,(float)p.U,(float)p.F))<.001f)right+=load;});
            Check(Math.Abs(kg-w.Ice.Aboard*.001)<.01 && right>kg*.9,"Hull weight");
        });

        static void BoatIcePacket()=>EveryBoat(()=>
        {
            var w=IcyTrip(out _);
            for(int i=0;i<w.Ice.Attached.Length;i++)w.Ice.Place(i,123456+i);
            for(int k=0;k<IceField.Slots;k++)w.Ice.Loose[k]=new Chunk{Grams=5000+k,From=(byte)(k%8),S=-1.234,F=2.5};
            w.IceHands[3]=new IceHand{Has=true,Tool=Tool.Pusher,Down=true,Since=17,Said=Reply.Bare};
            var raw=w.ShowIce(77,5).Write();var got=IceState.Read(raw);
            Check(raw.Length<=IceState.MostBytes,"Packet of "+raw.Length);
            Check(got!=null && got.Tick==77 && got.Sea==5 && got.Attached[7]==123463 && got.Loose[39].Grams==5039 && Math.Abs(got.Loose[39].S+1.234)<.002 &&
                got.Hands[3].Has && got.Hands[3].Down && got.Hands[3].Tool==Tool.Pusher && got.Hands[3].Since==17 && got.Hands[3].Said==Reply.Bare && !got.Hands[0].Has,"Read back");
            for(int n=0;n<raw.Length;n++)Check(IceState.Read(raw.AsSpan(0,n).ToArray())==null,"Accepted a cut packet");
            var boat=Deck.Boat;Deck.Use(boat==Boat.TinMinnow?Boat.Northbound:Boat.TinMinnow); // Both have eight patches.
            bool other=IceState.Read(raw)!=null;Deck.Use(boat);
            raw[IceState.BoatByte]|=3<<IceState.BoatShift;
            Check(!other && IceState.BoatOf(raw)==null && IceState.Read(raw)==null,"Accepted another boat's ice, or a boat that does not exist");
            Check(IceState.Read(new byte[2000])==null && IceState.Read(null)==null,"Accepted rubbish");
        });
        // Aim, prompts and the load tile agree with what a strike would do.
        static void BoatIceGuide()=>EveryBoat(()=>
        {
            var w=IcyTrip(out _);int port=Array.FindIndex(BoatIce.Plan.Patches,x=>x.Id=="PR2");
            var p=BoatIce.Plan.Patches[port];V feet=new V((float)p.S+1,0,(float)p.F);
            w.Crew[0].Pos=feet;w.Crew[0].Yaw=270;
            Check(IceGuide.Aim(w.ShowIce(1,1),feet,270,20,1.63f)==-1,"Aimed at bare steel");
            w.Ice.Place(port,60*1000);
            var s=w.ShowIce(2,1);
            Check(IceGuide.Aim(s,feet,270,20,1.63f)==port && IceGuide.Aim(s,feet,90,20,1.63f)==-1,"Aim");
            Check(IceGuide.Hint(s,default,-1,BoatIce.Rack).StartsWith("E  Take mallet") && IceGuide.Hint(s,default,-1,feet)==null,"Rack prompt");
            w.IceHands[0]=new IceHand{Has=true,Tool=Tool.Mallet,Since=255};
            Check(IceGuide.Hint(s,w.IceHands[0],port,feet).Contains("60 kg"),"Strike prompt");
            // A tool's keys show wherever its owner stands, also beside something else that uses a key.
            string Shown(Tool tool,string other)=>string.Join(", ",PromptLine.Middle(IceGuide.Hint(s,new IceHand{Has=true,Tool=tool},-1,feet,other)).Select(x=>x.Words));
            Check(Shown(Tool.Mallet,"")=="Put down mallet" && Shown(Tool.Mallet,"E  Open ice chest")=="Put down mallet, Open ice chest","Mallet prompt");
            Check(Shown(Tool.Pusher,null)=="Push ice overboard, Put down" && Shown(Tool.Pusher,"E  Open ice chest")=="Push ice overboard, Open ice chest","Pusher prompt");
            Check(w.WorkIce(1,IceAct.Strike,port,s.Revision[port])==Reply.Broke,"The prompt offered a strike the host refuses");
            w.Ice.Place(port,(int)(1000*BoatIce.Awash/-p.S));
            s=w.ShowIce(3,1);
            Check(s.Pull<-BoatIce.Awash && IceGuide.Load(s,out bool bad).EndsWith("Heavy to port") && bad,"Load tile");
            s.Wash=Bilge.Port;
            Check(IceGuide.Sky(s,out bad).StartsWith("Port rail under") && bad,"Rail tile");
        });
    }
}
