using System;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly string[] wage=new string[6];
        int page=-1;
        bool inDesk;
        Vector2 scroll;
        void ResetDesk()
        {
            page=-1;scroll=Vector2.zero;
            for(int i=0;i<6;i++) wage[i]="";
        }
        void Request(PortAction action,int target=-1)
        {
            local.PortRpc(new PortOrder{Action=action,Seat=target,Revision=board.Revision});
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
                if(b.Planning || b.Stage==TripStage.Replay)
                {
                    bool replay=b.Stage==TripStage.Replay;
                    GUILayout.Space(8);
                    GUILayout.Label("Mackerel    $25 fresh    /    $20 after 4 min    /    $12.50 after 8 min    ·    Ice locks the grade");
                    GUILayout.Label("21 min at sea. Sail north 96 m to the gulls. Return between the four lamps below 2 kn and press H.");
                    GUILayout.Label("A tow pays half for latched boxes only. Late sales never reduce the quota.");
                    if(replay) GUILayout.Label("Unfinished trip. Returning crew only. The original target and day will be restored.");
                    if(b.Online<2) GUILayout.Label("Waiting for a second player. Use Join crew on another client.");
                    else if(b.Seat(Me)!=b.Captain) GUILayout.Label("Waiting for the captain to depart.");
                    else if(GUILayout.Button(replay ? "Replay day "+b.Last.Day:
                        b.Days.Count==0 ? $"Sign ${goal} quota and depart" : "Same loadout    /    Start day "+(b.Days.Count+1),
                        GUILayout.Height(36))) Request(PortAction.Depart);
                }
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
            string result=d.Late ? "LATE TOW    /    Half price, cash only":"ON TIME";
            GUILayout.Label($"<b>DAY {d.Day}     {result}     /     {d.Ticks/50/60:00}:{d.Ticks/50%60:00} at sea</b>");
            GUILayout.Label($"Opening ${d.Opening}     Sale +${d.Gross}     Quota +${d.Credit}     Before wages ${d.Opening+d.Gross}");
            GUILayout.Label(d.Boxes.Length==0 ? "No latched boxes":
                string.Join("     ",d.Boxes.Select((c,i)=>$"Box {i+1} ×{d.InBox(i)}  ${Harbor.Price(c,d.Late)}")));
            GUILayout.Label($"Tub    {d.LooseCount} fish    "+(d.Late ? $"Lost ${d.LooseCents/100f:F2}" :
                $"Sold ${Harbor.Price(d.LooseCents,false)}")+ $"     /     Escaped {d.Escaped}    (${25*d.Escaped} fresh value)");
            if(d.Uncollected>0) GUILayout.Label($"Left out of the tub    {d.Uncollected} fish    /    No credit");
            GUILayout.Space(8);
            GUILayout.Label(paid ? "Signed by "+b.Label(d.Signer):edit ?
                "Enter a whole dollar wage for each crew member. Type 0 for no pay. Signing is final." :
                "Waiting for the captain to sign payroll.");
            var amounts=new int[6];
            bool complete=true;
            int sum=0;
            for(int j=0;j<d.Crew.Length;j++)
            {
                int i=d.Crew[j];
                GUILayout.BeginHorizontal();
                GUILayout.Label(b.Label(i)+(b.Connected(i) ? "":"    (ashore)"),GUILayout.Width(220));
                GUILayout.Label("Wallet now   $"+b.Members[i].Wallet,GUILayout.Width(170));
                if(edit)
                {
                    GUILayout.Label("Pay   $",GUILayout.Width(60));
                    wage[j]=GUILayout.TextField(wage[j],5,GUILayout.Width(90));
                    if(!int.TryParse(wage[j],System.Globalization.NumberStyles.None,
                        System.Globalization.CultureInfo.InvariantCulture,out amounts[j])) complete=false;
                    sum+=amounts[j];
                }
                else GUILayout.Label(paid ? "Paid   $"+d.Wages[j]:"Unsigned");
                GUILayout.EndHorizontal();
            }
            if(paid) GUILayout.Label($"Payroll −${d.Wages.Sum()}     /     Company at close ${d.Closing}");
            if(!edit) return;
            GUILayout.Label($"Payroll ${sum}      /      Remaining ${b.Cash-sum}");
            GUI.enabled=complete && sum<=b.Cash;
            if(GUILayout.Button("Sign and pay    /    Day "+d.Day,GUILayout.Height(34)))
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
            string alarm=seconds<=30 ? "  ·  LAST CALL":seconds<=120 ? "  ·  RETURN NOW":"";
            string route=Harbor.Inside(frame) ? Harbor.Safe(frame) ?
                (self.Mode==Mode.Deck || self.Mode==Mode.Helm ? "H   Ring sale bell now":"Get aboard to sell"):
                $"Slow below 2 kn    /    {Harbor.Speed(frame):F1} kn":
                $"Berth   {offset.Length():F0} m    {bearing:000}°    /    Enter below 2 kn";
            float toward=System.Numerics.Vector3.Dot(offset,frame.Velocity)/Mathf.Max(.1f,offset.Length());
            if(!Harbor.Inside(frame) && toward>.25f) route+=$"   ·   ~{offset.Length()/toward:F0}s";
            var old=GUI.color;
            if(seconds<=120) GUI.color=seconds<=30 ? new Color(1,.45f,.3f):new Color(1,.83f,.4f);
            GUI.Box(new Rect(width/2-230,76,460,66),
                $"<b>DAY {board.Last.Day} / 3     {seconds/60:00}:{seconds%60:00}{alarm}</b>\n"+
                $"Banked ${board.Banked}    Owed ${board.Owed}    Secured ${secured}\n"+route);
            GUI.color=old;
            if(!Harbor.Inside(frame) && offset.Length()<350)
            {
                var p=eyes.WorldToScreenPoint(Harbor.Berth.U()+Vector3.up*5);
                if(p.z>0) GUI.Box(new Rect(p.x/GUI.matrix.m00-83,height-p.y/GUI.matrix.m11,166,25),"BUYER    /    2 kn");
            }
        }
    }
}
