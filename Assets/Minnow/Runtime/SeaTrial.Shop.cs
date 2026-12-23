using System;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    // The shop tab of the desk: gear and boats on the left, the one picked on the right. The gear stand and the boats for sale on
    // the quay open it too. Core/MenuWords.cs has the words, Core/Commercial.cs the rules.
    public sealed partial class SeaTrial
    {
        // What the shop lists. The Northbound is left out of a build without her model, and gear without a model shows only while it can be bought.
        // b: the company on screen.
        Installation[] Shelf(Company b)=>new[]{Installation.Net,Installation.LineKit,Installation.Heron,Installation.Northbound,Installation.Rack,Installation.Icer}
            .Where(item=>RealFit(item) || item!=Installation.Northbound && b.CounterReady && b.Trade.Offered(b,item)).ToArray();
        void ShopTab(Company b,Rect a)
        {
            if(b.Trade==null)
            {
                MenuLook.Head(new Rect(a.x,a.y,a.width,44),"Nothing on sale here now",32,MenuLook.Cream);
                return;
            }
            var shelf=Shelf(b);
            if(Array.IndexOf(shelf,quoted)<0){quoted=shelf[0];quoteRevision=-1;}
            const float Side=430;               // Width of the column about the picked item.
            float wide=a.width-Side-20,high=Mathf.Min(104,(a.height-12*(shelf.Length-1))/shelf.Length);
            for(int i=0;i<shelf.Length;i++)
            {
                var item=shelf[i];
                var row=new Rect(a.x,a.y+i*(high+12),wide,high);
                if(MenuLook.Pick(row,item==quoted)){quoted=item;quoteRevision=-1;}
                float mid=row.y+high/2;         // Height of the row's middle.
                Tone(seaGlass,out var badge);
                if(Event.current.type==EventType.Repaint)
                    Symbol(item==Installation.Net?DeckIcon.Net:item==Installation.LineKit || item==Installation.Rack?DeckIcon.Hook:item==Installation.Icer?DeckIcon.Ice:DeckIcon.Boat,row.x+50,mid,60,badge,0);
                MenuLook.Head(new Rect(row.x+96,mid-32,wide-270,34),MenuWords.Name(item),26,MenuLook.Cream);
                MenuLook.Say(new Rect(row.x+96,mid+4,wide-270,26),MenuWords.Short(item),MenuLook.Soft);
                string shut=MenuWords.Closed(b,item);  // Why it is not on sale, or null.
                int cost=Commercial.Cost(item);
                bool owned=b.Trade.Owns(item);
                MenuLook.Head(new Rect(row.xMax-184,mid-32,164,34),owned?"Yours":Money(cost),26,owned?MenuLook.Good:shut==null && cost<=b.Cash?MenuLook.Gold:MenuLook.Soft,TextAnchor.MiddleRight);
                if(!owned)MenuLook.Say(new Rect(row.xMax-204,mid+4,184,26),shut??(cost>b.Cash?$"{Money(cost-b.Cash)} short":"You can afford it"),MenuLook.Soft,16,TextAnchor.UpperRight);
            }
            ShopItem(b,quoted,new Rect(a.xMax-Side,a.y,Side,a.height));
        }
        // Everything about one item, with the board that buys it. The captain presses twice, as a purchase is final.
        void ShopItem(Company b,Installation item,Rect a)
        {
            MenuLook.Box(a,MenuLook.Ink,16);
            float x=a.x+24,y=a.y+18,room=a.width-48;
            void Text(string text,Color c){if(text=="")return;float high=MenuLook.SayHeight(text,room);MenuLook.Say(new Rect(x,y,room,high),text,c);y+=high+12;}
            MenuLook.Head(new Rect(x,y,room,42),MenuWords.Name(item),32,MenuLook.Cream);y+=50;
            Text(MenuWords.About(item),MenuLook.Cream);
            Text(MenuWords.Prices(item),MenuLook.Gold);
            bool owned=b.Trade.Owns(item),big=item is Installation.Heron or Installation.Northbound;
            var next=BoatFor(b,b.Rail);         // The boat that goes out next.
            if(!big)Text(item is Installation.Net or Installation.LineKit?"Fits Tin Minnow only. It is on her for the next trip.":"",MenuLook.Soft);
            else if(owned)Text(next==(item==Installation.Heron?Boat.BlueHeron:Boat.Northbound)?"She sails on the next trip.":"She stays in port on the next trip.",MenuLook.Soft);
            else
            {
                Text(b.Trade.Owns(item==Installation.Heron?Installation.Northbound:Installation.Heron)?"With both boats, you pick one for each trip.":"She sails from the next trip.",MenuLook.Soft);
                if(item==Installation.Heron)Text("Tin Minnow's net and longline kit do not fit her.",MenuLook.Soft);
                else if(b.Trade.Offered(b,item))Text(NoCrab(b),MenuLook.Gold); // Without the Heron she sails on the very next trip, even under a contract for other fish.
            }
            foreach(var order in b.Trade.Orders)if(order.Item==item)Text($"Bought by {b.Label(order.Signer)} for {Money(order.Price)}.",MenuLook.Soft);
            // Looking costs nothing and changes nothing for the others. The desk closes so the player sees the boat.
            var kit=item==Installation.Net?RailKit.Net:item==Installation.LineKit?RailKit.Longline:RailKit.None;
            if(kit!=RailKit.None && !Deck.Big && MenuLook.Board(new Rect(x,a.yMax-62,room,44),tryKit==kit?"TAKE IT OFF THE BOAT AGAIN":"SEE IT ON THE BOAT",MenuLook.Teal,18))
            {
                tryKit=tryKit==kit?RailKit.None:kit;
                if(tryKit!=RailKit.None)OpenDesk(Stop.None);
            }
            string shut=MenuWords.Closed(b,item);
            if(shut!=null)return;
            int cost=Commercial.Cost(item);
            MenuLook.Pair(new Rect(x,a.yMax-106,room,34),"Company money after",Money(b.Cash-cost),cost>b.Cash?MenuLook.Bad:MenuLook.Gold,24);
            string why=b.Seat(Me)!=b.Captain?"The captain buys for the company.":cost>b.Cash?$"You need {Money(cost-b.Cash)} more.":"";
            if(quoteRevision!=b.Revision)
            {
                if(MainBoard($"BUY FOR {Money(cost)}",why=="",why))quoteRevision=b.Revision;
                return;
            }
            if(MainBoard($"YES, PAY {Money(cost)}",why=="",why==""?"You cannot sell it again.":why))
            {
                local.PortRpc(new PortOrder{Action=PortAction.Install,Revision=quoteRevision,Trip=b.Generation,Seat=(int)item,A=cost});
                quoteRevision=-1;
            }
            if(SideBoard("NO"))quoteRevision=-1;
        }
    }
}
