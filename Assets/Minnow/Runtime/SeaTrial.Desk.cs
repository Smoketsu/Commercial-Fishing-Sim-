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
        int quoteRevision=-1;
        Installation quoted;
        float saleHeld;
        bool inDesk;
        Vector2 scroll;
        void ResetDesk()
        {
            saleHeld=0;reviewRevision=-1;quoteRevision=-1;page=-1;scroll=Vector2.zero;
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
                inDesk=AtPier;ashore=false;section=Stop.Desk;tryKit=RailKit.None;menu=voiceSettings=false;EndGrip();jump=false;
                if(inDesk) Unlock();
                else {Lock();yaw=pitch=0;wasLocal=true;atHelm=exterior=false;}
            }
            return inDesk;
        }

        void Desk(float width,float height)
        {
            string place=Region.Of(board.Contract.Region).Name; // Where the current contract is fished.
            float w=Mathf.Min(790,width-32),h=Mathf.Min(770,height-28);
            Solid((width-w)/2,(height-h)/2,w,h,deep); // Signs on the quay must not show through the words.
            GUILayout.BeginArea(new Rect((width-w)/2,(height-h)/2,w,h),GUI.skin.box);
            GUILayout.BeginHorizontal();
            GUILayout.Label($"<b>{place.ToUpperInvariant()}     /     {(section==Stop.Desk?"BUYER & PAYROLL":Array.Find(Quayside.Stops,s=>s.kind==section).name.ToUpperInvariant())}     /     Q{board.Period}</b>");
            bool frozen=latest.DayClock==-2 || (company!=null && company.Frozen);
            if(!frozen && GUILayout.Button("Walk the quay    Esc",GUILayout.Width(160))) OpenDesk(Stop.None);
            if(GUILayout.Button("Disconnect",GUILayout.Width(110))) net.Shutdown();
            GUILayout.EndHorizontal();
            JoinCodeRow();
            if(!frozen)VoiceLine();
            scroll=GUILayout.BeginScrollView(scroll);
            var b=board;
            GUILayout.Label(latest.Pranks==0?"Rescues only":"Crew pranks on");
            if(frozen)
            {
                GUILayout.Label("Checkpoint write failed. Play is paused until the host retries.");
                if(net.IsHost)
                {
                    GUILayout.Label(company.Error);
                    if(GUILayout.Button("Retry the same checkpoint")) Request(PortAction.Retry);
                }
            }
            else if(section!=Stop.Desk)StopDesk(b);
            else
            {
                GuideDesk();
                int goal=b.Target>0 ? b.Target:b.Crewed ? Harbor.Target(b.Seats):0;
                GUILayout.Label($"<size=20><b>Company ${b.Cash}      Sold on time ${b.Banked}      Target {(goal==0 ? "—":"$"+goal)}</b></size>");
                GUILayout.Label($"Captain    {b.Label(b.Captain)}      /      Mate    {b.Label(b.Mate)}      /      {b.Online} in the crew");
                if(b.Target>0 && !b.Finished && b.Stage!=TripStage.Sailing)
                {
                    int left=b.Contract.Days-b.Days.Count+(b.Stage==TripStage.Replay ? 1:0);
                    int need=(b.Owed+24)/25;
                    string outlook=b.Owed==0 ? $"Target reached. Complete all {b.Contract.Days} days." :
                        need>left*24 ? $"Short ${b.Owed}. Even {left} full fresh loads cannot cover it." :
                        $"${b.Owed} to go    /    {need} fresh fish across {left} remaining trip(s)    /    Capacity {left*24}";
                    GUILayout.Label(b.Period==1 && BoatFor(b,b.Rail)==Boat.TinMinnow?outlook:$"${b.Owed} outstanding    /    {left} trip(s) remaining");
                }
                if(b.Period>1 && !b.Finished)GUILayout.Label("Contract    /    "+Terms(b.Contract));
                if(b.Finished)
                    GUILayout.Label(b.Stage==TripStage.Cleared ? $"<b>Quota met. Q{b.Period} complete.</b>" :
                        $"<b>Company lost. Short by ${b.Owed}. Final ledger only.</b>");
                if(b.Planning || b.Continue || !b.Connected(b.Captain))
                {
                    GUILayout.Space(6);
                    for(int i=0;i<b.Members.Count;i++)
                    {
                        if(!b.Connected(i)) continue;
                        GUILayout.BeginHorizontal();
                        GUILayout.Label($"{b.Label(i)}    ·    Wallet ${b.Members[i].Wallet}"+(b.Members[i].Peer==Me ? "    (you)":""));
                        if(net.IsHost && (!b.Finished || b.Continue) && i!=b.Captain && (b.Planning || b.Continue || Array.IndexOf(b.Last.Crew,i)>=0))
                        {
                            if(GUILayout.Button("Make captain",GUILayout.Width(138))) Request(PortAction.Captain,i);
                            if((b.Planning || b.Continue) && i!=b.Mate && GUILayout.Button("Make mate",GUILayout.Width(124))) Request(PortAction.Mate,i);
                        }
                        GUILayout.EndHorizontal();
                    }
                }
                if(b.Trade!=null)CommercialDesk(b);
                if(b.Planning)
                {
                    bool replay=b.Stage==TripStage.Replay;
                    if(GUILayout.Button($"View {place} chart    /    Compare grounds")){reviewing=true;refreshChart=0;}
                    GUILayout.Space(8);
                    GUILayout.Label("Mackerel    $25 fresh    /    $20 after 4 min    /    $12.50 after 8 min    ·    Ice locks the grade");
                    GUILayout.Label(Keys.Say("21 min at sea. Check the chart and watch for diving gulls. Return below 2 kn. M ties the lines. Hold H to sell."));
                    GUILayout.Label("Late return pays half for latched boxes. A sinking loses all catch. Neither earns credit.");
                    GUILayout.Label(Keys.Say("N monitors helm, chart or open hatch. B clears intake. Q braces. Open the stern hatch for P pump and T patches. Swimmers are back on deck after 35 s."));
                    if(replay)
                    {
                        GUILayout.Label($"<b>Replay day {b.Last.Day}</b> with everyone connected now. Original target and seed. Mid-trip cargo resets.");
                        GUILayout.Label("Replacements can join here. Prior wallets stay with their owners. Check officers before departing.");
                    }
                    if(!b.Crewed) GUILayout.Label("Waiting for a second player. They choose Join a crew in the main menu.");
                    else if(b.Seat(Me)!=b.Captain) GUILayout.Label("Waiting for the captain to depart.");
                    else if(GUILayout.Button(Stragglers()+(replay ? $"Replay day {b.Last.Day} with a crew of {b.Online}":
                        b.Days.Count==0 ? $"Sign ${goal} quota and depart" : "Same loadout    /    Start day "+(b.Days.Count+1)),
                        GUILayout.Height(36))) Request(PortAction.Depart);
                }
                OutfitDesk(b);
                if(GUILayout.Button(voiceSettings ? "Hide voice settings":"Crew voice    /    Enable microphone and set volume")) voiceSettings=!voiceSettings;
                if(voiceSettings) {GUILayout.Label(Keys.Say("Works here and at sea. Voices fade with distance, up to 18 m. Hold V for crew radio."));VoiceControls();}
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

        // One line with everything the crew agrees to.
        static string Terms(Contract c)
        {
            string sky=c.Weather switch{TripWeather.Fair=>"Fair weather",TripWeather.Rough=>"A strong squall every day",
                TripWeather.Freezing=>"Freezing spray",_=>"Unsettled weather"};
            return $"<b>{Region.Of(c.Region).Name}</b>    /    {c.Fish} wanted    /    ${c.Target} in {c.Days} days    /    {sky}"+
                (c.Threat==ThreatKind.None?"":$"    /    {c.Threat} reported");
        }
        // When a boat for sale goes out. item: her entry in the shop. boat: the same boat at sea.
        string Sails(Company b,Installation item,Boat boat)=>b.Trade.Owns(item)?BoatFor(b,b.Rail)==boat?"She sails on the next trip.":"She stays in port on the next trip.":
            item==Installation.Heron && b.Trade.Owns(Installation.Northbound)?"Once you own both, you pick one for each trip.":"Once bought, she sails from the next trip.";
        // The captain of a company that owns both of Tin Minnow's kits picks which one goes on her rail. b: the company on screen.
        void KitPick(Company b)
        {
            if(b.Seat(Me)!=b.Captain || !b.Trade.Owns(Installation.Net) || !b.Trade.Owns(Installation.LineKit) || BoatFor(b,b.Rail)!=Boat.TinMinnow)return;
            bool ring=b.Trade.Fit(b.Rail)==RailKit.Net; // The kit that will be fitted next.
            if(b.Continue)GUILayout.Label("The kit your contract needs is fitted when you sign. You can change it between days.");
            else if(GUILayout.Button($"Next trip:  {(ring?"Net":"LineKit")}     /     Fit the {(ring?"LineKit":"Net")} instead"))
                Request(PortAction.Rail,(int)(ring?RailKit.Longline:RailKit.Net));
        }
        // The captain of a company with both bigger boats picks which one sails. b: the company on screen.
        void BoatPick(Company b)
        {
            if(b.Seat(Me)!=b.Captain || !TwoBoats(b))return;
            bool heron=BoatFor(b,b.Rail)==Boat.BlueHeron; // The Blue Heron goes out next.
            if(GUILayout.Button($"Next trip:  {(heron?"Blue Heron":"Northbound")}     /     Take the {(heron?"Northbound":"Blue Heron")} instead"))
                Request(PortAction.Rail,(int)(heron?RailKit.None:RailKit.Drum));
            NoCrab(b);
        }
        // Warns where the Northbound would find nothing to catch. b: the company on screen.
        void NoCrab(Company b)
        {
            // Places the next trip can go that hold no crab: every contract on offer, or the one already signed.
            var bare=(b.Continue?b.Offers():new[]{b.Contract}).Select(c=>Region.Of(c.Region))
                .Where(r=>Array.IndexOf(r.Fish,MarketFish.KingCrab)<0).Select(r=>r.Name).Distinct().ToArray();
            if(bare.Length>0)GUILayout.Label($"No crab grounds in {string.Join(" or ",bare)}.");
        }
        void CommercialDesk(Company b)
        {
            foreach(var order in b.Trade.Orders)
                GUILayout.Label($"Order {order.Generation}    {order.Item}    −${order.Price}    /    {b.Label(order.Signer)}");
            if(b.Stage==TripStage.Replay){KitPick(b);BoatPick(b);} // The shop is shut, but a reload forgets the captain's pick.
            if(!b.AtCounter)return;
            bool captain=b.Seat(Me)==b.Captain;
            if(b.Continue && section==Stop.Desk)
            {
                GUILayout.Label($"<b>Contract {b.Period+1}. The captain signs one of these.</b> All fish sold on time count toward the quota.");
                var desk=b.Offers();
                for(int i=0;i<desk.Length;i++)
                {
                    var plan=Contracts.PlanFor(desk[i],b.Period+1,b.Cash,b.Trade.Owns); // How this company would fish it.
                    bool equipped=b.Equipped(desk[i]);
                    // Tin Minnow's kit is fitted on signing, but a company with both bigger boats has to pick one.
                    string how=plan==null?"":!equipped?$"    /    {plan.Gear}, ${Commercial.Cost(plan.Buy.Value)} in the shop":
                        TwoBoats(b) && BoatFor(b,b.Rail)!=(plan.Heron?Boat.BlueHeron:Boat.Northbound)?$"    /    {plan.Gear}. Pick that boat for the next trip below first":$"    /    {plan.Gear}, owned";
                    GUILayout.Label($"{Terms(desk[i])}{how}");
                    if(!b.Crewed || !captain)continue;
                    if(!equipped && plan?.Buy==Installation.Northbound && !HasNorthbound)GUILayout.Label("This game was built without the Northbound, so this job can't be signed here.");
                    else if(!equipped)GUILayout.Label($"Buy the {plan?.Buy} below before you sign this one.");
                    else if(GUILayout.Button(Stragglers()+$"Sign for ${desk[i].Target} in {desk[i].Days} days and depart"))
                        Request(PortAction.Depart,i);
                }
                if(!b.Crewed)GUILayout.Label("Two crew needed to sign the next contract.");
                else if(!captain)GUILayout.Label("Waiting for the captain to sign.");
            }
            if(!captain && section==Stop.Desk)return;
            bool boats=section!=Stop.Gear,gear=section!=Stop.Boats; // What this place sells. The desk sells both.
            if(gear)
            {
                GUILayout.Label("LineKit is Tin Minnow's small longline kit. It is fitted before the next trip. Cod $40 and halibut $55 each, iced fresh.");
                GUILayout.Label("Net is Tin Minnow's ring net. One steers, one works the winch. Alone, the autopilot steers a path you draw on the chart. It is fitted before the next trip. Mackerel $25 and herring $37.50 each, iced fresh.");
                KitPick(b);
            }
            if(boats)
            {
                GUILayout.Label("Heron is the Blue Heron, a bigger boat with a stern net, a packing line and a hold for 12 boxes. "+Sails(b,Installation.Heron,Boat.BlueHeron)+" Tin Minnow's net and line kit do not fit her.");
                if(HasNorthbound)
                    GUILayout.Label("Northbound is a 34 m crab boat with pots and four live wells. Crab $12.50 each, 20 to a basket. Half price after a minute without water. "+Sails(b,Installation.Northbound,Boat.Northbound));
                if(HasNorthbound && b.Trade.Offered(b,Installation.Northbound))NoCrab(b); // Without the Heron she sails on the very next trip, even under a contract for other fish.
                BoatPick(b);
            }
            if(b.CounterReady)GUILayout.Label(b.SimulatedFits?"Other trial orders affect the ledger only. Hull and deck models stay as they are.":
                "Orders require host fitting approval. The current contract keeps all earned credit.");
            bool listed=false; // Something is on sale here.
            foreach(Installation fit in Enum.GetValues(typeof(Installation)))
            {
                if(!b.Trade.Offered(b,fit) || !RealFit(fit) && (!b.CounterReady || fit==Installation.Northbound))continue;
                if(!(fit is Installation.Heron or Installation.Northbound?boats:gear))continue;
                listed=true;
                int cost=Commercial.Cost(fit);
                if(!captain){GUILayout.Label($"{fit}    ${cost}    /    The captain buys for the company");continue;}
                if(cost>b.Cash){GUILayout.Label($"{fit}    ${cost}    /    Short ${cost-b.Cash}");continue;}
                if(quoteRevision==b.Revision && quoted==fit)
                {
                    if(GUILayout.Button($"Confirm {fit}    −${cost}    /    ${b.Cash-cost} remaining"))
                    {
                        local.PortRpc(new PortOrder{Action=PortAction.Install,Revision=quoteRevision,
                            Trip=b.Generation,Seat=(int)fit,A=cost});
                        quoteRevision=-1;
                    }
                    if(GUILayout.Button("Cancel order"))quoteRevision=-1;
                }
                else if(GUILayout.Button($"Review {fit}    ${cost}")){quoted=fit;quoteRevision=b.Revision;}
            }
            if(!listed && section!=Stop.Desk)GUILayout.Label("Nothing on sale here now. More is offered as contracts are met.");
        }

        void Slip(Receipt d)
        {
            var b=board;
            bool paid=d.Signer>=0;
            bool edit=!paid && b.Seat(Me)==b.Captain;
            bool wreck=d.Disaster!=Loss.None;
            string result=d.Disaster==Loss.Flood ? "SANK    /    Bilge at 100+ for 10 seconds" :
                d.Disaster==Loss.Wipe ? "WIPE    /    No living crew aboard or in water" :
                d.Late ? "BACK LATE    /    Half price, cash only":"ON TIME";
            GUILayout.Label($"<b>DAY {d.Day}     {result}     /     {d.Ticks/50/60:00}:{d.Ticks/50%60:00} at sea</b>");
            for(int i=0;i<d.Awards.Length;i++)
                GUILayout.Label($"{b.Label(d.Crew[i])}    +{d.Awards[i]%1000} XP    {Training.Name(d.Awards[i]/1000)}");
            if(wreck) GUILayout.Label("Tug returned the boat. All catch lost. Previous quota credit stands.");
            GUILayout.Label($"Opening ${d.Opening}     Sale +${d.Gross}     Quota +${d.Credit}     Before wages ${d.Opening+d.Gross}");
            GUILayout.Label($"<b>{d.Deposited} deposited</b>    /    Fresh value ${d.FreshCents/100f:F2}    /    Grade loss ${d.GradeLossCents/100f:F2}    /    Trip loss ${d.OnTimeValue-d.Gross}");
            for(int k=0;k<=d.Boxes.Length;k++)
            {
                bool tub=k==d.Boxes.Length;
                if(tub && d.LooseCount==0) continue;
                string batch=tub ? "Loose tub":"Box "+(k+1);
                int count=tub ? d.LooseCount:d.InBox(k);
                int cents=tub ? d.LooseCents:d.Boxes[k];
                string paidOut=wreck ? "Lost   $0" : tub && d.Late ? "Spoiled   $0" : "Paid   $"+Harbor.Price(cents,d.Late);
                GUILayout.BeginHorizontal();
                GUILayout.Label($"{batch}    × {count}",GUILayout.Width(150));
                GUILayout.Label($"Fresh   ${count*25}",GUILayout.Width(140));
                GUILayout.Label($"Graded   ${cents/100f:F2}",GUILayout.Width(170));
                GUILayout.Label(paidOut);
                GUILayout.EndHorizontal();
            }
            foreach(var bin in d.Cargo)
            {
                string where=bin.Loose?"Tub":bin.Slot>=CommercialHold.LiveSlot?$"Well {bin.Slot-CommercialHold.LiveSlot+1}":$"Lot {bin.Slot+1}";
                int cash=wreck || bin.Loose && d.Late?0:Harbor.Price(bin.Cents,d.Late);
                GUILayout.Label($"{where}    {bin.Kind} × {bin.Count}    /    ${bin.Cents/100f:F2} graded    /    ${cash} paid");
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
            bool complete=true,high=false; // high: a wage is over the most one person can be paid.
            int sum=0;
            for(int j=0;j<d.Crew.Length;j++)
            {
                int i=d.Crew[j];
                GUILayout.BeginHorizontal();
                GUILayout.Label(b.Label(i)+(j==mine ? "  (you)":b.Connected(i) ? "":"  (offline)"),GUILayout.Width(220));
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
                    sum+=amounts[j];high|=b.Trade!=null && amounts[j]>Payday.MaxWage;
                    if(reviewing) GUILayout.Label($"+${amounts[j]}    →    Wallet ${b.Members[i].Wallet+amounts[j]}");
                }
                else GUILayout.Label(paid ? "Paid   $"+d.Wages[j]:"Unsigned");
                GUILayout.EndHorizontal();
            }
            if(paid) GUILayout.Label($"Payroll −${d.Wages.Sum()}     /     Company at close ${d.Closing}");
            if(!edit) return;
            int balance=b.Cash-sum;
            string warning=!complete ? "Enter a number in every field." : high ? $"The most one person can be paid for a day is ${Payday.MaxWage}." : balance<0 ? $"Over budget by ${-balance}" :
                sum==0 ? "Everyone gets $0." : balance==0 ? "This leaves the company empty." : "";
            GUILayout.Label($"Payroll ${sum}      /      Remaining ${balance}      {warning}");
            if(reviewing && GUILayout.Button("Edit wages")) reviewRevision=-1;
            GUI.enabled=complete && !high && balance>=0;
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
            bellSource.volume=Level(Bus.Alerts);bellSource.pitch=1;bellSource.PlayOneShot(bell);
        }


    }
}
