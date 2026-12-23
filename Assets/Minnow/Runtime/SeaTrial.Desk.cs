using System;
using System.Globalization;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    // The desk between trips: one panel with a tab for each subject, and one orange board for the thing to do next.
    // MenuLook.cs holds the look and Core/MenuWords.cs the words. The shop is in SeaTrial.Shop.cs, training in SeaTrial.Outfit.cs.
    // Guide: Docs/Menus.md.
    public sealed partial class SeaTrial
    {
        enum Tab { Trip, Shop, Crew, Training, Pay, Test }
        static readonly string[] tabNames={"TRIP","SHOP","CREW","TRAINING","PAY","TEST"}; // In the order of Tab.
        readonly string[] wage=new string[6];   // What the captain typed for each of the crew on the receipt.
        Tab deskTab;                            // The open tab.
        TripStage deskStage;                    // Stage of the company when the first tab was last picked for the player.
        int offer;                              // Job card picked on the trip tab.
        int page=-1,reviewRevision=-1;          // Receipt on screen, -1 for the newest. Company revision the wages were checked at, or -1.
        bool everyBox;                          // The receipt lists every box instead of the sums.
        const float SaleSeconds=.85f;           // How long H is held to sell.
        int quoteRevision=-1;                   // Company revision at which the captain asked to buy, or -1.
        Installation quoted;                    // What they asked to buy.
        float saleHeld;                         // How long H has been held, seconds.
        bool inDesk;                            // The crew is in port, as of the last frame.
        Vector2 scroll;                         // Of the list of boxes.
        Rect foot;float footEdge;               // The bottom bar of the panel, and the left edge of the boards already on it.
        float leaveAsked=-9;                    // When the leave board was pressed once. It asks again before it leaves.
        void ResetDesk()
        {
            saleHeld=0;reviewRevision=-1;quoteRevision=-1;page=-1;offer=0;everyBox=false;scroll=Vector2.zero;
            deskStage=default;deskTab=Tab.Trip;
            for(int i=0;i<6;i++) wage[i]="";
        }
        void Request(PortAction action,int target=-1)
        {
            local.PortRpc(new PortOrder{Action=action,Seat=target,Revision=board.Revision,Trip=board.Generation,Lines=board.Lines});
        }

        bool DeskInput()
        {
            if(AtPier!=inDesk)
            {
                inDesk=AtPier;ashore=false;tryKit=RailKit.None;menu=voiceSettings=false;EndGrip();jump=false;leaveAsked=-9;
                if(inDesk) {Unlock();if(board!=null)FirstTab(board);}
                else {Lock();yaw=pitch=0;wasLocal=true;atHelm=exterior=false;}
            }
            return inDesk;
        }
        // Opens the tab with the next thing to do. b: the company.
        void FirstTab(Company b)
        {
            deskStage=b.Stage;deskTab=b.Stage==TripStage.Settlement?Tab.Pay:Tab.Trip;
            offer=0;page=-1;quoteRevision=-1;everyBox=false;
        }
        static string Money(int dollars)=>(dollars<0?"-$":"$")+Math.Abs(dollars).ToString("N0",CultureInfo.InvariantCulture);
        static string Cents(int cents)=>cents%100==0?Money(cents/100):(cents<0?"-$":"$")+(Math.Abs(cents)/100f).ToString("N2",CultureInfo.InvariantCulture);

        void Desk(float width,float height)
        {
            var b=board;
            GUI.skin=MenuLook.Skin;ReadyType();
            if(b.Stage!=deskStage)FirstTab(b);
            bool tools=TestTools;               // This player may use the test tools.
            if(deskTab==Tab.Test && !tools)deskTab=Tab.Trip;
            float w=Mathf.Min(1340,width-48),h=Mathf.Min(800,height-40);
            var all=new Rect((width-w)/2,(height-h)/2+6,w,h);
            MenuLook.Fill(new Rect(0,0,width,height),new Color(.02f,.07f,.1f,.5f));
            MenuLook.Box(all,MenuLook.Panel,16);
            // Head: where the crew is, the join code and the company's money, from the right.
            MenuLook.Box(new Rect(all.x,all.y,w,130),MenuLook.Ink,16,true,false);
            string money=Money(b.Cash);
            float right=all.xMax-28,room=Mathf.Max(130,MenuLook.HeadWidth(money,32)); // Where the next thing ends, and the money's width.
            MenuLook.Say(new Rect(right-room,all.y+12,room,22),"Company money",MenuLook.Soft,15,TextAnchor.MiddleRight);
            MenuLook.Head(new Rect(right-room,all.y+34,room,36),money,32,MenuLook.Gold,TextAnchor.MiddleRight);
            right-=room+24;
            if(joinCode!="" && net.IsHost)
            {
                MenuLook.Fill(new Rect(right,all.y+18,2,46),MenuLook.Line);
                if(MenuLook.Board(new Rect(right-108,all.y+22,84,40),"COPY",MenuLook.Teal,17))GUIUtility.systemCopyBuffer=joinCode;
                MenuLook.Say(new Rect(right-262,all.y+12,140,22),"Friends join with",MenuLook.Soft,15,TextAnchor.MiddleRight);
                MenuLook.Head(new Rect(right-262,all.y+34,140,36),joinCode,28,MenuLook.Cream,TextAnchor.MiddleRight);
                right-=286;
            }
            MenuLook.Head(new Rect(all.x+28,all.y+14,right-all.x-28,56),Region.Of(b.Contract.Region).Name.ToUpperInvariant(),40,MenuLook.Cream);
            foot=new Rect(all.x,all.yMax-88,w,88);footEdge=foot.xMax-28;
            MenuLook.Box(foot,MenuLook.Ink,16,false);
            bool frozen=latest.DayClock==-2 || company!=null && company.Frozen;
            LeaveBoard(new Rect(foot.x+28,foot.y+22,120,44),17);
            if(frozen){SaveFailed(new Rect(all.x+28,all.y+100,w-56,h-210));return;}
            if(Event.current.type==EventType.Repaint)KeyLine(foot.x+172,foot.y+30,"Esc  Walk the quay",19);
            MenuLook.Say(new Rect(foot.x+172,foot.y+52,240,22),VoiceLine(),MenuLook.Soft,15,TextAnchor.MiddleLeft);
            float x=all.x+28;                   // Left edge of the next tab.
            for(int i=0;i<tabNames.Length;i++)
            {
                if((Tab)i==Tab.Test && !tools)continue;
                bool open=(Tab)i==deskTab;
                float wide=MenuLook.HeadWidth(tabNames[i],23)+48;
                var tag=new Rect(x,all.y+82,wide,48);x+=wide+6;
                if(open)MenuLook.Box(tag,MenuLook.Panel,12,true,false);
                MenuLook.Head(tag,tabNames[i],23,open?MenuLook.Gold:tag.Contains(Event.current.mousePosition)?MenuLook.Cream:MenuLook.Soft,TextAnchor.MiddleCenter);
                if(!GUI.Button(tag,GUIContent.none,GUIStyle.none))continue;
                deskTab=(Tab)i;quoteRevision=-1;leaveAsked=-9;voiceSettings=false;GUIUtility.keyboardControl=0;
            }
            var area=new Rect(all.x+28,all.y+148,w-56,h-148-88-18); // Room for the open tab.
            area.yMin+=GuideDesk(area);
            switch(deskTab)
            {
                case Tab.Trip:TripTab(b,area);break;
                case Tab.Shop:ShopTab(b,area);break;
                case Tab.Crew:CrewTab(b,area);break;
                case Tab.Training:TrainingTab(b,area);break;
                case Tab.Pay:PayTab(b,area);break;
                case Tab.Test:DrawTestTools(area,true);break;
            }
        }
        // A key and what it does, as pictures. mid: height of the middle of the line. Only while painting.
        void KeyLine(float x,float mid,string text,int size)=>Actions(PromptLine.Read(text),x,mid,size,paper,true);
        // The one orange board, at the bottom right. note: why it cannot be pressed, or something to know first.
        bool MainBoard(string text,bool on=true,string note="")
        {
            float wide=Mathf.Max(250,MenuLook.HeadWidth(text,28)+70);
            var at=new Rect(footEdge-wide,foot.y+12,wide,64);footEdge-=wide+14;
            bool pressed=MenuLook.Board(at,text,MenuLook.Orange,28,on);
            if(note!="")
            {
                float room=Mathf.Min(300,footEdge-foot.x-420); // The leave board and the voice line stand on the left.
                MenuLook.Say(new Rect(footEdge-room,foot.y,room,foot.height),note,MenuLook.Gold,16,TextAnchor.MiddleRight);
                footEdge-=room+14;
            }
            return pressed;
        }
        // An ordinary board to the left of the orange one.
        bool SideBoard(string text,bool on=true)
        {
            float wide=MenuLook.HeadWidth(text,20)+44;
            var at=new Rect(footEdge-wide,foot.y+20,wide,48);footEdge-=wide+14;
            return MenuLook.Board(at,text,MenuLook.Teal,20,on);
        }
        // Leaves the game after a second press.
        void LeaveBoard(Rect at,int size)
        {
            bool sure=Time.unscaledTime-leaveAsked<4; // Pressed once, not long ago.
            if(!MenuLook.Board(at,sure?"REALLY?":"LEAVE",MenuLook.Red,size))return;
            if(sure){leaveAsked=-9;net.Shutdown();}else leaveAsked=Time.unscaledTime;
        }
        void SaveFailed(Rect a)
        {
            MenuLook.Head(new Rect(a.x,a.y,a.width,44),"The game could not be saved",32,MenuLook.Bad);
            MenuLook.Say(new Rect(a.x,a.y+56,a.width,140),net.IsHost?"Nothing is lost. Play waits until you try again.\n"+(company?.Error??""):
                "Nothing is lost. Play waits until the host tries again.",MenuLook.Cream);
            if(net.IsHost && MainBoard("TRY AGAIN"))Request(PortAction.Retry);
        }

        // An icon with a few words. mid: height of the middle of the line.
        void IconLine(float x,float mid,float room,DeckIcon icon,string text,Color accent)
        {
            var words=accent==signalRed?MenuLook.Bad:accent==honey?MenuLook.Gold:MenuLook.Cream;
            Tone(accent,out var badge);
            if(Event.current.type==EventType.Repaint)Symbol(icon,x+15,mid,30,badge,0);
            MenuLook.Say(new Rect(x+42,mid-22,room-42,44),text,words,17,TextAnchor.MiddleLeft);
        }
        // A bar that fills up. part: 0 to 1.
        static void Bar(Rect at,float part)
        {
            MenuLook.Box(at,MenuLook.Ink,at.height/2);
            if(part>0)MenuLook.Box(new Rect(at.x,at.y,Mathf.Max(at.height,at.width*Mathf.Clamp01(part)),at.height),MenuLook.Gold,at.height/2);
        }

        void TripTab(Company b,Rect a)
        {
            float strip=NextBoat(b,new Rect(a.x,a.yMax-48,a.width,48)); // Room taken by the choice of boat or gear.
            a.height-=strip;
            if(b.Continue)Offers(b,a);
            else if(b.Planning)Job(b,a);
            else if(b.Stage==TripStage.Settlement)
            {
                MenuLook.Head(new Rect(a.x,a.y,a.width,44),"Pay the crew first",32,MenuLook.Cream);
                MenuLook.Say(new Rect(a.x,a.y+52,a.width,60),"The next trip can start when the captain has signed the wages.",MenuLook.Soft);
                if(MainBoard("SEE THE WAGES"))deskTab=Tab.Pay;
            }
            else
            {
                bool won=b.Stage==TripStage.Cleared;
                MenuLook.Head(new Rect(a.x,a.y,a.width,54),won?"You made the target":"The company is lost",42,won?MenuLook.Good:MenuLook.Bad);
                MenuLook.Say(new Rect(a.x,a.y+66,a.width,60),won?$"Contract {b.Period} is complete.":$"The crew was {Money(b.Owed)} short of {Money(b.Target)}.",MenuLook.Cream,20);
                if(MainBoard("SEE THE LAST DAY"))deskTab=Tab.Pay;
            }
        }
        // The jobs to choose from once a contract is done.
        void Offers(Company b,Rect a)
        {
            bool captain=b.Seat(Me)==b.Captain;
            MenuLook.Head(new Rect(a.x,a.y,a.width,38),$"Pick contract {b.Period+1}",28,MenuLook.Cream);
            MenuLook.Say(new Rect(a.x+280,a.y+4,a.width-280,32),"Every fish you sell on time counts toward the target.",MenuLook.Soft,17,TextAnchor.MiddleLeft);
            var desk=b.Offers();
            offer=Mathf.Clamp(offer,0,desk.Length-1);
            float wide=(a.width-16*(desk.Length-1))/desk.Length; // Width of one card.
            var plans=desk.Select(job=>Contracts.PlanFor(job,b.Period+1,b.Cash,b.Trade.Owns)).ToArray(); // How this company would fish each job.
            for(int i=0;i<desk.Length;i++)
            {
                var card=new Rect(a.x+i*(wide+16),a.y+48,wide,a.height-48);
                if(MenuLook.Pick(card,i==offer))offer=i;
                JobCard(b,desk[i],plans[i],card);
            }
            var pick=desk[offer];var plan=plans[offer];
            bool equipped=b.Equipped(pick),missing=!equipped && plan?.Buy==Installation.Northbound && !HasNorthbound; // missing: this build has no model of her.
            if(missing)MainBoard("NOT IN THIS VERSION",false,"This game was built without the Northbound.");
            else if(!equipped)
            {
                if(MainBoard(captain?"BUY THE GEAR FIRST":"SEE THE GEAR",plan!=null)){deskTab=Tab.Shop;quoted=plan.Buy.Value;}
            }
            else if(!b.Crewed)MainBoard("SIGN AND SET SAIL",false,"You need one more player.");
            else if(!captain)MainBoard("SIGN AND SET SAIL",false,$"{b.Label(b.Captain)} signs for everyone.");
            else if(MainBoard("SIGN AND SET SAIL",true,Stragglers()))Request(PortAction.Depart,offer);
        }
        // plan: how this company would fish the job, or null.
        void JobCard(Company b,Contract job,CatchPlan plan,Rect card)
        {
            float x=card.x+22,y=card.y+18,room=card.width-44;
            MenuLook.Head(new Rect(x,y,room,34),Region.Of(job.Region).Name,28,MenuLook.Cream);
            MenuLook.Say(new Rect(x,y+34,room,24),MenuWords.Fish(job.Fish),MenuLook.Soft);
            string money=Money(job.Target);
            float wide=MenuLook.HeadWidth(money,40);
            MenuLook.Say(new Rect(x,y+74,42,40),"Sell",MenuLook.Cream,17,TextAnchor.MiddleLeft);
            MenuLook.Head(new Rect(x+44,y+66,wide,48),money,40,MenuLook.Gold);
            MenuLook.Say(new Rect(x+56+wide,y+74,room-wide-56,40),$"in {job.Days} days",MenuLook.Cream,17,TextAnchor.MiddleLeft);
            MenuLook.Fill(new Rect(x,y+124,room,2),MenuLook.Line);
            bool hard=job.Weather is TripWeather.Rough or TripWeather.Freezing;
            IconLine(x,y+152,room,plan?.Buy switch{null=>DeckIcon.Fish,Installation.Net=>DeckIcon.Net,Installation.LineKit=>DeckIcon.Hook,_=>DeckIcon.Boat},plan?.Gear??"No way to fish this yet",seaGlass);
            IconLine(x,y+192,room,job.Weather==TripWeather.Freezing?DeckIcon.Ice:job.Weather==TripWeather.Fair?DeckIcon.Sun:DeckIcon.Wind,MenuWords.Weather(job.Weather),hard?honey:seaGlass);
            if(job.Threat!=ThreatKind.None)IconLine(x,y+232,room,DeckIcon.Alert,job.Threat.ToString(),signalRed);
            else IconLine(x,y+232,room,DeckIcon.Check,"No known dangers",seaGlass);
            if(plan==null)return;
            bool ready=b.Equipped(job);
            // Tin Minnow's kit is fitted on signing, but a company with both bigger boats has to pick one.
            bool other=ready && TwoBoats(b) && BoatFor(b,b.Rail)!=(plan.Heron?Boat.BlueHeron:Boat.Northbound);
            string tag=!ready?$"Needs {MenuWords.Name(plan.Buy.Value)}, {Money(Commercial.Cost(plan.Buy.Value))}":other?$"Pick the {(plan.Heron?"Blue Heron":"Northbound")} below":"You have the gear";
            MenuLook.Head(new Rect(x,card.yMax-44,room,30),tag,20,ready && !other?MenuLook.Good:MenuLook.Gold);
        }
        // The contract being worked, before a day at sea.
        void Job(Company b,Rect a)
        {
            bool replay=b.Stage==TripStage.Replay,captain=b.Seat(Me)==b.Captain;
            string place=Region.Of(b.Contract.Region).Name;
            int goal=b.Target>0?b.Target:b.Crewed?Harbor.Target(b.Seats):0; // Sales needed, or 0 while the crew is too small to know.
            int left=b.Contract.Days-b.Days.Count+(replay?1:0);             // Days still to fish.
            float half=(a.width-16)*.55f;
            var card=new Rect(a.x,a.y,half,a.height);
            MenuLook.Box(card,MenuLook.Card,16);
            float x=card.x+24,y=card.y+20,room=card.width-48;
            MenuLook.Head(new Rect(x,y,room,38),replay?$"Day {b.Last.Day} again":b.Days.Count==0?"Your first day":$"Day {b.Days.Count+1} of {b.Contract.Days}",32,MenuLook.Cream);
            MenuLook.Say(new Rect(x,y+40,room,26),$"{MenuWords.Fish(b.Contract.Fish)} at {place}. {MenuWords.Weather(b.Contract.Weather)}."+
                (b.Contract.Threat==ThreatKind.None?"":$" {b.Contract.Threat} seen."),MenuLook.Soft);
            y+=86;
            MenuLook.Head(new Rect(x,y,room,36),goal==0?"The target depends on the crew":$"{Money(b.Banked)} of {Money(goal)} sold",27,MenuLook.Gold);
            Bar(new Rect(x,y+44,room,22),goal==0?0:b.Banked/(float)goal);
            // need: fresh mackerel that would cover what is owed. A full Tin Minnow holds 24.
            int need=(b.Owed+24)/25;
            string outlook=goal==0?"":b.Target==0?$"You have {left} days to sell that much.":b.Owed==0?"Target reached. Finish the days that are left.":
                b.Period>1 || BoatFor(b,b.Rail)!=Boat.TinMinnow?$"{Money(b.Owed)} to go, with {left} day{(left==1?"":"s")} left.":
                need>left*24?$"{Money(b.Owed)} short. Even {left} full boat{(left==1?"":"s")} of fresh mackerel cannot cover it.":
                $"{Money(b.Owed)} to go. That is {need} fresh mackerel in {left} day{(left==1?"":"s")}.";
            MenuLook.Say(new Rect(x,y+74,room,50),outlook,MenuLook.Cream);
            if(replay)MenuLook.Say(new Rect(x,y+130,room,90),"The last trip was cut short, so the day starts again with everyone who is here. The catch from it is gone. Money from earlier days is safe. New players can join now.",MenuLook.Gold);
            // What a new crew has to know, one fact a line.
            var tips=new Rect(card.xMax+16,a.y,a.width-half-16,a.height);
            MenuLook.Box(tips,MenuLook.Card,16);
            float tx=tips.x+24,ty=tips.y+20,troom=tips.width-48;
            MenuLook.Head(new Rect(tx,ty,troom,34),"Good to know",26,MenuLook.Cream);
            ty+=66;
            void Fact(DeckIcon icon,string text,Color accent){IconLine(tx,ty,troom,icon,text,accent);ty+=54;}
            Fact(DeckIcon.Time,"You have 21 minutes at sea",seaGlass);
            Fact(DeckIcon.Fish,"Mackerel sell for $25 fresh, $20 after 4 minutes, $12.50 after 8",seaGlass);
            Fact(DeckIcon.Ice,"Ice stops the price from falling",seaGlass);
            Fact(DeckIcon.Alert,"Home late: half price, and it does not count",honey);
            Fact(DeckIcon.Alert,"If you sink, the catch is lost",signalRed);
            Fact(DeckIcon.Home,Keys.Say($"To sell: come in under {Harbor.DockLimit(DockSkill):0.#} kn, press M, hold H"),seaGlass);
            string go=replay?$"REPLAY DAY {b.Last.Day}":b.Days.Count==0?"SIGN AND SET SAIL":$"START DAY {b.Days.Count+1}";
            string wait=!b.Crewed?"You need one more player.":!captain?$"{b.Label(b.Captain)} decides when to go.":"";
            if(MainBoard(go,wait=="",wait==""?Stragglers():wait))Request(PortAction.Depart);
            if(SideBoard("SEE THE CHART")){reviewing=true;refreshChart=0;}
        }
        // The captain picks what goes out next when the company owns more than fits at once. Gives the height it took. at: where it goes.
        float NextBoat(Company b,Rect at)
        {
            if(b.Trade==null || b.Seat(Me)!=b.Captain || !b.Planning && !b.Continue)return 0;
            bool boats=TwoBoats(b),kits=!b.Continue && b.Trade.Owns(Installation.Net) && b.Trade.Owns(Installation.LineKit) && BoatFor(b,b.Rail)==Boat.TinMinnow;
            if(!boats && !kits)return 0;
            int now=boats?BoatFor(b,b.Rail)==Boat.BlueHeron?0:1:b.Trade.Fit(b.Rail)==RailKit.Net?0:1; // What goes out as things stand.
            MenuLook.Head(new Rect(at.x,at.y,180,at.height),boats?"Next trip's boat":"Next trip's gear",21,MenuLook.Cream);
            int pick=MenuLook.Row(new Rect(at.x+190,at.y+2,380,44),now,boats?new[]{"BLUE HERON","NORTHBOUND"}:new[]{"RING NET","LONGLINE KIT"});
            if(boats)MenuLook.Say(new Rect(at.x+586,at.y,at.width-586,at.height),NoCrab(b),MenuLook.Gold,16,TextAnchor.MiddleLeft);
            if(pick!=now)Request(PortAction.Rail,(int)(boats?pick==0?RailKit.Drum:RailKit.None:pick==0?RailKit.Net:RailKit.Longline));
            return at.height+12;
        }
        // Where the Northbound would find nothing to catch, or empty. b: the company on screen.
        string NoCrab(Company b)
        {
            // Places the next trip can go that hold no crab: every contract on offer, or the one already signed.
            var bare=(b.Continue?b.Offers():new[]{b.Contract}).Select(c=>Region.Of(c.Region))
                .Where(r=>Array.IndexOf(r.Fish,MarketFish.KingCrab)<0).Select(r=>r.Name).Distinct().ToArray();
            return bare.Length>0?$"No crab grounds in {string.Join(" or ",bare)}.":"";
        }

        void CrewTab(Company b,Rect a)
        {
            const float Side=400;               // Width of the column with the voice settings.
            float wide=a.width-Side-20,y=a.y+48;
            bool open=b.Planning || b.Continue; // Officers may be changed.
            MenuLook.Head(new Rect(a.x,a.y,wide,38),$"Crew of {b.Online}",28,MenuLook.Cream);
            for(int i=0;i<b.Members.Count;i++)
            {
                if(!b.Connected(i))continue;
                var row=new Rect(a.x,y,wide,66);y+=74;
                MenuLook.Box(row,MenuLook.Card,14);
                string role=i==b.Captain?"Captain":i==b.Mate?"Mate":"Crew";
                MenuLook.Head(new Rect(row.x+20,row.y+8,wide-400,28),b.Label(i)+(b.Members[i].Peer==Me?"  (you)":""),22,MenuLook.Cream);
                MenuLook.Say(new Rect(row.x+20,row.y+36,wide-400,24),$"{role}.  Wallet {Money(b.Members[i].Wallet)}",MenuLook.Soft,16);
                if(!net.IsHost || i==b.Captain || b.Finished && !b.Continue || !open && Array.IndexOf(b.Last.Crew,i)<0)continue;
                if(MenuLook.Board(new Rect(row.xMax-172,row.y+11,160,44),"MAKE CAPTAIN",MenuLook.Teal,17))Request(PortAction.Captain,i);
                if(open && i!=b.Mate && MenuLook.Board(new Rect(row.xMax-320,row.y+11,140,44),"MAKE MATE",MenuLook.Teal,17))Request(PortAction.Mate,i);
            }
            if(b.Online<2)MenuLook.Say(new Rect(a.x,y+4,wide,60),"Friends choose Join a crew in the main menu"+(joinCode!="" && net.IsHost?" and type your code.":"."),MenuLook.Soft);
            var side=new Rect(a.xMax-Side,a.y,Side,a.height);
            MenuLook.Box(side,MenuLook.Card,16);
            GUILayout.BeginArea(new Rect(side.x+20,side.y+12,Side-40,side.height-24));
            MenuLook.Title("Voice",MenuLook.Cream);
            if(voiceSettings)VoiceControls();
            else
            {
                GUILayout.Label(Keys.Say("Voices carry 18 m and fade with distance. Hold V for the radio, which everyone hears."));
                MenuLook.Title("Pranks",MenuLook.Cream);
                GUILayout.Label(latest.Pranks==0?"Off. Crewmates can only rescue each other.":"On. Crewmates can shove and slap each other.");
            }
            if(MenuLook.Board(voiceSettings?"DONE":"MICROPHONE AND VOLUME"))voiceSettings=!voiceSettings;
            GUILayout.EndArea();
        }

        // The wages of the day that just ended, or the receipts of earlier days.
        void PayTab(Company b,Rect a)
        {
            int settled=b.Days.Count-(b.Stage==TripStage.Replay || b.Stage==TripStage.Sailing?1:0); // Days with a receipt.
            if(settled<=0)
            {
                MenuLook.Head(new Rect(a.x,a.y,a.width,44),"No receipts yet",32,MenuLook.Cream);
                MenuLook.Say(new Rect(a.x,a.y+52,a.width,60),"After each trip the catch is sold here, and the captain pays the crew.",MenuLook.Soft);
                return;
            }
            int shown=page<0?settled-1:Math.Min(page,settled-1); // Day on screen, from 0.
            if(settled>1)
            {
                int pick=MenuLook.Row(new Rect(a.x,a.y,Mathf.Min(a.width,130*settled),40),shown,Enumerable.Range(1,settled).Select(i=>"DAY "+i).ToArray(),17);
                if(pick!=shown){page=shown=pick;scroll=Vector2.zero;reviewRevision=-1;}
                a.yMin+=52;
            }
            var d=b.Days[shown];
            float half=(a.width-20)/2;
            var left=new Rect(a.x,a.y,half,a.height);
            string result=d.Disaster==Loss.Flood?"The boat sank":d.Disaster==Loss.Wipe?"Nobody was left aboard":d.Late?"Home late, half price":"Home on time";
            MenuLook.Head(new Rect(left.x,left.y,half*.5f,38),$"Day {d.Day}",28,MenuLook.Cream);
            MenuLook.Head(new Rect(left.x+half*.4f,left.y,half*.6f,38),result,21,d.Disaster!=Loss.None?MenuLook.Bad:d.Late?MenuLook.Gold:MenuLook.Good,TextAnchor.MiddleRight);
            left.yMin+=46;
            if(everyBox)BoxList(b,d,left);else DaySums(b,d,left);
            Wages(b,d,new Rect(a.x+half+20,a.y,half,a.height));
            if(SideBoard(everyBox?"SEE THE SUMS":"SEE EVERY BOX")){everyBox=!everyBox;scroll=Vector2.zero;}
        }
        // What the day brought, in three or four lines, and how far the target is. d: the receipt.
        void DaySums(Company b,Receipt d,Rect a)
        {
            int stale=d.GradeLossCents,lost=d.OnTimeValue-d.Gross; // Cents lost while the fish lay warm. Dollars lost by coming late or sinking.
            int lines=2+(stale>0?1:0)+(lost>0?1:0);
            var card=new Rect(a.x,a.y,a.width,34+lines*36);
            MenuLook.Box(card,MenuLook.Card,14);
            float y=card.y+14;
            void Sum(string name,string value,Color c,int size=21){MenuLook.Pair(new Rect(card.x+22,y,card.width-44,34),name,value,c,size);y+=36;}
            Sum($"{d.Deposited} landed, at fresh prices",Cents(d.FreshCents),MenuLook.Cream);
            if(stale>0)Sum("Lost while it was not on ice",Cents(-stale),MenuLook.Bad);
            if(lost>0)Sum(d.Disaster!=Loss.None?"Lost with the catch":"Lost by coming home late",Money(-lost),MenuLook.Bad);
            MenuLook.Fill(new Rect(card.x+22,y,card.width-44,2),MenuLook.Line);y+=4;
            Sum("Sold",Money(d.Gross),MenuLook.Gold,28);
            card=new Rect(a.x,card.yMax+14,a.width,116);
            MenuLook.Box(card,MenuLook.Card,14);
            MenuLook.Head(new Rect(card.x+22,card.y+10,card.width-44,32),$"{Money(b.Banked)} of {Money(b.Target)} for contract {b.Period}",22,MenuLook.Cream);
            Bar(new Rect(card.x+22,card.y+46,card.width-44,20),b.Target>0?b.Banked/(float)b.Target:1);
            int left=b.Contract.Days-b.Days.Count; // Days still to fish.
            MenuLook.Say(new Rect(card.x+22,card.y+74,card.width-44,28),b.Owed==0?"Target reached":left<=0?$"{Money(b.Owed)} short":$"{Money(b.Owed)} to go, with {left} day{(left==1?"":"s")} left",MenuLook.Soft);
        }
        // Every box of the day and what each of the crew learned.
        void BoxList(Company b,Receipt d,Rect a)
        {
            bool wreck=d.Disaster!=Loss.None;
            MenuLook.Box(a,MenuLook.Card,14);
            GUILayout.BeginArea(new Rect(a.x+18,a.y+12,a.width-36,a.height-24));
            scroll=GUILayout.BeginScrollView(scroll);
            void Row(string name,string value){var at=GUILayoutUtility.GetRect(60,30,GUILayout.ExpandWidth(true));MenuLook.Pair(new Rect(at.x,at.y,at.width-8,at.height),name,value,MenuLook.Cream,19);}
            for(int k=0;k<=d.Boxes.Length;k++)
            {
                bool tub=k==d.Boxes.Length;     // The last line is the fish not in a box.
                if(tub && d.LooseCount==0)continue;
                int count=tub?d.LooseCount:d.InBox(k),cents=tub?d.LooseCents:d.Boxes[k];
                Row($"{(tub?"Loose":"Box "+(k+1))}, {count} mackerel, worth {Cents(cents)}",wreck?"Lost":tub && d.Late?"Spoiled":Money(Harbor.Price(cents,d.Late)));
            }
            foreach(var bin in d.Cargo)
            {
                string where=bin.Loose?"Loose":bin.Slot>=CommercialHold.LiveSlot?$"Well {bin.Slot-CommercialHold.LiveSlot+1}":$"Lot {bin.Slot+1}";
                Row($"{where}, {bin.Count} {MenuWords.Fish(bin.Kind).ToLowerInvariant()}, worth {Cents(bin.Cents)}",Money(wreck || bin.Loose && d.Late?0:Harbor.Price(bin.Cents,d.Late)));
            }
            if(d.Escaped>0)Row("Got away",d.Escaped.ToString());
            if(d.Uncollected>0)Row("Left on deck",d.Uncollected.ToString());
            Row("Time at sea",$"{d.Ticks/50/60:00}:{d.Ticks/50%60:00}");
            if(wreck)GUILayout.Label("The tug brought the boat home. Sales from earlier days still count.");
            if(d.Awards.Length>0)MenuLook.Title("Experience");
            for(int i=0;i<d.Awards.Length;i++)Row($"{b.Label(d.Crew[i])}, {Training.Name(d.Awards[i]/1000).ToLowerInvariant()}",$"+{d.Awards[i]%1000} XP");
            GUILayout.EndScrollView();
            GUILayout.EndArea();
        }
        // Who gets what. The captain sets it, checks it and then signs. d: the receipt.
        void Wages(Company b,Receipt d,Rect a)
        {
            bool paid=d.Signer>=0,edit=!paid && b.Seat(Me)==b.Captain,checking=edit && reviewRevision==b.Revision;
            int mine=Array.IndexOf(d.Crew,b.Seat(Me)); // This player's place on the receipt, or -1.
            MenuLook.Head(new Rect(a.x,a.y,a.width,38),paid?"Wages":checking?"Is this right?":"Pay the crew",28,MenuLook.Cream);
            MenuLook.Say(new Rect(a.x+190,a.y,a.width-190,38),paid?$"Signed by {b.Label(d.Signer)}":!edit?$"{b.Label(b.Captain)} sets the wages":checking?"Signing cannot be undone":"0 is allowed",MenuLook.Soft,16,TextAnchor.MiddleRight);
            var amounts=new int[6];
            bool complete=true,high=false;      // Every box has a number. A wage is over the most one person can be paid.
            int sum=0;
            float y=a.y+46;
            for(int j=0;j<d.Crew.Length;j++)
            {
                int i=d.Crew[j];                // Seat in the company.
                var row=new Rect(a.x,y,a.width,52);y+=58;
                MenuLook.Box(row,MenuLook.Card,12);
                MenuLook.Head(new Rect(row.x+16,row.y+4,a.width-250,26),b.Label(i)+(j==mine?"  (you)":""),20,MenuLook.Cream);
                MenuLook.Say(new Rect(row.x+16,row.y+28,a.width-250,22),$"Wallet {Money(b.Members[i].Wallet)}"+(b.Connected(i)?"":", offline"),MenuLook.Soft,15);
                if(!edit){MenuLook.Head(new Rect(row.xMax-216,row.y,200,52),paid?Money(d.Wages[j]):"Not signed",paid?24:18,paid?MenuLook.Gold:MenuLook.Soft,TextAnchor.MiddleRight);continue;}
                bool Read(out int n)=>int.TryParse(wage[j],NumberStyles.None,CultureInfo.InvariantCulture,out n);
                if(!checking)
                {
                    Read(out int now);
                    if(MenuLook.Board(new Rect(row.xMax-216,row.y+6,44,40),"-",MenuLook.Teal,24)){wage[j]=Math.Max(0,now-10).ToString(CultureInfo.InvariantCulture);GUIUtility.keyboardControl=0;}
                    wage[j]=GUI.TextField(new Rect(row.xMax-166,row.y+6,100,40),wage[j],5);
                    if(MenuLook.Board(new Rect(row.xMax-60,row.y+6,44,40),"+",MenuLook.Teal,24)){wage[j]=Math.Min(99999,now+10).ToString(CultureInfo.InvariantCulture);GUIUtility.keyboardControl=0;}
                }
                if(!Read(out amounts[j]))complete=false;
                sum+=amounts[j];high|=b.Trade!=null && amounts[j]>Payday.MaxWage;
                if(checking)MenuLook.Head(new Rect(row.xMax-216,row.y,200,52),Money(amounts[j]),24,MenuLook.Gold,TextAnchor.MiddleRight);
            }
            if(paid)sum=d.Wages.Sum();
            int before=paid?d.Opening+d.Gross:b.Cash,rest=before-sum; // The company's money before the wages, and after them.
            var card=new Rect(a.x,a.yMax-116,a.width,116);
            MenuLook.Box(card,MenuLook.Ink,14);
            MenuLook.Pair(new Rect(card.x+22,card.y+8,card.width-44,30),"Company money",Money(before),MenuLook.Cream);
            MenuLook.Pair(new Rect(card.x+22,card.y+38,card.width-44,30),"Wages",Money(-sum),MenuLook.Bad);
            MenuLook.Fill(new Rect(card.x+22,card.y+70,card.width-44,2),MenuLook.Line);
            MenuLook.Pair(new Rect(card.x+22,card.y+74,card.width-44,38),"Left for the company",Money(rest),rest<0?MenuLook.Bad:MenuLook.Gold,28);
            if(paid)
            {
                if((b.Planning || b.Continue) && MainBoard("NEXT TRIP"))deskTab=Tab.Trip;
                return;
            }
            if(!edit)return;
            string problem=!complete?"Give everyone a wage first.":high?$"The most for one day is {Money(Payday.MaxWage)} each.":rest<0?$"That is {Money(-rest)} more than the company has.":"";
            if(!checking)
            {
                if(MainBoard("CHECK THE WAGES",problem=="",problem))reviewRevision=b.Revision;
                return;
            }
            if(MainBoard($"SIGN AND PAY {Money(sum)}",problem=="",problem!=""?problem:sum==0?"Everyone gets nothing.":rest==0?"This leaves the company empty.":""))
                local.PortRpc(new PortOrder{Action=PortAction.Payroll,Revision=b.Revision,
                    A=amounts[0],B=amounts[1],C=amounts[2],D=amounts[3],E=amounts[4],F=amounts[5]});
            if(SideBoard("CHANGE"))reviewRevision=-1;
        }

        AudioClip bell;
        AudioSource bellSource;
        void Chime()
        {
            if(!bellSource)
            {
                bellSource=eyes.gameObject.AddComponent<AudioSource>();
                bellSource.spatialBlend=0;
                bellSource.playOnAwake=false;
            }
            bellSource.volume=Level(Bus.Alerts);bellSource.pitch=1;bellSource.PlayOneShot(bell);
        }


    }
}
