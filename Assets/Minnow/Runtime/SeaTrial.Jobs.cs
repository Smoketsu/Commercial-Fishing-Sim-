using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using UnityEngine;

namespace Minnow
{
    // The trip tab of the desk: each job is a postcard of its place on a wooden table, with the picked one large. The stamp on it is the
    // real chart with a ring around the ground where its fish gather. Core/JobChart.cs draws charts and picks the grounds.
    // Guide: Docs/Menus.md.
    public sealed partial class SeaTrial
    {
        // A sea chart that is drawn away from the main thread and shown when it is ready.
        sealed class ChartPicture
        {
            public JobChart Chart;              // The chart on screen, or null while the first one is drawn.
            public Texture2D Picture;           // Its picture.
            public Contract Job;                // The job it is for.
            (Contract job,int wide,int high) key; // What the chart on screen or being drawn is for: the job and the size of the page.
            Task<JobChart> task;                // Draws the next chart, or null.
            // Asks for the chart of a job. The one before stays until it is ready. The sizes are as in JobChart.
            public void Want(Contract job,int wide,int high,float top,float right,float fine,bool numbers=true)
            {
                if(task!=null && task.IsCompleted)
                {
                    if(task.Status==TaskStatus.RanToCompletion)Show(task.Result);
                    else Debug.LogException(task.Exception);
                    task=null;
                }
                var now=(job,wide,high);        // The chart this page needs.
                if(task!=null || now.Equals(key))return;
                key=now;task=Task.Run(()=>new JobChart(job,wide,high,top,right,fine,numbers));
            }
            void Show(JobChart drawn)
            {
                if(Picture)Destroy(Picture);
                Chart=drawn;Job=key.job;
                Picture=new Texture2D(drawn.W,drawn.H,TextureFormat.RGBA32,false){name="Job chart",hideFlags=HideFlags.HideAndDontSave,wrapMode=TextureWrapMode.Clamp};
                Picture.LoadRawTextureData(drawn.Pixels);Picture.Apply(false,true);
            }
            public void Drop(){if(Picture)Destroy(Picture);Chart=null;Picture=null;task=null;key=default;}
        }
        const float SlipSide=440;               // How much of the chart behind the other tabs their papers cover at the right, page units.
        const float CardWide=1020,CardHigh=728; // A postcard at full size, page units.
        const float SmallCard=.46f;             // Size of the postcards that are not picked.
        const float StampWide=360,StampHigh=452;// The page the chart on a stamp is drawn for. The stamp shows it much smaller.
        readonly ChartPicture seaChart=new ChartPicture(),stampChart=new ChartPicture(); // Behind the other tabs, and on the stamp.
        static readonly Dictionary<string,Texture2D> menuPictures=new Dictionary<string,Texture2D>();
        // A picture from Runtime/Resources, or null when it is missing.
        static Texture2D MenuPicture(string name)
        {
            if(!menuPictures.TryGetValue(name,out var found) || !found)menuPictures[name]=found=Resources.Load<Texture2D>(name);
            return found;
        }
        static void PaintFish(Rect at,MarketFish fish)
        {
            var picture=MenuPicture("MenuFish-"+fish);
            if(picture)GUI.DrawTexture(at,picture,ScaleMode.ScaleToFit);
        }

        // The chart under the crew, training and pay tabs.
        void PaintChart(Contract job)
        {
            if(Event.current.type!=EventType.Repaint)return;
            PaperLook.Fill(new Rect(0,0,pageWide,pageHigh),PaperLook.Sand);
            seaChart.Want(job,Mathf.CeilToInt(pageWide),Mathf.CeilToInt(pageHigh),TopBar,SlipSide+left,1.5f);
            var chart=seaChart.Chart;
            if(chart==null)return;
            GUI.DrawTexture(new Rect(0,0,chart.Wide,chart.High),seaChart.Picture);
        }
        // The wooden table under the postcards.
        void PaintTable()
        {
            var page=new Rect(0,0,pageWide,pageHigh);
            PaperLook.Fill(page,PaperLook.Hex(0x4A2C1A));
            var wood=MenuPicture("MenuTable");
            if(wood)GUI.DrawTexture(page,wood,ScaleMode.ScaleAndCrop);
        }

        // One job as a postcard of its place. corner: its top left. scale: 1 for full size. degrees: how crooked it lies.
        // line: written under the picture. notes: warnings, on red labels. picked: it has the stamp, and cannot be pressed.
        bool Postcard(Contract job,Vector2 corner,float scale,float degrees,string line,List<string> notes,bool picked)
        {
            using(new PaperLook.Turned(corner,degrees,scale))
            {
                var card=new Rect(corner.x,corner.y,CardWide,CardHigh);
                bool hot=!picked && card.Contains(Event.current.mousePosition); // Under the pointer.
                bool pressed=!picked && GUI.Button(card,GUIContent.none,GUIStyle.none);
                if(Event.current.type!=EventType.Repaint)return pressed;
                var paper=hot?PaperLook.Note:PaperLook.Card; // The card's own colour.
                PaperLook.Sheet(card,paper);
                var view=new Rect(card.x+22,card.y+22,976,610); // The picture on the card.
                var place=MenuPicture("MenuCard-"+job.Region);
                if(place)PaperLook.Print(view,place,paper);
                else
                {
                    PaperLook.Fill(view,PaperLook.Kraft);
                    PaperLook.Say(new Rect(view.x+40,view.y+30,view.width-80,130),Region.Of(job.Region).Name,110,PaperLook.White,PaperLook.Type.Slab);
                }
                PaperLook.Say(new Rect(card.x+34,card.y+634,picked?790:950,92),line,picked?54:62,PaperLook.Hex(0x27405E),PaperLook.Type.Hand);
                var fish=new Rect(card.x+470,card.y+455,360,180);
                using(new PaperLook.Turned(fish.center,-7))
                {
                    var old=GUI.color;GUI.color=new Color(0,0,0,.35f*old.a);PaintFish(new Rect(fish.x+5,fish.y+12,fish.width,fish.height),job.Fish); // Its shadow.
                    GUI.color=old;PaintFish(fish,job.Fish);
                }
                if(picked)Stamp(job,new Rect(card.x+838,card.y+508,146,178));
                int size=picked?42:62;           // Of the letters on the labels. On a small card they have to be larger.
                float y=card.y+(picked?330:345); // Top of the next label.
                foreach(string note in notes)
                {
                    float wide=PaperLook.Width(note,size)+36;
                    var label=new Rect(card.xMax-34-wide,y,wide,size*1.35f);
                    PaperLook.Fill(label,PaperLook.Crimson);
                    PaperLook.Say(new Rect(label.x+18,label.y,wide-34,label.height),note,size,Color.white);
                    y+=size*1.35f+8;
                }
                return pressed;
            }
        }
        // The stamp on the picked card: the dock, the ground with its ring, and the course where the boat can go straight.
        void Stamp(Contract job,Rect at)
        {
            using(new PaperLook.Turned(at.center,3))
            {
                var paper=MenuPicture("MenuStamp"); // White, with the holes along its edges.
                if(paper)
                {
                    var old=GUI.color;GUI.color=new Color(0,0,0,.4f*old.a);GUI.DrawTexture(new Rect(at.x+2,at.y+4,at.width,at.height),paper); // Its shadow.
                    GUI.color=old;GUI.DrawTexture(at,paper);
                }
                else PaperLook.Fill(at,PaperLook.White);
                stampChart.Want(job,(int)StampWide,(int)StampHigh,0,0,1,false); // Its numbers would be specks.
                var chart=stampChart.Chart;
                if(chart==null || !stampChart.Job.Equals(job))return;
                var print=new Rect(at.x+11,at.y+11,at.width-22,at.height-22); // The printed part.
                using(new PaperLook.Turned(print.position,0,print.width/StampWide))
                {
                    GUI.DrawTexture(new Rect(print.x,print.y,StampWide,StampHigh),stampChart.Picture);
                    Vector2 On(System.Numerics.Vector3 p){var (x,y)=chart.At(p);return print.position+new Vector2(x,y);}
                    var dock=On(Harbor.Berth);
                    if(JobChart.Pick(job) is JobSpot pick)
                    {
                        var ground=On(pick.Point);
                        const float round=48;    // Of the ring.
                        if(chart.Straight(pick.Point))PaperLook.Dashes(dock,Vector2.MoveTowards(ground,dock,round),PaperLook.Crimson);
                        PaperLook.Ring(ground,round,PaperLook.Crimson);PaperLook.Ring(ground,round-4,PaperLook.Crimson); // Twice, for a thick line.
                    }
                    PaperLook.Fill(new Rect(dock.x-12,dock.y-12,24,24),PaperLook.Ink);
                }
            }
        }
        // What a card says: the fish that counts, the sales needed and the days for it. target: 0 while it is not known yet.
        static string Sell(Contract job,int target)=>$"{(job.Strict?MenuWords.Fish(job.Fish):"Any fish")}: {(target==0?"":$"sell {Money(target)} in ")}{Days(job.Days)}";

        // tip: the next step for a new player, or null.
        void JobsPage(Company b,string tip)
        {
            if(b.Continue)Offers(b);
            else if(b.Planning)Planning(b,tip);
            else
            {
                bool pay=b.Stage==TripStage.Settlement,won=b.Stage==TripStage.Cleared;
                Picked(b.Contract,Sell(b.Contract,b.Target),Dangers(b.Contract));
                var slip=new Rect(left+1180,TopBar+22,388,150);
                PaperLook.Sheet(slip,PaperLook.White);
                PaperLook.Say(new Rect(slip.x+20,slip.y+16,348,60),pay?"Back in port":won?"Target made":"Company lost",44,pay?PaperLook.Ink:won?PaperLook.Green:PaperLook.Crimson,PaperLook.Type.Slab);
                PaperLook.Say(new Rect(slip.x+20,slip.y+84,348,44),pay?"The crew is waiting for wages":won?$"Contract {b.Period} is done":$"{Money(b.Owed)} short of {Money(b.Target)}",30,PaperLook.Ink);
                Tip(tip,slip.yMax+14);
                if(MainButton(pay?"PAY THE CREW":"SEE THE LAST DAY"))deskTab=Tab.Pay;
            }
        }
        // The large card at the left.
        void Picked(Contract job,string line,List<string> notes)=>Postcard(job,new Vector2(left+38,118),1,-1.4f,line,notes,true);
        // The next step for a new player, on yellow paper at the right. tip: null for none. y: its top.
        void Tip(string tip,float y)
        {
            if(tip==null)return;
            var slip=new Rect(left+1180,y,388,PaperLook.High(tip,356,27)+28);
            PaperLook.Sheet(slip,PaperLook.Note);
            PaperLook.Lines(new Rect(slip.x+16,slip.y+14,356,slip.height-28),tip,27,PaperLook.Ink);
        }
        static List<string> Dangers(Contract job)
        {
            var notes=new List<string>();
            string sky=job.Weather==TripWeather.Rough?"Squalls":job.Weather==TripWeather.Freezing?"Freezing spray":""; // Weather worth a warning.
            if(job.Night)notes.Add("At night");
            string threat=job.Threat==ThreatKind.None?"":job.Threat.ToString();
            if(sky!="" || threat!="")notes.Add(sky==""?threat:threat==""?sky:$"{sky}, {threat.ToLowerInvariant()}");
            return notes;
        }
        Contract[] offered;                     // The offers last worked out,
        Company offeredTo;                      // and the books they are for. Every report brings new books.
        // Company.Offers for the desk, which draws several times a frame. Each time the crew paid for new ones makes working them out slower.
        Contract[] Offered(Company b)
        {
            if(offeredTo!=b){offered=b.Offers();offeredTo=b;}
            return offered;
        }
        // The jobs to choose from once a contract is done.
        void Offers(Company b)
        {
            bool captain=b.Seat(Me)==b.Captain;
            var desk=Offered(b);
            offer=Mathf.Clamp(offer,0,desk.Length-1);
            var plans=desk.Select(job=>Contracts.PlanFor(job,b.Period+1,b.Cash,b.Trade.Owns)).ToArray(); // How this company would fish each job.
            int small=0,next=offer;             // Small cards laid down so far, and the job picked from here on.
            for(int i=0;i<desk.Length;i++)
            {
                var notes=Dangers(desk[i]);
                if(plans[i]==null)notes.Add("No way to fish this yet");
                else if(!b.Equipped(desk[i]))notes.Add($"Needs {MenuWords.One(plans[i].Buy.Value)}, {Money(Commercial.Cost(plans[i].Buy.Value))}");
                string line=Sell(desk[i],desk[i].Target);
                if(i==offer){Picked(desk[i],line,notes);continue;}
                if(Postcard(desk[i],small==0?new Vector2(left+1096,92):new Vector2(left+1082,458),SmallCard,small==0?1.8f:-1.6f,line,notes,false))next=i;
                small++;
            }
            NextBoat(b,desk[offer]);
            // Between the large card and the strip of the test tools, for the captain only. The price is the company's money, and rises with every press.
            if(captain && Apart(PaperLook.Button(new Rect(left+38,pageHigh-52,340,38),$"NEW OFFERS, {Money(b.RerollCost)}",26,on:b.CanReroll)))
            {Request(PortAction.Reroll,a:b.RerollCost);offer=0;return;}
            var pick=desk[offer];var plan=plans[offer];
            if(next!=offer){if(Apart(true))offer=next;return;} // The button below was still for the job before, and a double click picks one card only.
            if(!b.Equipped(pick))
            {
                if(plan?.Buy==Installation.Northbound && !HasNorthbound)MainButton("NOT IN THIS VERSION",false,"This game was built without the Northbound.",true);
                else if(MainButton((captain?"BUY ":"SEE ")+Loud(plan==null?"GEAR":MenuWords.One(plan.Buy.Value)),plan!=null)){deskTab=Tab.Shop;quoted=plan.Buy.Value;}
            }
            else if(SailButton(b,"SET SAIL",true))Request(PortAction.Depart,offer,(int)Hiring);
        }
        // The button that starts a day. It says who or what it is waiting for. beside: as in MainButton.
        bool SailButton(Company b,string text,bool beside=false)=>!b.Crewed?MainButton("NOBODY IS CONNECTED",false):
            b.Seat(Me)!=b.Captain?MainButton($"{Loud(b.Members[b.Captain].Name)} DECIDES",false):MainButton(text,true,b.Alone?HireNote(beside):Stragglers(),beside);
        // Who comes along with a player alone, and what they take. brief: there is only room for one line.
        string HireNote(bool brief)
        {
            var who=Deckhand.Terms(Hiring);
            return $"{who.Name} takes {who.Share}%"+(brief?"":" of the sale. Pick another on CREW.");
        }
        // The contract being worked, before a day at sea.
        // tip: the next step for a new player, or null.
        void Planning(Company b,string tip)
        {
            bool replay=b.Stage==TripStage.Replay;
            int goal=b.Target>0?b.Target:b.Crewed?Harbor.Target(b.Seats,b.Contract.List):0; // Sales needed, or 0 while the crew is too small to know.
            int days=b.Contract.Days-b.Days.Count+(replay?1:0);             // Days still to fish.
            var notes=new List<string>();       // Warnings about this day. Those about the place are on the card.
            // rod: cents for a fresh piece of rod fish of the usual size. need: how many of them would cover what is owed. A full Tin Minnow holds 24.
            int rod=Prices.Rod(b.Contract.List),need=(b.Owed*100+rod-1)/rod;
            if(b.Period==1 && b.Target>0 && BoatFor(b,b.Rail)==Boat.TinMinnow && need>days*24)notes.Add($"{(days==1?"A full boat":days+" full boats")} would fall short");
            if(b.Contract.Strict)notes.Add($"Only {MenuWords.Fish(b.Contract.Fish).ToLowerInvariant()} counts");
            if(replay)notes.Add("The catch from the cut trip is gone");
            Picked(b.Contract,Sell(b.Contract,goal),Dangers(b.Contract));
            var at=new Rect(left+1180,TopBar+22,388,162+27*notes.Count);
            PaperLook.Sheet(at,PaperLook.White);
            PaperLook.Say(new Rect(at.x+20,at.y+14,348,46),replay?$"Day {b.Last.Day} again":$"Day {b.Days.Count+1} of {b.Contract.Days}",38,PaperLook.Ink,PaperLook.Type.Slab);
            PaperLook.Bar(new Rect(at.x+20,at.y+70,348,26),goal==0?0:b.Banked/(float)goal);
            PaperLook.Say(new Rect(at.x+20,at.y+104,348,44),goal==0?"Target set when you sail":b.Owed==0 && b.Target>0?"Target made":$"{Money(goal-b.Banked)} to go in {Days(days)}",34,PaperLook.Ink);
            for(int i=0;i<notes.Count;i++)PaperLook.Say(new Rect(at.x+20,at.y+150+27*i,348,27),notes[i],25,PaperLook.Crimson);
            if(PaperLook.Button(new Rect(at.x,at.yMax+14,388,48),"WHOLE CHART",28)){reviewing=true;refreshChart=0;}
            Tip(tip,at.yMax+76);
            NextBoat(b,b.Contract);
            if(SailButton(b,replay || b.Days.Count>0?$"START DAY {(replay?b.Last.Day:b.Days.Count+1)}":"SET SAIL"))Request(PortAction.Depart,a:(int)Hiring);
        }
        // A kit for Tin Minnow's port rail, in the words of the desk and the shop.
        static string KitName(RailKit kit)=>kit==RailKit.Net?"ring net":kit==RailKit.Longline?"longline":"gillnet";
        // The captain picks what goes out next when the company owns more than fits at once. It lies between the large card and the button.
        // job: the contract the next day is for. Where only one of the two big boats can work it, that one stands there alone.
        void NextBoat(Company b,Contract job)
        {
            if(b.Trade==null || b.Seat(Me)!=b.Captain)return;
            bool boats=TwoBoats(b),kits=!b.Continue && !OwnGear(b) && b.Trade.Kits.Count()>1 && BoatFor(b,b.Rail)==Boat.TinMinnow;
            if(!boats && !kits)return;
            if(boats && Contracts.OnlyBoat(job) is Boat only)
            {
                PaperLook.Button(new Rect(left+780,pageHigh-62,384,48),only==Boat.BlueHeron?"BLUE HERON":"NORTHBOUND",28,PaperLook.Ink);
                return;
            }
            var picks=boats?new[]{RailKit.Drum,RailKit.None}:b.Trade.Kits.OrderBy(k=>k).ToArray(); // What each button asks for. Drum is the Blue Heron and None the Northbound.
            int now=boats?BoatFor(b,b.Rail)==Boat.BlueHeron?0:1:System.Array.IndexOf(picks,b.Trade.Fit(b.Rail)); // What goes out as things stand.
            float step=390f/picks.Length;                                 // From one button to the next, page units.
            for(int i=0;i<picks.Length;i++)
            {
                string name=boats?i==0?"BLUE HERON":"NORTHBOUND":Loud(KitName(picks[i]));
                if(PaperLook.Button(new Rect(left+780+i*step,pageHigh-62,step-6,48),name,picks.Length>2?22:28,i==now?PaperLook.Ink:(Color?)null) && i!=now)
                    Request(PortAction.Rail,(int)picks[i]);
            }
            string bare=boats && now==1?NoCrab(b):"";
            if(bare=="")return;
            var note=new Rect(left+392,pageHigh-55,376,34);
            PaperLook.Fill(note,PaperLook.White);PaperLook.Say(new Rect(note.x+10,note.y,356,34),bare,24,PaperLook.Crimson);
        }
        // Where the Northbound would find nothing to catch, or empty. b: the company on screen.
        string NoCrab(Company b)
        {
            // Places the next trip can go that hold no crab: every contract on offer, or the one already signed.
            var bare=(b.Continue?Offered(b):new[]{b.Contract}).Select(c=>Region.Of(c.Region))
                .Where(r=>!System.Array.Exists(r.Fish,CommercialHold.Live)).Select(r=>r.Name).Distinct().ToArray();
            return bare.Length>0?$"No crab in {string.Join(" or ",bare)}":"";
        }
    }
}
