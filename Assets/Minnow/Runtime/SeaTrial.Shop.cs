using System;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    // The shop tab of the desk: a catalogue with one page of upgrades, and one full-screen ad for each other item. The gear stand and the boats for sale on the quay open
    // it too. The pictures are drawn without a price, so the prices and the button are always the game's own.
    // Core/MenuWords.cs has the words, Core/Commercial.cs the rules. Guide: Docs/Menus.md.
    public sealed partial class SeaTrial
    {
        // Colours of an ad: the ground of its boxes, their edge, their words and prices, and the button.
        readonly struct AdPaint
        {
            public readonly Color Ground,Edge,Words,Price,Button;
            public AdPaint(int ground,int edge,int words,int price,int button)
            {Ground=PaperLook.Hex(ground);Edge=PaperLook.Hex(edge);Words=PaperLook.Hex(words);Price=PaperLook.Hex(price);Button=PaperLook.Hex(button);}
        }
        static AdPaint PaintOf(Installation item)=>item switch
        {
            Installation.Net=>new AdPaint(0x4A1710,0xF3BB45,0xFFF0CF,0xF3BB45,0xC4481F),
            Installation.LineKit=>new AdPaint(0x0A1212,0xFF6A2C,0xF2F6E6,0xE4F58A,0xD8420F),
            Installation.Gillnet=>new AdPaint(0x12332E,0x9FD9C4,0xEFF7EE,0xF6D35F,0x2F7F6B),
            Installation.Heron=>new AdPaint(0x0D2A45,0xF7E6B5,0xF7E6B5,0xF6C65B,0xC24A2C),
            Installation.Northbound=>new AdPaint(0x17130F,0xEFE2C6,0xEFE2C6,0xFFFFFF,0xD9281E),
            _=>new AdPaint(0xFFFDF3,0x2C2A27,0x2C2A27,0xB5264F,0xB5264F)
        };
        const float AdWide=2240,AdHigh=1136;    // Size of an ad's picture, page units. Its middle 1600 by 834 is the part every screen shows.

        const Installation Upgrades=Installation.Winch2; // Stands for the page of upgrades, which has all of them.
        // What the shop lists. The Northbound is left out of a build without her model, and gear without a model shows only while it can be bought.
        // b: the company on screen.
        Installation[] Shelf(Company b)=>new[]{Upgrades,Installation.Net,Installation.LineKit,Installation.Gillnet,Installation.Heron,Installation.Northbound,Installation.Rack,Installation.Icer}
            .Where(item=>RealFit(item) || item!=Installation.Northbound && b.CounterReady && b.Trade.Offered(b,item)).ToArray();
        void ShopPage(Company b)
        {
            if(b.Trade==null)
            {
                var slip=new Rect(left+500,300,600,150);
                PaperLook.Sheet(slip,PaperLook.White);
                PaperLook.Say(slip,"The shop opens after contract 1",38,PaperLook.Ink,PaperLook.Type.Plain,TextAnchor.MiddleCenter);
                return;
            }
            var shelf=Shelf(b);
            int at=Array.IndexOf(shelf,Upgrade.Of(quoted)==null?quoted:Upgrades); // The open page.
            if(at<0){quoted=shelf[at=0];quoteRevision=-1;}
            if(shelf[at]==Upgrades)UpgradePage(b);else Ad(b,quoted);
            // Turns the page. step: -1 back, 1 on.
            void Turn(int step,string mark,float x)
            {
                if(at+step<0 || at+step>=shelf.Length)return;
                var tab=new Rect(x,394,60,116);
                PaperLook.Fill(tab,PaperLook.Ink);
                PaperLook.Say(tab,mark,80,tab.Contains(Event.current.mousePosition)?PaperLook.Note:PaperLook.Sand,PaperLook.Type.Plain,TextAnchor.MiddleCenter);
                if(!GUI.Button(tab,GUIContent.none,GUIStyle.none))return;
                quoted=shelf[at+step];quoteRevision=-1;
            }
            Turn(-1,"<",0);Turn(1,">",pageWide-60);
        }
        // A sheet for each upgrade. The first step of every part is above its second. b: the company.
        void UpgradePage(Company b)
        {
            PaperLook.Fill(new Rect(0,0,pageWide,pageHigh),PaperLook.Kraft);
            PaperLook.Say(new Rect(left+76,TopBar+20,1448,80),"Better gear for every boat",60,PaperLook.Ink,PaperLook.Type.Slab,TextAnchor.MiddleCenter);
            foreach(var u in Upgrade.All)
            {
                var sheet=new Rect(left+76+(int)u.Part*366,TopBar+114+(u.Step-1)*350,350,330);
                var paint=PaintOf(u.Item);
                PaperLook.Sheet(sheet,paint.Ground);
                PaperLook.Say(new Rect(sheet.x+20,sheet.y+16,310,52),u.Name,31,paint.Words,PaperLook.Type.Slab);
                PaperLook.Lines(new Rect(sheet.x+20,sheet.y+80,310,100),u.Effect,30,paint.Words);
                PaperLook.Say(new Rect(sheet.x+20,sheet.y+180,310,56),Money(u.Price),46,PaperLook.Green,PaperLook.Type.Slab);
                if(BuyButton(b,u.Item,new Rect(sheet.x+20,sheet.y+244,310,70),paint))
                    PaperLook.Say(new Rect(sheet.x+20,sheet.y+180,310,56),"No refunds",28,paint.Words,PaperLook.Type.Plain,TextAnchor.MiddleRight);
            }
        }
        void Ad(Company b,Installation item)
        {
            var paint=PaintOf(item);
            var picture=MenuPicture("MenuAd-"+item);
            if(picture)
            {
                // Larger than its own size only on a screen with a shape the picture does not cover.
                float scale=Mathf.Max(1,Mathf.Max(pageWide/AdWide,(pageHigh-TopBar)/AdHigh));
                GUI.DrawTexture(new Rect((pageWide-AdWide*scale)/2,TopBar,AdWide*scale,AdHigh*scale),picture);
            }
            else
            {
                PaperLook.Fill(new Rect(0,0,pageWide,pageHigh),PaperLook.Card);
                PaperLook.Say(new Rect(left+80,180,1440,240),Loud(MenuWords.Name(item)),190,PaperLook.Ink,PaperLook.Type.Slab,TextAnchor.MiddleCenter);
            }
            // What it catches, with the prices. Between the days of a contract they are its own, and else those of the next one.
            byte list=b.Continue?Prices.Now:b.Contract.List;
            var fish=MenuWords.Catches(item);
            // Three fish beside a high price are drawn smaller, so the two boxes never touch.
            float room=1600-2*76-24-30-316-PaperLook.Width(Money(Commercial.Cost(item)),82,PaperLook.Type.Slab); // Left for the fish by the price in Till.
            float k=Mathf.Min(1,room/(318*Mathf.Max(1,fish.Length))),wide=318*k; // Size against the full one, and the width of one fish.
            var box=new Rect(left+76,pageHigh-36-102*k,fish.Length*wide+30,102*k);
            if(fish.Length>0){PaperLook.Fill(box,paint.Ground);PaperLook.Frame(box,paint.Edge,5);}
            for(int i=0;i<fish.Length;i++)
            {
                float x=box.x+20+i*wide;         // Left edge of this fish.
                PaintFish(new Rect(x,box.y+14*k,150*k,75*k),fish[i]);
                PaperLook.Say(new Rect(x+160*k,box.y+12*k,150*k,32*k),MenuWords.Fish(fish[i]),Mathf.RoundToInt(30*k),paint.Words);
                PaperLook.Say(new Rect(x+160*k,box.y+44*k,150*k,46*k),Cents(Prices.Of(fish[i],list)/Prices.Pack(fish[i],list)),Mathf.RoundToInt(40*k),paint.Price,PaperLook.Type.Slab);
            }
            Till(b,item,paint);
        }
        // The button that buys an item, or why it is not on sale. The captain presses twice, as a purchase is final.
        // spot: where it goes. Returns whether it was pressed once and now asks.
        bool BuyButton(Company b,Installation item,Rect spot,AdPaint paint)
        {
            int cost=Commercial.Cost(item);
            string shut=MenuWords.Closed(b,item);  // Why it is not on sale, or null.
            bool captain=b.Seat(Me)==b.Captain,asked=shut==null && quoted==item && quoteRevision==b.Revision; // asked: pressed once.
            string why=shut??(cost>b.Cash?Money(cost-b.Cash)+" short":captain?null:b.Members[b.Captain].Name+" buys");
            if(b.Trade.Owns(item))PaperLook.Stamp(spot.center,"YOURS",44,paint.Edge);
            else if(why!=null)PaperLook.Lines(spot,why,34,paint.Words,TextAnchor.MiddleCenter);
            else if(Apart(PaperLook.Button(spot,asked?"SURE?":"BUY",52,paint.Button)))
            {
                if(asked)local.PortRpc(new PortOrder{Action=PortAction.Install,Revision=quoteRevision,Trip=b.Generation,Seat=(int)item,A=cost});
                quoted=item;quoteRevision=asked?-1:b.Revision;
            }
            return asked && why==null;
        }
        // The price and the button of an ad.
        void Till(Company b,Installation item,AdPaint paint)
        {
            string price=Money(Commercial.Cost(item)),shut=MenuWords.Closed(b,item);  // shut: why it is not on sale, or null.
            float room=PaperLook.Width(price,82,PaperLook.Type.Slab); // Width of the price.
            var box=new Rect(left+1600-76-room-316,pageHigh-164,room+316,128);
            PaperLook.Fill(box,paint.Ground);PaperLook.Frame(box,paint.Edge,6);
            PaperLook.Say(new Rect(box.x+30,box.y,room+4,128),price,82,paint.Price,PaperLook.Type.Slab);
            bool asked=BuyButton(b,item,new Rect(box.xMax-252,box.y+22,228,84),paint);
            float y=box.y-60;                   // Where the next thing over the price goes.
            void Slip(string text)
            {
                var at=new Rect(box.x,y,box.width,48);y-=56;
                PaperLook.Fill(at,PaperLook.Note);PaperLook.Say(new Rect(at.x+14,y+56,at.width-28,48),text,28,PaperLook.Ink,PaperLook.Type.Plain,TextAnchor.MiddleCenter);
            }
            if(asked)
            {
                Slip("No refunds");
                // Neither big boat ever carries Tin Minnow's kits, which matters only to a company that has one.
                var kits=b.Trade.Kits.ToArray();
                if(item is Installation.Heron or Installation.Northbound && kits.Length>0)Slip($"Your {(kits.Length>1?"nets and lines":KitName(kits[0]))} won't fit her");
            }
            if(item==Installation.Northbound && shut==null && NoCrab(b) is var bare && bare!="")Slip(bare); // Without the Heron she sails on the very next trip.
            // Looking costs nothing and changes nothing for the others. The desk closes so the player sees the boat.
            var kit=item==Installation.Net?RailKit.Net:item==Installation.LineKit?RailKit.Longline:item==Installation.Gillnet?RailKit.Gill:RailKit.None;
            if(kit==RailKit.None || Deck.Big || !PaperLook.Button(new Rect(box.x,y,box.width,48),tryKit==kit?"TAKE IT OFF THE BOAT":"TRY IT ON THE BOAT",28))return;
            tryKit=tryKit==kit?RailKit.None:kit;
            if(tryKit!=RailKit.None)OpenDesk(Stop.None);
        }
    }
}
