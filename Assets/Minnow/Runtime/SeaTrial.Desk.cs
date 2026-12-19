using System;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly string[] wage=new string[6];
        int page=-1,reviewRevision=-1;
        const float SaleSeconds=.85f;
        float saleHeld;
        bool inDesk;
        Vector2 scroll;
        void ResetDesk()
        {
            saleHeld=0;reviewRevision=-1;page=-1;scroll=Vector2.zero;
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
                inDesk=AtPier;menu=false;EndGrip();jump=false;
                if(inDesk) Unlock();
                else {Lock();yaw=pitch=0;wasLocal=true;atHelm=exterior=false;}
            }
            return inDesk;
        }

        void Desk(float width,float height)
        {
            float w=Mathf.Min(790,width-32),h=Mathf.Min(770,height-28);
            GUILayout.BeginArea(new Rect((width-w)/2,(height-h)/2,w,h),GUI.skin.box);
            GUILayout.BeginHorizontal();
            GUILayout.Label("<b>GULL INLET     /     BUYER & PAYROLL     /     Q1</b>");
            if(GUILayout.Button("Disconnect",GUILayout.Width(110))) net.Shutdown();
            GUILayout.EndHorizontal();
            scroll=GUILayout.BeginScrollView(scroll);
            var b=board;
            bool frozen=latest.DayClock==-2 || (company!=null && company.Frozen);
            if(frozen)
            {
                GUILayout.Label("Checkpoint write failed. Play is paused until the host retries.");
                if(net.IsHost)
                {
                    GUILayout.Label(company.Error);
                    if(GUILayout.Button("Retry the same checkpoint")) Request(PortAction.Retry);
                }
            }
            else
            {
                int goal=b.Target>0 ? b.Target:b.Online>=2 ? Harbor.Target(b.Online):0;
                GUILayout.Label($"<size=20><b>Company ${b.Cash}      Sold on time ${b.Banked}      Target {(goal==0 ? "—":"$"+goal)}</b></size>");
                GUILayout.Label($"Captain    {b.Label(b.Captain)}      /      Mate    {b.Label(b.Mate)}      /      {b.Online} aboard");
                if(b.Target>0 && !b.Finished && b.Stage!=TripStage.Sailing)
                {
                    int left=3-b.Days.Count+(b.Stage==TripStage.Replay ? 1:0);
                    int need=(b.Owed+24)/25;
                    string outlook=b.Owed==0 ? "Target reached. Complete all three days." :
                        need>left*24 ? $"Short ${b.Owed}. Even {left} full fresh loads cannot cover it." :
                        $"${b.Owed} to go    /    {need} fresh fish across {left} remaining trip(s)    /    Capacity {left*24}";
                    GUILayout.Label(outlook);
                }
                if(b.Finished)
                    GUILayout.Label(b.Stage==TripStage.Cleared ? "<b>Quota met. Q1 complete.</b>" :
                        $"<b>Company lost. Short by ${b.Owed}. Final ledger only.</b>");
                if(b.Planning || !b.Connected(b.Captain))
                {
                    GUILayout.Space(6);
                    for(int i=0;i<b.Members.Count;i++)
                    {
                        if(!b.Connected(i)) continue;
                        GUILayout.BeginHorizontal();
                        GUILayout.Label($"{b.Label(i)}    ·    Wallet ${b.Members[i].Wallet}"+(b.Members[i].Peer==Me ? "    (you)":""));
                        if(net.IsHost && !b.Finished && i!=b.Captain && (b.Planning || Array.IndexOf(b.Last.Crew,i)>=0))
                        {
                            if(GUILayout.Button("Make captain",GUILayout.Width(138))) Request(PortAction.Captain,i);
                            if(b.Planning && i!=b.Mate && GUILayout.Button("Make mate",GUILayout.Width(124))) Request(PortAction.Mate,i);
                        }
                        GUILayout.EndHorizontal();
                    }
                }
                if(b.Planning)
                {
                    bool replay=b.Stage==TripStage.Replay;
                    GUILayout.Space(8);
                    GUILayout.Label("Mackerel    $25 fresh    /    $20 after 4 min    /    $12.50 after 8 min    ·    Ice locks the grade");
                    GUILayout.Label("21 min at sea. Sail north 96 m to the gulls. Return below 2 kn. M ties the lines. Hold H to sell.");
                    GUILayout.Label("Late return pays half for latched boxes. A sinking or wipe loses all catch. Neither earns credit.");
                    GUILayout.Label("N monitors helm, chart or open hatch. B clears intake. Q braces. Open the stern hatch for P pump and T patches. Rescue swimmers within 35 s.");
                    if(replay)
                    {
                        GUILayout.Label($"<b>Replay day {b.Last.Day}</b> with the crew aboard now. Original target and seed. Mid-trip cargo resets.");
                        GUILayout.Label("Replacements can join here. Prior wallets stay with their owners. Check officers before departing.");
                    }
                    if(b.Online<2) GUILayout.Label("Waiting for a second player. Use Join crew on another client.");
                    else if(b.Seat(Me)!=b.Captain) GUILayout.Label("Waiting for the captain to depart.");
                    else if(GUILayout.Button(replay ? $"Replay day {b.Last.Day} with {b.Online} aboard":
                        b.Days.Count==0 ? $"Sign ${goal} quota and depart" : "Same loadout    /    Start day "+(b.Days.Count+1),
                        GUILayout.Height(36))) Request(PortAction.Depart);
                }
                OutfitDesk(b);
                if(GUILayout.Button(voiceSettings ? "Hide voice settings":"Crew voice    /    Enable microphone and set volume")) voiceSettings=!voiceSettings;
                if(voiceSettings) {GUILayout.Label("Voice transmits only at sea. Hold V for radio.");VoiceControls();}
                int settled=b.Days.Count-(b.Stage==TripStage.Replay || b.Stage==TripStage.Sailing ? 1:0);
                if(settled>0)
                {
                    GUILayout.Space(10);
                    GUILayout.BeginHorizontal();
                    for(int j=0;j<settled;j++)
                        if(GUILayout.Button("Day "+(j+1)+" receipt")) page=j;
                    GUILayout.EndHorizontal();
                    Slip(b.Days[page<0 ? settled-1:Math.Min(page,settled-1)]);
                }
            }
            GUILayout.EndScrollView();
            GUILayout.EndArea();
        }

        void Slip(Receipt d)
        {
            var b=board;
            bool paid=d.Signer>=0;
            bool edit=!paid && b.Seat(Me)==b.Captain;
            bool wreck=d.Disaster!=Loss.None;
            string result=d.Disaster==Loss.Flood ? "SANK    /    Bilge at 100+ for 10 seconds" :
                d.Disaster==Loss.Wipe ? "WIPE    /    No living crew aboard or in water" :
                d.Late ? "LATE TOW    /    Half price, cash only":"ON TIME";
            GUILayout.Label($"<b>DAY {d.Day}     {result}     /     {d.Ticks/50/60:00}:{d.Ticks/50%60:00} at sea</b>");
            for(int i=0;i<d.Awards.Length;i++)
                GUILayout.Label($"{b.Label(d.Crew[i])}    +{d.Awards[i]%1000} XP    {Training.Names[d.Awards[i]/1000]}");
            if(wreck) GUILayout.Label("Tug returned the boat. All catch lost. Everyone revived. Previous quota credit stands.");
            GUILayout.Label($"Opening ${d.Opening}     Sale +${d.Gross}     Quota +${d.Credit}     Before wages ${d.Opening+d.Gross}");
            GUILayout.Label($"<b>{d.Deposited} deposited</b>    /    Fresh value ${25*d.Deposited}    /    Grade loss ${d.GradeLossCents/100f:F2}    /    Trip loss ${d.OnTimeValue-d.Gross}");
            for(int k=0;k<=d.Boxes.Length;k++)
            {
                bool tub=k==d.Boxes.Length;
                if(tub && d.LooseCount==0) continue;
                string batch=tub ? "Loose tub":"Box "+(k+1);
                int count=tub ? d.LooseCount:d.InBox(k);
                int cents=tub ? d.LooseCents:d.Boxes[k];
                string paidOut=wreck ? "Lost   $0" : tub && d.Late ? "Lost at tow   $0" : "Paid   $"+Harbor.Price(cents,d.Late);
                GUILayout.BeginHorizontal();
                GUILayout.Label($"{batch}    × {count}",GUILayout.Width(150));
                GUILayout.Label($"Fresh   ${count*25}",GUILayout.Width(140));
                GUILayout.Label($"Graded   ${cents/100f:F2}",GUILayout.Width(170));
                GUILayout.Label(paidOut);
                GUILayout.EndHorizontal();
            }
            GUILayout.Label($"Excluded    {d.Escaped} escaped    /    {d.Uncollected} outside tub    ·    Buyer rounds each batch after discounts.");
            GUILayout.Space(8);
            bool reviewing=edit && reviewRevision==b.Revision;
            int mine=Array.IndexOf(d.Crew,b.Seat(Me));
            if(paid)
            {
                string share=mine<0 ? "Off this manifest":$"Your wage   ${d.Wages[mine]}";
                GUILayout.Label($"<size=16><b>{share}    /    Signed by {b.Label(d.Signer)}</b></size>");
            }
            else GUILayout.Label(!edit ? $"Waiting for {b.Label(b.Captain)} to sign payroll." : reviewing ?
                "<b>Review every payment. Signing is final and visible to the entire crew.</b>" :
                "Enter whole dollars for everyone, including yourself. Type 0 for no pay.");
            var amounts=new int[6];
            bool complete=true;
            int sum=0;
            for(int j=0;j<d.Crew.Length;j++)
            {
                int i=d.Crew[j];
                GUILayout.BeginHorizontal();
                GUILayout.Label(b.Label(i)+(j==mine ? "  (you)":b.Connected(i) ? "":"  (ashore)"),GUILayout.Width(220));
                GUILayout.Label("Wallet now   $"+b.Members[i].Wallet,GUILayout.Width(170));
                if(edit)
                {
                    if(!reviewing)
                    {
                        GUILayout.Label("Pay   $",GUILayout.Width(60));
                        wage[j]=GUILayout.TextField(wage[j],5,GUILayout.Width(90));
                    }
                    if(!int.TryParse(wage[j],System.Globalization.NumberStyles.None,
                        System.Globalization.CultureInfo.InvariantCulture,out amounts[j])) complete=false;
                    sum+=amounts[j];
                    if(reviewing) GUILayout.Label($"+${amounts[j]}    →    Wallet ${b.Members[i].Wallet+amounts[j]}");
                }
                else GUILayout.Label(paid ? "Paid   $"+d.Wages[j]:"Unsigned");
                GUILayout.EndHorizontal();
            }
            if(paid) GUILayout.Label($"Payroll −${d.Wages.Sum()}     /     Company at close ${d.Closing}");
            if(!edit) return;
            int balance=b.Cash-sum;
            string warning=!complete ? "Enter a number in every field." : balance<0 ? $"Over budget by ${-balance}" :
                sum==0 ? "Everyone gets $0." : balance==0 ? "This leaves the company empty." : "";
            GUILayout.Label($"Payroll ${sum}      /      Remaining ${balance}      {warning}");
            if(reviewing && GUILayout.Button("Edit wages")) reviewRevision=-1;
            GUI.enabled=complete && balance>=0;
            if(!reviewing)
            {
                if(GUILayout.Button("Review payroll",GUILayout.Height(34))) reviewRevision=b.Revision;
            }
            else if(GUILayout.Button($"Sign day {d.Day} and pay ${sum}",GUILayout.Height(34)))
                local.PortRpc(new PortOrder{Action=PortAction.Payroll,Revision=b.Revision,
                    A=amounts[0],B=amounts[1],C=amounts[2],D=amounts[3],E=amounts[4],F=amounts[5]});
            GUI.enabled=true;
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
            if(!bell)
            {
                var samples=new float[48000];
                for(int i=0;i<samples.Length;i++)
                {
                    float t=i/48000f;
                    samples[i]=.22f*Mathf.Min(1,i/80f)*Mathf.Exp(-6*t)*
                        (Mathf.Sin(t*3270)+.54f*Mathf.Sin(t*7340)+.24f*Mathf.Sin(t*11270));
                }
                bell=AudioClip.Create("Harbor bell",samples.Length,1,48000,false);
                bell.SetData(samples,0);
            }
            bellSource.pitch=1;bellSource.PlayOneShot(bell);
        }

        void ReturnHud(float width,float height,Frame frame,Sailor self)
        {
            if(board==null || menu || latest.DayClock<=0) return;
            var offset=Harbor.Offset(frame);
            float bearing=Mathf.Repeat(Mathf.Atan2(offset.X,offset.Z)*Mathf.Rad2Deg,360);
            int seconds=(latest.DayClock+49)/50;
            var cargo=latest.Fishing.Hold;
            int secured=Harbor.Secured(cargo);
            int sale=secured+Harbor.Price(cargo.CurrentCents,false);
            float toward=System.Numerics.Vector3.Dot(offset,frame.Velocity)/Mathf.Max(.1f,offset.Length());
            bool inbound=!Harbor.Inside(frame) && toward>.25f;
            float eta=offset.Length()/Mathf.Max(.25f,toward)+15;
            bool tight=inbound && eta>=seconds;
            string alarm=seconds<=30 ? "  ·  LAST CALL":board.Tied ? "  ·  TIED":
                seconds<=120 ? "  ·  RETURN NOW":tight ? "  ·  LITTLE TIME":seconds<=180 ? "  ·  PLAN RETURN":"";
            string route;
            if(board.Lines==0) route="Leave the lamps    /    Fishing grounds 96 m north";
            else if(!Harbor.Inside(frame))
            {
                route=$"Buyer   {offset.Length():F0} m   {bearing:000}°    /    Approach below {Harbor.DockLimit(DockSkill):F1} kn";
                if(inbound) route+=$"   ·   ~{eta:F0}s   /   {seconds-eta:+0;-0;0}s spare";
            }
            else if(!Harbor.Safe(frame,DockSkill)) route=$"Slow below {Harbor.DockLimit(DockSkill):F1} kn    /    {Harbor.Speed(frame):F1} kn";
            else if(self.Mode!=Mode.Deck && self.Mode!=Mode.Helm) route="Get aboard to handle lines or sell";
            else if(!board.Tied) route="M   Tie up    /    Clock runs until the sale";
            else if(saleHeld>0) route=$"End day for ${sale}    {saleHeld/SaleSeconds:P0}    /    Release H to cancel";
            else route="M   Cast off     /     Hold H to end day   •   "+(sale==0 ? "EMPTY   $0":"$"+sale);
            int atRisk=latest.Fishing.Pending;
            string extra=atRisk==0 ? "":$"    {atRisk} unsold";
            var old=GUI.color;
            if(seconds<=120 || tight) GUI.color=seconds<=30 ? new Color(1,.45f,.3f):new Color(1,.83f,.4f);
            GUI.Box(new Rect(Mathf.Min(width/2-272,width-864),76,544,66),
                $"<b>DAY {board.Last.Day} / 3     {seconds/60:00}:{seconds%60:00}{alarm}</b>\n"+
                $"Owed ${board.Owed}    Sale ${sale}    Tow ${Harbor.Secured(cargo,true)} cash only{extra}\n"+route);
            GUI.color=old;
            if(!Harbor.Inside(frame) && offset.Length()<350)
            {
                var p=eyes.WorldToScreenPoint(Harbor.Berth.U()+Vector3.up*5);
                if(p.z>0) GUI.Box(new Rect(p.x/GUI.matrix.m00-83,height-p.y/GUI.matrix.m11,166,25),$"BUYER    /    {Harbor.DockLimit(DockSkill):F1} kn");
            }
        }
    }
}
