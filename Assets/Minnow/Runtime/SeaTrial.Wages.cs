using System;
using System.Globalization;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    // The pay tab of the desk: the receipt of a day on the left, and an envelope of cash for each of the crew who sailed.
    // Core/Payday.cs has the rules. Guide: Docs/Menus.md.
    public sealed partial class SeaTrial
    {
        void PayPage(Company b)
        {
            int settled=b.Days.Count-(b.Stage==TripStage.Replay || b.Stage==TripStage.Sailing?1:0); // Days with a receipt.
            if(settled<=0)
            {
                var none=new Rect(left+500,300,600,150);
                PaperLook.Sheet(none,PaperLook.White);
                PaperLook.Say(none,"No receipts yet",44,PaperLook.Ink,PaperLook.Type.Slab,TextAnchor.MiddleCenter);
                return;
            }
            int shown=page<0?settled-1:Math.Min(page,settled-1); // Day on screen, from 0.
            for(int i=0;settled>1 && i<settled;i++)
                if(PaperLook.Button(new Rect(left+40+i*104,TopBar+18,98,42),"DAY "+(i+1),24,i==shown?PaperLook.Ink:(Color?)null))
                {page=shown=i;scroll=Vector2.zero;reviewRevision=-1;}
            var d=b.Days[shown];
            var sheet=new Rect(left+40,TopBar+76,430,pageHigh-TopBar-186);
            PaperLook.Sheet(sheet,PaperLook.White);
            string result=d.Disaster==Loss.Flood?"The boat sank":d.Disaster==Loss.Wipe?"Nobody left aboard":d.Late?"Late, half price":"On time";
            PaperLook.Say(new Rect(sheet.x+24,sheet.y+16,180,54),"Day "+d.Day,44,PaperLook.Ink,PaperLook.Type.Slab);
            PaperLook.Say(new Rect(sheet.x+200,sheet.y+16,206,54),result,30,d.Disaster!=Loss.None || d.Late?PaperLook.Crimson:PaperLook.Green,PaperLook.Type.Plain,TextAnchor.MiddleRight);
            var room=new Rect(sheet.x+24,sheet.y+84,382,sheet.height-160); // For the sums or the boxes.
            if(everyBox)BoxList(b,d,room);else DaySums(b,d,room);
            if(PaperLook.Button(new Rect(sheet.x+24,sheet.yMax-64,382,46),everyBox?"THE SUMS":"EVERY BOX",26)){everyBox=!everyBox;scroll=Vector2.zero;}
            Envelopes(b,d);
        }
        // A name on the left and a value on the right of one line.
        static void Entry(Rect at,string name,string value,Color c,int size=28)
        {
            float wide=PaperLook.Width(value,size); // Of the value.
            PaperLook.Say(new Rect(at.x,at.y,at.width-wide-12,at.height),name,size,PaperLook.Ink);
            PaperLook.Say(new Rect(at.xMax-wide-4,at.y,wide+4,at.height),value,size,c,PaperLook.Type.Plain,TextAnchor.MiddleRight);
        }
        // What the day brought, in three or four lines, and how far the target is. d: the receipt.
        void DaySums(Company b,Receipt d,Rect a)
        {
            int stale=d.GradeLossCents,lost=d.OnTimeValue-d.Gross; // Cents lost while the fish lay warm. Dollars lost by coming late or sinking.
            float y=a.y;                        // Top of the next line.
            void Sum(string name,string value,Color c,int size=28){Entry(new Rect(a.x,y,a.width,42),name,value,c,size);y+=44;}
            Sum("Landed",Cents(d.FreshCents),PaperLook.Ink);
            if(stale>0)Sum(d.Cargo.Any(x=>CommercialHold.Live(x.Kind))?"Lost freshness":"Not iced in time",Cents(-stale),PaperLook.Crimson);
            if(lost>0)Sum(d.Disaster!=Loss.None?"Lost at sea":"Late",Money(-lost),PaperLook.Crimson);
            PaperLook.Fill(new Rect(a.x,y+4,a.width,3),PaperLook.Ink);y+=12;
            Sum("Sold",Money(d.Gross),PaperLook.Green,44);
            if(d.Hand!=Hire.None)Sum($"{Deckhand.Terms(d.Hand).Name}, {Deckhand.Terms(d.Hand).Share}%",Money(-d.HandPay),PaperLook.Crimson);
            y+=30;
            PaperLook.Bar(new Rect(a.x,y,a.width,26),b.Target>0?b.Banked/(float)b.Target:1);y+=34;
            int days=b.Contract.Days-b.Days.Count; // Days still to fish.
            Sum($"{Money(b.Banked)} of {Money(b.Target)}",days<=0?"":Days(days)+" left",PaperLook.Ink);
            if(d.Other>0)Sum("Other fish, not counted",Money(d.Other),PaperLook.Ink);
            if(b.Owed==0)Sum("Target made","",PaperLook.Green);
        }
        // Every box of the day and what each of the crew learned.
        void BoxList(Company b,Receipt d,Rect a)
        {
            bool wreck=d.Disaster!=Loss.None;
            // n: pieces of the catch, which may be of several kinds, so their animals can't be counted. In old contracts nearly every piece was one fish.
            string Pieces(int n)=>b.Contract.List==Prices.First?n.ToString():n==1?"1 piece":n+" pieces";
            GUILayout.BeginArea(a);
            scroll=GUILayout.BeginScrollView(scroll);
            void Row(string name,string value){var at=GUILayoutUtility.GetRect(60,32,GUILayout.ExpandWidth(true));Entry(new Rect(at.x,at.y,at.width-8,at.height),name,value,PaperLook.Ink,24);}
            for(int k=0;k<=d.Boxes.Length;k++)
            {
                bool tub=k==d.Boxes.Length;     // The last line is the fish not in a box.
                if(tub && d.LooseCount==0)continue;
                int count=tub?d.LooseCount:d.InBox(k),cents=tub?d.LooseCents:d.Boxes[k];
                Row($"{(tub?"Loose":"Box "+(k+1))}, {count} {(b.Contract.List==Prices.First?"fish":count==1?"line of fish":"lines of fish")}",wreck?"Lost":tub && d.Late?"Spoiled":Money(Harbor.Price(cents,d.Late)));
            }
            foreach(var bin in d.Cargo)
            {
                string where=bin.Loose?"Loose":CommercialHold.Live(bin.Kind)?"Well "+CrabGuide.Spot(bin.Slot-CommercialHold.LiveSlot):$"Lot {bin.Slot+1}";
                Row($"{where}, {Prices.Say(bin.Count*Prices.Pack(bin.Kind,b.Contract.List))} {MenuWords.Fish(bin.Kind).ToLowerInvariant()}",Money(wreck || bin.Loose && d.Late?0:Harbor.Price(bin.Cents,d.Late)));
            }
            if(d.Escaped>0)Row("Got away",Pieces(d.Escaped));
            if(d.Uncollected>0)Row("Left on deck",Pieces(d.Uncollected));
            Row("Time at sea",$"{d.Ticks/50/60:00}:{d.Ticks/50%60:00}");
            for(int i=0;i<d.Awards.Length;i++)Row($"{b.Label(d.Crew[i])}, {Training.Name(d.Awards[i]/1000).ToLowerInvariant()}",$"+{d.Awards[i]%1000} XP");
            GUILayout.EndScrollView();
            GUILayout.EndArea();
        }
        // Who gets what. The captain sets it, checks it and then signs. d: the receipt.
        void Envelopes(Company b,Receipt d)
        {
            bool paid=d.Signer>=0,edit=!paid && b.Seat(Me)==b.Captain,checking=edit && reviewRevision==b.Revision;
            var amounts=new int[6];
            bool complete=true,high=false;      // Every envelope has a number. A wage is over the most one person can be paid.
            int n=d.Crew.Length,across=n<=3?n:n==4?2:3; // Envelopes, and how many in a row.
            for(int j=0;j<n;j++)
            {
                int i=d.Crew[j],row=j/across;   // Seat in the company, and which row the envelope is in.
                float middle=left+1035;         // Of the room the envelopes have.
                var at=new Rect(middle-across*180+(j%across)*360+20,(n<=3?TopBar+190:TopBar+104)+row*318+j%2*12,320,n<=3?300:232);
                using(new PaperLook.Turned(at.center,j%2==0?-1.3f:1.1f))
                {
                    if(!int.TryParse(wage[j],NumberStyles.None,CultureInfo.InvariantCulture,out amounts[j]) && edit)complete=false;
                    if(!edit)amounts[j]=paid?d.Wages[j]:0;
                    high|=b.Trade!=null && amounts[j]>Payday.MaxWage;
                    // More cash sticks out for a higher wage.
                    for(int k=Mathf.Min(5,(amounts[j]+39)/40)-1;k>=0;k--)
                    {
                        var bill=new Rect(at.x+30+k*9,at.y-26-k*9,240,90);
                        PaperLook.Fill(bill,PaperLook.Hex(0x6F9B67));PaperLook.Frame(bill,PaperLook.Hex(0x3C5F3A),2);
                        PaperLook.Frame(new Rect(bill.x+7,bill.y+7,226,76),PaperLook.Hex(0xE4ECCF),3);
                    }
                    PaperLook.Sheet(at,PaperLook.Kraft);
                    var fold=PaperLook.Hex(0x9C7139); // The flap of the envelope.
                    foreach(float side in new[]{at.x,at.xMax})
                    {
                        float slope=Mathf.Atan2(50,side==at.x?160:-160)*Mathf.Rad2Deg;
                        using(new PaperLook.Turned(new Vector2(side,at.y),slope))PaperLook.Fill(new Rect(side,at.y,168,3),fold);
                    }
                    float y=at.y+(n<=3?56:46);  // Top of the name.
                    PaperLook.Say(new Rect(at.x+16,y,288,50),CrewName(b,i)+(b.Connected(i)?"":" (away)"),42,PaperLook.Ink,PaperLook.Type.Hand,TextAnchor.MiddleCenter);
                    y+=n<=3?66:50;
                    var sum=new Rect(at.x+16,y,288,72);
                    if(!edit || checking)
                    {
                        PaperLook.Say(sum,edit || paid?Money(amounts[j]):"...",64,PaperLook.Ink,PaperLook.Type.Slab,TextAnchor.MiddleCenter);
                        continue;
                    }
                    PaperLook.Say(new Rect(at.x+16,y,52,72),"$",54,PaperLook.Ink,PaperLook.Type.Slab,TextAnchor.MiddleRight);
                    wage[j]=PaperLook.Number(new Rect(at.x+70,y,200,72),wage[j],60,5);
                    var less=new Rect(at.x+32,at.yMax-60,122,46); // The two buttons that change the wage by $10.
                    void Step(Rect where,string mark,int by)
                    {
                        if(!PaperLook.Button(where,mark,40))return;
                        wage[j]=Mathf.Clamp(amounts[j]+by,0,99999).ToString(CultureInfo.InvariantCulture);GUIUtility.keyboardControl=0;
                    }
                    Step(less,"-",-10);less.x+=134;Step(less,"+",10);
                }
            }
            int total=amounts.Sum(),before=paid?d.Opening+d.Gross-d.HandPay:b.Cash,rest=before-total; // Wages together. The company's money before them, and after.
            var slip=new Rect(left+510,pageHigh-100,630,68);
            PaperLook.Sheet(slip,PaperLook.White);
            string cash=Money(before),minus=" - "+Money(total),equals=" = "+Money(rest); // The three parts of the sum.
            float x=slip.x+22;
            foreach(var (part,c) in new[]{(cash,PaperLook.Ink),(minus,PaperLook.Crimson),(equals,rest<0?PaperLook.Crimson:PaperLook.Green)})
            {
                float wide=PaperLook.Width(part,38);
                PaperLook.Say(new Rect(x,slip.y,wide+4,68),part,38,c);x+=wide+8;
            }
            if(paid)
            {
                PaperLook.Stamp(new Vector2(slip.xMax-90,slip.y+34),"PAID",36,PaperLook.Crimson);
                if((b.Planning || b.Continue) && MainButton("NEXT TRIP"))deskTab=Tab.Trip;
                return;
            }
            if(!edit){MainButton($"{Loud(b.Members[b.Captain].Name)} DECIDES",false);return;}
            string problem=!complete?"Every envelope needs a number":high?$"The most for one day is {Money(Payday.MaxWage)} each":rest<0?$"{Money(-rest)} more than the company has":"";
            if(!checking)
            {
                if(MainButton("PAY "+Money(total),problem=="",problem))reviewRevision=b.Revision;
                return;
            }
            if(PaperLook.Button(new Rect(slip.xMax-160,slip.y+10,146,48),"CHANGE",28)){reviewRevision=-1;return;}
            if(MainButton("SIGN",problem=="",problem!=""?problem:total==0?"Everyone gets nothing. This is final.":"This is final"))
                local.PortRpc(new PortOrder{Action=PortAction.Payroll,Revision=b.Revision,
                    A=amounts[0],B=amounts[1],C=amounts[2],D=amounts[3],E=amounts[4],F=amounts[5]});
        }
    }
}
