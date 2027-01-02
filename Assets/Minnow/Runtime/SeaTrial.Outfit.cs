using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        public Transform practiceBuoy;

        static string Effect(int skill,int n)=>skill switch
        {
            0=>$"Tie below {Harbor.DockLimit(n):F1} knots",
            1=>$"{6*n}% less tote slide in slow turns",
            2=>$"{8*n}% faster shift into reverse",
            3=>$"{10*n}% less sonar contact needed",
            4=>$"+{5*n}° low-speed sonar cone",
            5=>$"+{5*n}% sounding depth",
            6=>$"{8*n}% faster idle cooling",
            7=>$"{10*n}% less intake clearing time",
            8=>$"{5*n} s redline forecast",
            9=>$"{5*n}% wider tension band",
            10=>$"+{.2f*n:F1} s to strike",
            _=>$"+{.5f*n:F1} m pot hook reach"
        };

        // Training: a sheet for each job with its skills, and the gear a player buys for themselves. All of it is this player's own.
        void TrainingPage(Company b)
        {
            int seat=b.Seat(Me);
            if(seat<0)return;
            var me=b.Members[seat];var t=me.Training;
            bool open=b.LockerOpen;             // Skills and gear can be changed.
            void Send(PortAction act,int value,int pick=0,int rank=0)=>
                local.PortRpc(new PortOrder{Action=act,Revision=b.Revision,Seat=value,A=pick,B=rank});
            float x=left+40;                    // Left edge of the next sheet.
            foreach(var job in Training.Jobs)
            {
                int j=(int)job;
                int[] rows=job==Job.Captain?new[]{j,Training.Sonar}:new[]{j}; // The captain has a skill at the wheel and one at the sonar.
                var sheet=new Rect(x,TopBar+30,rows.Length*330+30,560);x=sheet.xMax+35;
                PaperLook.Sheet(sheet,PaperLook.Card);
                PaperLook.Say(new Rect(sheet.x+20,sheet.y+14,sheet.width-40,52),job==Job.Engineer?"Engineer":Training.Name(j),42,PaperLook.Ink,PaperLook.Type.Slab);
                PaperLook.Say(new Rect(sheet.x+20,sheet.y+66,sheet.width-40,34),$"Level {t.Level(j)}, {t.XP[j]} XP",28,PaperLook.Ink);
                int free=t.Free(j);             // Points not spent yet.
                PaperLook.Say(new Rect(sheet.x+20,sheet.y+66,sheet.width-40,34),free==1?"1 point":free+" points",28,free>0?PaperLook.Green:PaperLook.Ink,PaperLook.Type.Plain,TextAnchor.MiddleRight);
                for(int r=0;r<rows.Length;r++)for(int col=0;col<3;col++)
                    SkillCard(t,rows[r],col,new Rect(sheet.x+20+r*330,sheet.y+112+col*122,310,112),open,(rank,pick)=>Send(PortAction.Spec,rows[r],pick,rank));
                var foot=new Rect(sheet.x+20,sheet.yMax-72,sheet.width-40,54);
                if(t.Focus==job)PaperLook.Stamp(foot.center,"LEARNING",32,PaperLook.Crimson,-3);
                else if(PaperLook.Button(foot,"TRAIN NEXT TRIP",28,null,open))Send(PortAction.Train,j);
            }
            // Gear from the player's own wallet.
            float y=TopBar+616;
            var strip=new Rect(left+40,y,1520,116);
            PaperLook.Sheet(strip,PaperLook.White);
            PaperLook.Say(new Rect(strip.x+20,y,220,116),"Wallet "+Money(me.Wallet),36,PaperLook.Green);
            // One place for each kind. at: its left edge. gear: what it sells now.
            void Buy(float at,CrewGear gear)
            {
                PaperLook.Say(new Rect(at,y+14,250,44),gear.Name,34,PaperLook.Ink);
                PaperLook.Say(new Rect(at,y+72,405,32),gear.Effect,25,PaperLook.Ink);
                var spot=new Rect(at+265,y+10,140,54);
                if(t.Has(gear.Item))PaperLook.Stamp(spot.center,"YOURS",30,PaperLook.Crimson,-4);
                else if(Apart(PaperLook.Button(spot,Money(gear.Price),34,PaperLook.Crimson,open && me.Wallet>=gear.Price)))Send(PortAction.Buy,(int)gear.Item);
            }
            float place=strip.x+250;            // Left edge of the next kind.
            foreach(var first in CrewGear.All)
            {
                if(first.After!=0)continue;     // It takes the place of the one before it, once that is bought.
                Buy(place,t.Has(first.Item)?System.Array.Find(CrewGear.All,g=>g.After==first.Item):first);
                place+=425;
            }
            if(open)return;
            PaperLook.Fill(new Rect(left+40,y+128,520,44),PaperLook.Note);
            PaperLook.Say(new Rect(left+56,y+128,490,44),"Locked until the captain signs the wages",28,PaperLook.Ink);
        }
        // One skill. Pressing it learns it or adds a rank. Another skill of the same row takes its place at the same rank, for free.
        // row, col: which skill. set: sends a new rank and column for the row.
        void SkillCard(Training t,int row,int col,Rect at,bool open,System.Action<int,int> set)
        {
            bool mine=t.Rank[row]>0 && t.Pick[row]==col; // It is the learned skill of its row.
            int rank=mine?t.Rank[row]:0,next=mine?rank+1:Mathf.Max(1,t.Rank[row]); // Its rank, and the rank a press gives it.
            bool can=open && next<=4 && t.CanSet(row,col,next);
            var back=new Rect(at.xMax-96,at.yMax-40,86,30); // The button that gives the points back.
            if(mine && open && PaperLook.Button(back,"UNDO",20)){set(0,0);return;}
            bool hot=can && at.Contains(Event.current.mousePosition);
            bool pressed=GUI.Button(at,GUIContent.none,GUIStyle.none);
            PaperLook.Fill(at,mine?PaperLook.Note:hot?PaperLook.Sand:PaperLook.White);
            PaperLook.Frame(at,PaperLook.Ink,mine?4:2);
            int id=3*row+col;
            PaperLook.Say(new Rect(at.x+12,at.y+6,190,36),Training.Skills[id],30,PaperLook.Ink);
            for(int i=0;i<4;i++)                // Four boxes, one for each rank.
            {
                var box=new Rect(at.xMax-104+i*24,at.y+14,18,18);
                if(i<rank)PaperLook.Fill(box,PaperLook.Crimson);
                PaperLook.Frame(box,PaperLook.Ink);
            }
            PaperLook.Say(new Rect(at.x+12,at.y+42,at.width-24,30),Effect(id,Mathf.Max(1,mine?rank:next)),23,PaperLook.Ink);
            int cost=next<=4?Training.Cost(next)-Training.Cost(t.Rank[row]):0; // Points a press takes.
            string ask=next>4?"Highest rank":!mine && t.Rank[row]>0?"Switch for free":$"Rank {next} for {(cost==1?"1 point":cost+" points")}";
            PaperLook.Say(new Rect(at.x+12,at.y+74,at.width-120,30),ask,23,can?PaperLook.Crimson:PaperLook.Faint);
            if(mine && open)PaperLook.Button(back,"UNDO",20); // Again, over the card. The press was taken above.
            if(pressed && can)set(next,col);
        }

        void BuoyView()
        {
            bool visible=local!=null && ScreenState==PortView.Sailing && latest.Panel.Buoy==0;
            if(practiceBuoy.gameObject.activeSelf!=visible) practiceBuoy.gameObject.SetActive(visible);
            if(visible)
                practiceBuoy.position=Instruments.FloatPoint.U()+Vector3.up*ocean.DisplayHeight(Instruments.FloatPoint);
        }

        // clear: the key that clears the intake now, E or B.
        void WorkHud(Sailor s,float w,float h,string clear)
        {
            if(menu || s.Mode==Mode.Ghost || ShowingHelm) return;
            var p=latest.Panel;
            string line="";
            if(s.Mode==Mode.Deck && latest.Hatch!=0 && Danger.AtLocker(s.Pos))
            {
                string status=p.Red!=0 ? "REDLINE · Half speed":p.Blocked!=0 ? "Intake fouled":"Normal";
                string action=s.Mode==Mode.Helm ? "N  Monitor helm":
                    p.Blocked!=0 ? $"{clear}  Clear intake  {Weed.Strand(p.Clear)}/{Weed.Strands} out":"Hold N  Monitor";
                if(s.Mode==Mode.Deck && p.Engineer>0 && latest.At(p.Engineer-1).Id!=s.Id)
                    action="In use by "+NameOf(latest.At(p.Engineer-1).Id);
                line=$"Heat {p.Heat}% {(latest.Throttle>.9f && p.Heat<100?"rising":latest.Throttle<=.9f && p.Heat>0?"falling":"steady")} · {status} / {action}";
                if(p.Forecast>0) line+=$"    Redline in {p.Forecast}s";
            }
            else if(Deck.Nearby(s.Pos,s.Mode,latest.Cargo)==Fixture.Chart)
            {
                // Only the original fixed-school monitor needs this secondary readout.
                if(latest.Fishing.Port.Moving || p.Navigator==0 || latest.At(p.Navigator-1).Id!=s.Id)return;
                int k=p.Contact-1;
                line=k<0 ? "No contact   /   Slow below 5 kn and turn toward birds":
                    $"SONAR    {Instruments.Depth(k):F1} m    {latest.Fishing.Group(k).Density:P0} density    "+
                    (p.Confidence<100 ? $"Resolving {p.Confidence}%":"Mackerel    /    MMB to mark");
            }
            else if(s.Mode==Mode.Deck && p.Buoy==0)
            {
                float distance=Fishery.Flat(s.World(latest.Hull)-Instruments.FloatPoint).Length();
                if(distance<8)
                {
                    float reach=Instruments.Reach(SkillsOf(Me)?.Bonus(Talent.BuoyHook)??0);
                    line=$"Practice buoy    {distance:F1} m   /   B at the rail    Hook reach {reach:F1} m";
                }
            }
            if(line.Length>0) Tile(w/2-268,h*.66f+54,536,37,line,seaGlass,DeckIcon.None,18);
        }
    }
}
