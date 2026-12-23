using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        int inspectJob,previewRank=1; // The Job number shown in the locker, and the rank its buttons offer.
        bool outfitting;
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

        void OutfitDesk(Company b)
        {
            int seat=b.Seat(Me);
            if(seat<0 || b.Stage==TripStage.Settlement) return;
            var a=b.Members[seat];
            var t=a.Training;
            bool edit=b.LockerOpen;
            GUILayout.Space(8);
            if(GUILayout.Button($"Training    /    {Training.Name((int)t.Focus)}    ·    Wallet ${a.Wallet}    ·    "+
                (outfitting ? "Close locker":"Open locker")))
            {
                outfitting=!outfitting;
                inspectJob=(int)t.Focus;
                previewRank=1;
            }
            if(!outfitting) return;
            int j=inspectJob=(int)Training.Jobs[GUILayout.Toolbar(System.Array.IndexOf(Training.Jobs,(Job)inspectJob),Training.Names)];
            // The skill rows this job trains: the captain has steering and sonar, everyone else has one.
            int[] rows=j==(int)Job.Captain ? new[]{j,Training.Sonar}:new[]{j};
            void Send(PortAction op,int value,int pick=0,int rank=0)=>
                local.PortRpc(new PortOrder{Action=op,Revision=b.Revision,Seat=value,A=pick,B=rank});
            string Chosen(int row)=>t.Rank[row]==0 ? "No pick":Training.Skills[row*3+t.Pick[row]]+" "+t.Rank[row];
            string selected=Chosen(j)+(rows.Length>1 ? " + "+Chosen(Training.Sonar):"");
            GUILayout.Label($"Lv {t.Level(j)}    {t.XP[j]} XP    Best {t.Best[j]}    ·    {selected}    ·    {t.Free(j)} free points");
            if(!edit) {GUILayout.Label("Loadout locked. Review your job records above.");return;}
            if((int)t.Focus!=j && GUILayout.Button("Train "+Training.Name(j)+" next trip")) Send(PortAction.Train,j);
            GUILayout.Label("All trained jobs apply when you operate their equipment. First rank unlocks at 60 XP.");
            previewRank=1+GUILayout.Toolbar(previewRank-1,new[]{"Rank 1 · 1 pt","Rank 2 · 2 pts","Rank 3 · 4 pts","Rank 4 · 6 pts"});
            bool enabled=GUI.enabled;
            foreach(int row in rows)
            {
                if(rows.Length>1) GUILayout.Label(row==Training.Sonar ? "Sonar    /    One skill, from the same points":"Steering    /    One skill");
                for(int col=0;col<3;col++)
                {
                    int id=3*row+col;
                    GUI.enabled=enabled && t.CanSet(row,col,previewRank) && (t.Rank[row]!=previewRank || t.Pick[row]!=col);
                    if(GUILayout.Button(Training.Skills[id]+"    /    "+Effect(id,previewRank))) Send(PortAction.Spec,row,col,previewRank);
                }
                GUI.enabled=enabled;
                if(t.Rank[row]>0 && GUILayout.Button("Refund this row for free")) Send(PortAction.Spec,row);
            }
            GUILayout.Label("Personal gear    /    Paid from your wallet and equipped for this run");
            void Buy(Gear item,int price,string label)
            {
                GUI.enabled=enabled && !t.Has(item) && a.Wallet>=price;
                if(GUILayout.Button((t.Has(item) ? "Equipped":("$"+price))+"    "+label)) Send(PortAction.Buy,(int)item);
                GUI.enabled=enabled;
            }
            Buy(Gear.Boots,50,"Grip boots    /    20% less shove from a severe squall");
            Buy(Gear.Coat,75,"Insulated coat    /    Back on deck 5 seconds sooner");
        }

        void BuoyView()
        {
            bool visible=local!=null && ScreenState==PortView.Sailing && latest.Panel.Buoy==0;
            if(practiceBuoy.gameObject.activeSelf!=visible) practiceBuoy.gameObject.SetActive(visible);
            if(visible)
                practiceBuoy.position=Instruments.FloatPoint.U()+Vector3.up*ocean.DisplayHeight(Instruments.FloatPoint);
        }

        void WorkHud(Sailor s,float w,float h)
        {
            if(menu || s.Mode==Mode.Ghost || ShowingHelm) return;
            var p=latest.Panel;
            string line="";
            if(s.Mode==Mode.Deck && latest.Hatch!=0 && Danger.AtLocker(s.Pos))
            {
                string status=p.Red!=0 ? "REDLINE · Half speed":p.Blocked!=0 ? "Intake fouled":"Normal";
                string action=s.Mode==Mode.Helm ? "N  Monitor helm":
                    p.Blocked!=0 ? $"B  Clear intake  {Weed.Strand(p.Clear)}/{Weed.Strands} out":"Hold N  Monitor";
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
