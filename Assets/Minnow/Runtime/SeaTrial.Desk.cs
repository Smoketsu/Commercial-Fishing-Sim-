using System;
using System.Globalization;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    // The desk between trips. A bar of tabs at the top and one page of paper under it, on a table or on the sea chart of the job. PaperLook.cs holds
    // the look and Core/MenuWords.cs the words. This file has the bar, the crew and what the pages share. The others are in
    // SeaTrial.Jobs.cs, SeaTrial.Shop.cs, SeaTrial.Outfit.cs (training) and SeaTrial.Wages.cs. Guide: Docs/Menus.md.
    public sealed partial class SeaTrial
    {
        enum Tab { Trip, Shop, Crew, Training, Pay }
        static readonly string[] tabNames={"TRIP","SHOP","CREW","TRAINING","PAY"}; // In the order of Tab.
        const float PageWide=1600,PageHigh=900; // Size every page is laid out for, page units. A wider or taller screen shows more chart around it.
        const float TopBar=66;                  // Height of the bar with the tabs, page units.
        readonly string[] wage=new string[6];   // What the captain typed for each of the crew on the receipt.
        Tab deskTab;                            // The open tab.
        TripStage deskStage;                    // Stage of the company when the first tab was last picked for the player.
        int offer;                              // Job picked on the trip tab.
        int page=-1,reviewRevision=-1;          // Receipt on screen, -1 for the newest. Company revision the wages were checked at, or -1.
        bool everyBox;                          // The receipt lists every box instead of the sums.
        const float SaleSeconds=.85f;           // How long H is held to sell.
        int quoteRevision=-1;                   // Company revision at which the captain asked to buy, or -1.
        Installation quoted;                    // The item on the open page of the shop.
        float saleHeld;                         // How long H has been held, seconds.
        bool inDesk;                            // The crew is in port, as of the last frame.
        Vector2 scroll;                         // Of the list of boxes.
        float pageWide,pageHigh,left;           // Size of the screen in page units, and where the middle 1600 of it start.
        const float ClickGap=.5f;                  // Seconds after a press before a button that ends or buys something takes another one. After a purchase the dearer gear is on the same button.
        float finalAt=-9;                     // When such a button last took a press.
        float leaveAsked=-9;                    // When the leave button was pressed once. It asks again before it leaves.
        void ResetDesk()
        {
            saleHeld=0;reviewRevision=-1;quoteRevision=-1;page=-1;offer=0;everyBox=false;scroll=Vector2.zero;
            deskStage=default;deskTab=Tab.Trip;
            for(int i=0;i<6;i++) wage[i]=""; // Empty, so nobody signs a wage that was never written.
        }
        // Passes a press on, unless it is the second half of a double click. For buttons that change their meaning in the same place.
        bool Apart(bool pressed)
        {
            if(!pressed || Time.unscaledTime-finalAt<ClickGap)return false;
            finalAt=Time.unscaledTime;return true;
        }
        // The name of a crew member, with their seat when somebody else has the same one. seat: in the company.
        static string CrewName(Company b,int seat)=>b.Members.Count(m=>m.Name==b.Members[seat].Name)>1?b.Label(seat):b.Members[seat].Name;
        void Request(PortAction action,int target=-1,int a=0)
        {
            local.PortRpc(new PortOrder{Action=action,Seat=target,A=a,Revision=board.Revision,Trip=board.Generation,Lines=board.Lines});
        }

        bool DeskInput()
        {
            if(AtPier!=inDesk)
            {
                inDesk=AtPier;ashore=false;tryKit=RailKit.None;menu=voiceSettings=false;EndGrip();jump=false;leaveAsked=-9;
                if(inDesk) {Unlock();if(board!=null)FirstTab(board);}
                else {Lock();yaw=pitch=0;wasLocal=true;atHelm=exterior=false;PutAwayDesk();}
            }
            return inDesk;
        }
        // Lets go of the pictures only the desk shows.
        void PutAwayDesk()
        {
            seaChart.Drop();stampChart.Drop();
            foreach(var shot in mugshots.Values)if(shot){shot.Release();Destroy(shot);}
            mugshots.Clear();
        }
        // Opens the tab with the next thing to do. b: the company.
        void FirstTab(Company b)
        {
            deskStage=b.Stage;deskTab=b.Stage==TripStage.Settlement?Tab.Pay:Tab.Trip;
            offer=0;page=-1;quoteRevision=-1;everyBox=false;
        }
        static string Money(int dollars)=>(dollars<0?"-$":"$")+Math.Abs(dollars).ToString("N0",CultureInfo.InvariantCulture);
        static string Cents(int cents)=>cents%100==0?Money(cents/100):(cents<0?"-$":"$")+(Math.Abs(cents)/100f).ToString("N2",CultureInfo.InvariantCulture);
        static string Days(int n)=>n==1?"1 day":n+" days";
        static string Loud(string text)=>text.ToUpperInvariant();

        void Desk()
        {
            var b=board;
            var old=GUI.matrix;                 // Put back at the end.
            float s=Mathf.Min(Screen.width/PageWide,Screen.height/PageHigh); // Pixels to a page unit.
            GUI.matrix=Matrix4x4.Scale(new Vector3(s,s,1));
            GUI.skin=MenuLook.Skin;             // For the scroll bars and the voice settings.
            pageWide=Screen.width/s;pageHigh=Screen.height/s;left=(pageWide-PageWide)/2;
            if(b.Stage!=deskStage)FirstTab(b);
            string tip=DeskTip();               // Next step for a new player, or null. Counts the steps, so it runs on every tab.
            bool frozen=latest.DayClock==-2 || company!=null && company.Frozen; // The save failed, and nothing else works until it is retried.
            if(deskTab==Tab.Trip && !frozen)PaintTable();
            else if(deskTab!=Tab.Shop || b.Trade==null || frozen)PaintChart(b.Continue?b.Offers()[Mathf.Clamp(offer,0,2)]:b.Contract);
            if(frozen)SaveFailed();
            else switch(deskTab)
            {
                case Tab.Trip:JobsPage(b,tip);break;
                case Tab.Shop:ShopPage(b);break;
                case Tab.Crew:CrewPage(b);break;
                case Tab.Training:TrainingPage(b);break;
                case Tab.Pay:PayPage(b);break;
            }
            DeskBar(b,frozen);
            GUI.matrix=old;
        }
        // The tabs and the way out on the left. The company's money, the join code and leaving on the right.
        void DeskBar(Company b,bool frozen)
        {
            PaperLook.Fill(new Rect(0,0,pageWide,TopBar),PaperLook.Ink);
            float x=24;                         // Left edge of the next tab.
            // text: the tab's name. open: it is the page on screen.
            bool Tag(string text,bool open)
            {
                var at=new Rect(x,3,PaperLook.Width(text,34)+44,TopBar-6);x=at.xMax+6;
                bool hot=at.Contains(Event.current.mousePosition);
                if(open)PaperLook.Fill(at,PaperLook.Sand);
                PaperLook.Say(at,text,34,open?PaperLook.Ink:hot?PaperLook.Note:PaperLook.Sand,PaperLook.Type.Plain,TextAnchor.MiddleCenter);
                return GUI.Button(at,GUIContent.none,GUIStyle.none);
            }
            if(!frozen)
            {
                for(int i=0;i<tabNames.Length;i++)
                    if(Tag(tabNames[i],(Tab)i==deskTab))
                    {deskTab=(Tab)i;quoteRevision=-1;reviewRevision=-1;leaveAsked=-9;voiceSettings=false;GUIUtility.keyboardControl=0;}
                PaperLook.Fill(new Rect(x+8,14,2,TopBar-28),PaperLook.Faint);x+=18;
                if(Tag("WALK THE QUAY  (ESC)",false))OpenDesk(Stop.None);
            }
            float right=pageWide-24;            // Where the next thing ends.
            string money=Money(b.Cash);
            float wide=PaperLook.Width(money,44);
            PaperLook.Say(new Rect(right-wide-4,0,wide+4,TopBar),money,44,PaperLook.Sand,PaperLook.Type.Plain,TextAnchor.MiddleRight);
            right-=wide+28;
            bool sure=Time.unscaledTime-leaveAsked<4; // Pressed once, not long ago.
            if(Apart(PaperLook.Button(new Rect(right-104,13,104,40),sure?"REALLY?":"LEAVE",24,sure?PaperLook.Crimson:PaperLook.Faint)))
            {
                if(sure){leaveAsked=-9;net.Shutdown();}else leaveAsked=Time.unscaledTime;
            }
            right-=120;
            if(joinCode=="" || !net.IsHost || right-x<220)return;
            if(PaperLook.Button(new Rect(right-80,13,80,40),"COPY",24,PaperLook.Faint))GUIUtility.systemCopyBuffer=joinCode;
            PaperLook.Say(new Rect(x,0,right-92-x,TopBar),"CODE "+joinCode,30,PaperLook.Sand,PaperLook.Type.Plain,TextAnchor.MiddleRight);
        }
        // The one crimson button, at the bottom right. note: why it cannot be pressed, or something to know first.
        // beside: the note lies at the left of the button instead of above it, where a small postcard can be pressed.
        bool MainButton(string text,bool on=true,string note="",bool beside=false)
        {
            var at=new Rect(left+1180,pageHigh-106,388,80);
            if(note!="")
            {
                float wide=beside?Mathf.Min(PaperLook.Width(note,24)+32,250):at.width; // Width of the slip with the note.
                float high=PaperLook.High(note,wide-28,24)+14; // Height of it.
                var slip=beside?new Rect(at.x-8-wide,at.y+2,wide,high):new Rect(at.x,at.y-high-8,wide,high);
                PaperLook.Sheet(slip,PaperLook.Note);
                PaperLook.Lines(new Rect(slip.x+14,slip.y,slip.width-28,high),note,24,PaperLook.Ink,TextAnchor.MiddleLeft);
            }
            PaperLook.Sheet(at,PaperLook.Crimson);
            return Apart(PaperLook.Button(at,text,46,PaperLook.Crimson,on));
        }
        void SaveFailed()
        {
            var a=new Rect(left+400,260,800,300);
            PaperLook.Sheet(a,PaperLook.White);
            PaperLook.Say(new Rect(a.x+36,a.y+28,a.width-72,60),"The game could not be saved",44,PaperLook.Crimson,PaperLook.Type.Slab);
            PaperLook.Lines(new Rect(a.x+36,a.y+104,a.width-72,170),"Nothing is lost. "+(net.IsHost?"Play waits until you try again.\n"+(company?.Error??""):"Play waits until the host tries again."),28,PaperLook.Ink);
            if(net.IsHost && MainButton("TRY AGAIN"))Request(PortAction.Retry);
        }

        // One card for each of the crew: their picture, their wallet and their rank. A player alone also picks a deckhand here, see HireCard.
        void CrewPage(Company b)
        {
            var aboard=Enumerable.Range(0,b.Members.Count).Where(b.Connected).ToArray(); // Seats with a player in them.
            bool code=b.Online<6 && joinCode!="" && net.IsHost; // Room for a card with the join code.
            int hands=b.Alone && (b.Planning || b.Continue)?Deckhand.ForHire.Length:0; // Cards of those who can be hired, for a player alone.
            int cards=aboard.Length+hands+(code?1:0);
            float step=Mathf.Min(384,1540f/Mathf.Max(1,cards)),scale=Mathf.Min(1,step/372); // From one card to the next, and the size of a card.
            float x=left+800-step*cards/2+(step-350*scale)/2;
            for(int k=0;k<cards;k++,x+=step)
            {
                var card=new Rect(x,120+k%2*26,350,590); // At full size. Turned makes it smaller from its top left corner.
                using(new PaperLook.Turned(card.position,k%2==0?-1.4f:1.2f,scale))
                {
                    PaperLook.Sheet(card,PaperLook.Card);
                    if(k<aboard.Length)CrewCard(b,aboard[k],card);
                    else if(k<aboard.Length+hands)HireCard(Deckhand.ForHire[k-aboard.Length],card,!voiceSettings);
                    else
                    {
                        PaperLook.Frame(new Rect(card.x+18,card.y+18,314,554),PaperLook.Faint,3);
                        PaperLook.Say(new Rect(card.x+30,card.y+190,290,60),"JOIN CODE",40,PaperLook.Ink,PaperLook.Type.Slab,TextAnchor.MiddleCenter);
                        PaperLook.Say(new Rect(card.x+30,card.y+260,290,80),joinCode,64,PaperLook.Crimson,PaperLook.Type.Plain,TextAnchor.MiddleCenter);
                    }
                }
            }
            // The microphone, and whether the crew may shove each other.
            var strip=new Rect(left+40,pageHigh-86,1100,60);
            PaperLook.Sheet(strip,PaperLook.White);
            if(PaperLook.Button(new Rect(strip.x+8,strip.y+8,230,44),"MICROPHONE",26))voiceSettings=!voiceSettings;
            PaperLook.Say(new Rect(strip.x+260,strip.y,560,60),VoiceLine(),26,PaperLook.Ink);
            PaperLook.Say(new Rect(strip.x+830,strip.y,250,60),latest.Pranks==0?"Pranks off":"Pranks on",26,PaperLook.Ink,PaperLook.Type.Plain,TextAnchor.MiddleRight);
            if(!voiceSettings)return;
            var panel=new Rect(left+40,pageHigh-706,560,606); // Voice settings look the same here and in the menu at sea.
            MenuLook.Box(panel,MenuLook.Panel,16);
            MenuLook.Area(new Rect(panel.x+22,panel.y+16,panel.width-44,panel.height-32));
            VoiceControls();
            GUILayout.EndArea();
        }
        // seat: in the company. card: where, at full size.
        void CrewCard(Company b,int seat,Rect card)
        {
            var who=b.Members[seat];
            var photo=new Rect(card.x+18,card.y+18,314,290);
            var shot=Mugshot(who.Peer,seat);
            if(shot)PaperLook.Print(photo,shot,PaperLook.Card,ScaleMode.ScaleAndCrop);
            else // An empty wall with height lines until the picture is taken. Under it, the wall would show as a thin line around it.
            {
                PaperLook.Fill(photo,PaperLook.Hex(0xCFD8DA));
                for(int i=0;i<6;i++)PaperLook.Fill(new Rect(photo.x,photo.y+20+i*46,photo.width,2),PaperLook.Hex(0x8A97A0));
            }
            float money=PaperLook.Width(Money(who.Wallet),38);
            PaperLook.Say(new Rect(card.x+22,card.y+316,296-money,60),Loud(CrewName(b,seat)),46,PaperLook.Ink,PaperLook.Type.Slab);
            PaperLook.Say(new Rect(card.x+328-money,card.y+316,money+2,60),Money(who.Wallet),38,PaperLook.Green,PaperLook.Type.Plain,TextAnchor.MiddleRight);
            string rank=seat==b.Captain?"CAPTAIN":seat==b.Mate?"MATE":"";
            if(rank!="")PaperLook.Stamp(new Vector2(card.x+150,card.y+426),rank,38,PaperLook.Crimson);
            bool open=b.Planning || b.Continue; // Officers may be changed.
            if(!net.IsHost || seat==b.Captain || b.Finished && !b.Continue || !open && Array.IndexOf(b.Last.Crew,seat)<0)return;
            bool free=!voiceSettings;           // The microphone panel lies over the cards, and must keep its clicks.
            // While wages wait, the captain can only be replaced once they have gone.
            if((open || !b.Connected(b.Captain)) && PaperLook.Button(new Rect(card.x+22,card.y+(rank==""?410:506),306,58),"MAKE CAPTAIN",30,on:free))Request(PortAction.Captain,seat);
            if(open && rank=="" && PaperLook.Button(new Rect(card.x+22,card.y+482,306,58),"MAKE MATE",30,on:free))Request(PortAction.Mate,seat);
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
