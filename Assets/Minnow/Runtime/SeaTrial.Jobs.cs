using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using UnityEngine;

namespace Minnow
{
    // The trip tab of the desk: the sea chart of the job, with a ring around grounds where its fish really gather, and the jobs on paper
    // slips at the right. Core/JobChart.cs draws the chart and picks the grounds. Guide: Docs/Menus.md.
    public sealed partial class SeaTrial
    {
        const float SlipSide=440;               // How much of the chart the slips cover at the right, page units.
        JobChart jobChart;                      // The chart on screen, or null while the first one is drawn.
        Texture2D chartPicture;                 // Its picture.
        Contract chartJob;                      // The job it is for.
        (Contract job,int wide,int high) chartKey; // What the chart on screen or being drawn is for: the job and the size of the page.
        Task<JobChart> chartTask;               // Draws the next chart away from the main thread, or null.
        JobSpot[] chartSpots=System.Array.Empty<JobSpot>(); // Every ground on it for the fish of the job.
        JobSpot? chartPick;                     // The one the job sends the crew to.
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

        // The chart under every page. marks: also the dock, the route and the grounds.
        void PaintChart(Contract job,bool marks)
        {
            if(Event.current.type!=EventType.Repaint)return;
            PaperLook.Fill(new Rect(0,0,pageWide,pageHigh),PaperLook.Sand);
            if(chartTask!=null && chartTask.IsCompleted)
            {
                if(chartTask.Status==TaskStatus.RanToCompletion)ShowChart(chartTask.Result,chartKey.job);
                else Debug.LogException(chartTask.Exception);
                chartTask=null;
            }
            var key=(job,Mathf.CeilToInt(pageWide),Mathf.CeilToInt(pageHigh)); // The chart this page needs.
            if(chartTask==null && !key.Equals(chartKey))
            {
                chartKey=key;float right=SlipSide+left; // Covered by the slips, page units.
                chartTask=Task.Run(()=>new JobChart(key.job,key.Item2,key.Item3,TopBar,right,1.5f));
            }
            if(jobChart==null)return;
            GUI.DrawTexture(new Rect(0,0,jobChart.Wide,jobChart.High),chartPicture);
            foreach(var depth in jobChart.Depths)
                PaperLook.Say(new Rect(depth.X-20,depth.Y-10,40,20),depth.Metres.ToString(),17,PaperLook.Hex(0x4C5F66),PaperLook.Type.Plain,TextAnchor.MiddleCenter);
            if(!marks || !chartJob.Equals(job))return;
            Vector2 On(System.Numerics.Vector3 p){var (x,y)=jobChart.At(p);return new Vector2(x,y);}
            void Name(Vector2 middle,string text,int size,Color c)
            {
                float wide=PaperLook.Width(text,size)+20;
                var at=new Rect(middle.x-wide/2,middle.y-size*.7f,wide,size*1.4f);
                PaperLook.Fill(at,PaperLook.White);PaperLook.Frame(at,c);
                PaperLook.Say(at,text,size,c,PaperLook.Type.Plain,TextAnchor.MiddleCenter);
            }
            foreach(var spot in chartSpots)
            {
                var at=On(spot.Point);
                if(chartPick is JobSpot goal && goal.Name==spot.Name || at.y<TopBar+30 || at.y>pageHigh-60 || at.x<60 || at.x>pageWide-SlipSide-left-60)continue;
                PaintFish(new Rect(at.x-50,at.y-25,100,50),job.Fish);
                Name(at+Vector2.up*36,spot.Name,22,PaperLook.Ink);
            }
            var dock=On(Harbor.Berth);
            if(chartPick is JobSpot pick)
            {
                var at=On(pick.Point);
                float round=Mathf.Clamp(60*jobChart.Zoom,62,120); // The ground is about 60 m around its middle.
                if(jobChart.Straight(pick.Point))PaperLook.Dashes(dock,Vector2.MoveTowards(at,dock,round),PaperLook.Crimson);
                PaperLook.Ring(at,round,PaperLook.Crimson);
                PaintFish(new Rect(at.x-round*.8f,at.y-round*.4f,round*1.6f,round*.8f),job.Fish);
                // Under the ring, or over it where the page ends.
                Name(at+Vector2.up*(at.y+round+50>pageHigh?-round-26:round+26),pick.Name,28,PaperLook.Crimson);
            }
            PaperLook.Fill(new Rect(dock.x-9,dock.y-9,18,18),PaperLook.Ink);
            PaperLook.Say(new Rect(dock.x-116,dock.y-18,100,36),"DOCK",28,PaperLook.Ink,PaperLook.Type.Plain,TextAnchor.MiddleRight);
        }
        void ShowChart(JobChart drawn,Contract job)
        {
            jobChart=drawn;chartJob=job;chartSpots=JobChart.Spots(job);chartPick=JobChart.Pick(job);
            if(chartPicture)Destroy(chartPicture);
            chartPicture=new Texture2D(drawn.W,drawn.H,TextureFormat.RGBA32,false){name="Job chart",hideFlags=HideFlags.HideAndDontSave,wrapMode=TextureWrapMode.Clamp};
            chartPicture.LoadRawTextureData(drawn.Pixels);chartPicture.Apply(false,true);
        }

        // tip: the next step for a new player, or null.
        void JobsPage(Company b,string tip)
        {
            if(tip!=null)
            {
                float high=PaperLook.High(tip,480,27)+28;
                var slip=new Rect(left+32,pageHigh-26-high,512,high);
                PaperLook.Sheet(slip,PaperLook.Note);
                PaperLook.Lines(new Rect(slip.x+16,slip.y+14,480,high-28),tip,27,PaperLook.Ink);
            }
            if(b.Continue)Offers(b);
            else if(b.Planning)Planning(b);
            else
            {
                bool pay=b.Stage==TripStage.Settlement,won=b.Stage==TripStage.Cleared;
                var slip=new Rect(left+1180,TopBar+22,388,150);
                PaperLook.Sheet(slip,PaperLook.White);
                PaperLook.Say(new Rect(slip.x+20,slip.y+16,348,60),pay?"Back in port":won?"Target made":"Company lost",44,pay?PaperLook.Ink:won?PaperLook.Green:PaperLook.Crimson,PaperLook.Type.Slab);
                PaperLook.Say(new Rect(slip.x+20,slip.y+84,348,44),pay?"The crew is waiting for wages":won?$"Contract {b.Period} is done":$"{Money(b.Owed)} short of {Money(b.Target)}",30,PaperLook.Ink);
                if(MainButton(pay?"PAY THE CREW":"SEE THE LAST DAY"))deskTab=Tab.Pay;
            }
        }
        // One job on a slip of paper. y: its top. notes: lines in red. Gives its bottom edge.
        float JobSlip(Contract job,float y,bool picked,List<string> notes,out bool pressed)
        {
            var at=new Rect(left+1180,y,388,132+27*notes.Count+(notes.Count>0?6:0));
            PaperLook.Sheet(at,PaperLook.White);
            pressed=GUI.Button(at,GUIContent.none,GUIStyle.none);
            PaperLook.Frame(at,picked?PaperLook.Crimson:PaperLook.Ink,picked?6:2);
            PaperLook.Say(new Rect(at.x+20,y+12,170,38),MenuWords.Fish(job.Fish),38,PaperLook.Ink);
            PaperLook.Say(new Rect(at.x+20,y+48,170,28),Region.Of(job.Region).Name,26,PaperLook.Ink);
            PaintFish(new Rect(at.x+192,y+4,180,90),job.Fish);
            string money=Money(job.Target);
            float wide=PaperLook.Width(money,58);
            PaperLook.Say(new Rect(at.x+20,y+82,46,40),"Sell",28,PaperLook.Ink);
            PaperLook.Say(new Rect(at.x+66,y+72,wide+4,56),money,58,PaperLook.Ink);
            PaperLook.Say(new Rect(at.x+76+wide,y+82,290-wide,40),"in "+Days(job.Days),28,PaperLook.Ink);
            for(int i=0;i<notes.Count;i++)PaperLook.Say(new Rect(at.x+20,y+128+27*i,348,27),notes[i],25,PaperLook.Crimson);
            return at.yMax;
        }
        static List<string> Dangers(Contract job)
        {
            var notes=new List<string>();
            string sky=job.Weather==TripWeather.Rough?"Squalls":job.Weather==TripWeather.Freezing?"Freezing spray":""; // Weather worth a warning.
            string threat=job.Threat==ThreatKind.None?"":job.Threat.ToString();
            if(sky!="" || threat!="")notes.Add(sky==""?threat:threat==""?sky:$"{sky}, {threat.ToLowerInvariant()}");
            return notes;
        }
        // The jobs to choose from once a contract is done.
        void Offers(Company b)
        {
            bool captain=b.Seat(Me)==b.Captain;
            var desk=b.Offers();
            offer=Mathf.Clamp(offer,0,desk.Length-1);
            var plans=desk.Select(job=>Contracts.PlanFor(job,b.Period+1,b.Cash,b.Trade.Owns)).ToArray(); // How this company would fish each job.
            float y=TopBar+18;
            for(int i=0;i<desk.Length;i++)
            {
                var notes=Dangers(desk[i]);
                if(plans[i]==null)notes.Add("No way to fish this yet");
                else if(!b.Equipped(desk[i]))notes.Add($"Needs {MenuWords.One(plans[i].Buy.Value)}, {Money(Commercial.Cost(plans[i].Buy.Value))}");
                else if(TwoBoats(b) && BoatFor(b,b.Rail)!=(plans[i].Heron?Boat.BlueHeron:Boat.Northbound))notes.Add("Take the "+(plans[i].Heron?"Blue Heron":"Northbound"));
                y=JobSlip(desk[i],y,i==offer,notes,out bool pressed)+14;
                if(pressed)offer=i;
            }
            NextBoat(b,y);
            var pick=desk[offer];var plan=plans[offer];
            if(!b.Equipped(pick))
            {
                if(plan?.Buy==Installation.Northbound && !HasNorthbound)MainButton("NOT IN THIS VERSION",false,"This game was built without the Northbound.");
                else if(MainButton((captain?"BUY ":"SEE ")+Loud(plan==null?"GEAR":MenuWords.One(plan.Buy.Value)),plan!=null)){deskTab=Tab.Shop;quoted=plan.Buy.Value;}
            }
            else if(SailButton(b,"SET SAIL"))Request(PortAction.Depart,offer);
        }
        // The button that starts a day. It says who or what it is waiting for.
        bool SailButton(Company b,string text)=>!b.Crewed?MainButton("NEEDS 1 MORE PLAYER",false):
            b.Seat(Me)!=b.Captain?MainButton($"{Loud(b.Members[b.Captain].Name)} DECIDES",false):MainButton(text,true,Stragglers());
        // The contract being worked, before a day at sea.
        void Planning(Company b)
        {
            bool replay=b.Stage==TripStage.Replay;
            int goal=b.Target>0?b.Target:b.Crewed?Harbor.Target(b.Seats):0; // Sales needed, or 0 while the crew is too small to know.
            int days=b.Contract.Days-b.Days.Count+(replay?1:0);             // Days still to fish.
            var notes=Dangers(b.Contract);
            // need: fresh mackerel that would cover what is owed. A full Tin Minnow holds 24.
            int need=(b.Owed+24)/25;
            if(b.Period==1 && b.Target>0 && BoatFor(b,b.Rail)==Boat.TinMinnow && need>days*24)notes.Add($"{(days==1?"A full boat":days+" full boats")} would fall short");
            if(replay)notes.Add("The catch from the cut trip is gone");
            var at=new Rect(left+1180,TopBar+22,388,246+27*notes.Count);
            PaperLook.Sheet(at,PaperLook.White);
            PaperLook.Say(new Rect(at.x+20,at.y+14,348,46),replay?$"Day {b.Last.Day} again":$"Day {b.Days.Count+1} of {b.Contract.Days}",38,PaperLook.Ink,PaperLook.Type.Slab);
            PaperLook.Say(new Rect(at.x+20,at.y+70,170,38),MenuWords.Fish(b.Contract.Fish),38,PaperLook.Ink);
            PaperLook.Say(new Rect(at.x+20,at.y+106,170,28),Region.Of(b.Contract.Region).Name,26,PaperLook.Ink);
            PaintFish(new Rect(at.x+192,at.y+60,180,90),b.Contract.Fish);
            PaperLook.Bar(new Rect(at.x+20,at.y+150,348,26),goal==0?0:b.Banked/(float)goal);
            PaperLook.Say(new Rect(at.x+20,at.y+184,348,44),goal==0?"Target set when you sail":b.Owed==0 && b.Target>0?"Target made":$"{Money(goal-b.Banked)} to go in {Days(days)}",34,PaperLook.Ink);
            for(int i=0;i<notes.Count;i++)PaperLook.Say(new Rect(at.x+20,at.y+230+27*i,348,27),notes[i],25,PaperLook.Crimson);
            float y=at.yMax+14;
            if(PaperLook.Button(new Rect(at.x,y,388,48),"WHOLE CHART",28)){reviewing=true;refreshChart=0;}
            NextBoat(b,y+62);
            if(SailButton(b,replay || b.Days.Count>0?$"START DAY {(replay?b.Last.Day:b.Days.Count+1)}":"SET SAIL"))Request(PortAction.Depart);
        }
        // The captain picks what goes out next when the company owns more than fits at once. y: where the choice goes.
        void NextBoat(Company b,float y)
        {
            if(b.Trade==null || b.Seat(Me)!=b.Captain)return;
            bool boats=TwoBoats(b),kits=!b.Continue && b.Trade.Owns(Installation.Net) && b.Trade.Owns(Installation.LineKit) && BoatFor(b,b.Rail)==Boat.TinMinnow;
            if(!boats && !kits)return;
            int now=boats?BoatFor(b,b.Rail)==Boat.BlueHeron?0:1:b.Trade.Fit(b.Rail)==RailKit.Net?0:1; // What goes out as things stand.
            for(int i=0;i<2;i++)
            {
                string name=boats?i==0?"BLUE HERON":"NORTHBOUND":i==0?"RING NET":"LONGLINE";
                if(PaperLook.Button(new Rect(left+1180+i*197,y,191,52),name,28,i==now?PaperLook.Ink:(Color?)null) && i!=now)
                    Request(PortAction.Rail,(int)(boats?i==0?RailKit.Drum:RailKit.None:i==0?RailKit.Net:RailKit.Longline));
            }
            string bare=boats && now==1?NoCrab(b):"";
            if(bare=="")return;
            var note=new Rect(left+1180,y+58,388,34);
            PaperLook.Fill(note,PaperLook.White);PaperLook.Say(new Rect(note.x+10,note.y,368,34),bare,24,PaperLook.Crimson);
        }
        // Where the Northbound would find nothing to catch, or empty. b: the company on screen.
        string NoCrab(Company b)
        {
            // Places the next trip can go that hold no crab: every contract on offer, or the one already signed.
            var bare=(b.Continue?b.Offers():new[]{b.Contract}).Select(c=>Region.Of(c.Region))
                .Where(r=>System.Array.IndexOf(r.Fish,MarketFish.KingCrab)<0).Select(r=>r.Name).Distinct().ToArray();
            return bare.Length>0?$"No crab in {string.Join(" or ",bare)}":"";
        }
    }
}
