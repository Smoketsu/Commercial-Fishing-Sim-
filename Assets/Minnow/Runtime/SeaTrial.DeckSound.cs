using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        enum Bus { Master, Crew, Machinery, Sea, Environment, Gear, Alerts }
        static readonly string[] channels={"Master","Crew voice","Machinery","Sea and weather","Environment","Gear","Interface and warnings"};
        readonly float[] levels=new float[7];
        float Level(Bus bus)=>levels[0]*levels[(int)bus];
        public float EnvironmentGain=>Level(Bus.Environment)*mix.Outside;
        DeckMix mix;
        AudioSource engine,exhaust,pump,breeze,quay,sideWater,boatHorn;
        AudioLowPassFilter sideFilter;
        float sideIntensity;
        int lastSideClip=-1;
        bool dieselRunning;
        const float BigEngine=.72f;     // Engine speed and pitch aboard the Blue Heron and the Northbound, as a share of Tin Minnow's.
        const float HornReach=700;      // Metres at which the boat's horn can no longer be heard.
        readonly AudioSource[] details=new AudioSource[6];
        readonly Bus[] routes=new Bus[6];
        readonly float[] intensity=new float[6];
        readonly AudioLowPassFilter[] tone=new AudioLowPassFilter[5];
        readonly System.Random detailRandom=new System.Random(9078);
        float nextSlap,nextCreak,nextQuay,lastShift,captionEnd,rulesUntil;
        int lastGear,variant;
        string caption;
        bool underway;
        static readonly string[] slap={"Slap0","Slap1","Slap2"},fishHit={"Fish0","Fish1","Fish2"};
        readonly System.Collections.Generic.Dictionary<string,AudioClip> library=new System.Collections.Generic.Dictionary<string,AudioClip>();

        AudioSource Emitter(string name,Transform parent,V p,float reach=16)
        {
            var go=new GameObject(name);
            go.transform.SetParent(parent,false);
            go.transform.localPosition=p.U();
            var a=go.AddComponent<AudioSource>();
            a.playOnAwake=false;a.dopplerLevel=0;a.spatialBlend=1;a.minDistance=2;
            a.maxDistance=reach;a.rolloffMode=AudioRolloffMode.Linear;
            a.priority=154;
            return a;
        }

        void PrepareDeckSound()
        {
            foreach(var clip in Resources.LoadAll<AudioClip>("DeckAudio"))library[clip.name]=clip;
            AudioSource Bed(string clip,V p,int index,float spatial)
            {
                var a=Emitter(clip,view.hull,p,32);
                a.clip=library[clip];a.loop=true;a.spatialBlend=spatial;
                tone[index]=a.gameObject.AddComponent<AudioLowPassFilter>();
                tone[index].cutoffFrequency=20000;
                return a;
            }
            engine=Bed("Block",Deck.Hatch-V.UnitY*.4f,0,.52f);
            exhaust=Bed("Exhaust",new V(.2f,.09f,-5.15f),1,.74f);
            sideWater=Emitter("Plating wash",view.hull,V.Zero);
            sideFilter=sideWater.gameObject.AddComponent<AudioLowPassFilter>();
            pump=Bed("Bilge",Deck.Hatch,2,1);
            boatHorn=Emitter("Boat horn",view.hull,V.Zero,HornReach);
            boatHorn.clip=library["Horn"];boatHorn.loop=true;boatHorn.minDistance=14;boatHorn.volume=0;
            breeze=Bed("Air",V.Zero,3,0);
            quay=Emitter("Pier winch",transform,V.Zero,78);
            quay.transform.position=(Harbor.Berth+new V(-12,1,-4)).U();
            quay.clip=library["Winch"];
            tone[4]=quay.gameObject.AddComponent<AudioLowPassFilter>();
            for(int i=0;i<details.Length;i++)details[i]=Emitter("Deck event",view.hull,V.Zero);
            // Load critical events on setup, never on the first bite or warning.
            click=FieldAudio.Load("ReelClick");
            biteRatchet=FieldAudio.Load("ReelDrag");
            bell=FieldAudio.Load("Bell");
            for(int k=1;k<hits.Length;k++)
                if(k!=(int)FishImpact.Deck)hits[k]=FieldAudio.Load("Hit"+(FishImpact)k);
            PrepareRainAudio();
            PrepareDangerAudio();
        }
        void Caption(string text,float seconds=1.65f)
        {
            if(menu || !captions || captionEnd>Time.unscaledTime && caption=="Reel running · Your rod")return;
            caption=text;captionEnd=Time.unscaledTime+seconds;
        }
        void Spot(string clip,V pos,float gain,Bus bus=Bus.Gear,string words=null)
        {
            if(library.TryGetValue(clip,out var sound))Spot(sound,pos,gain,bus,words);
            else Debug.LogError("No sound file named "+clip); // A sound must never stop the rest of the frame.
        }
        void Spot(AudioClip clip,V pos,float gain,Bus bus,string words)
        {
            if(words!=null && !menu && (eyes.transform.position-view.hull.TransformPoint(pos.U())).sqrMagnitude<225)
                Caption(words);
            // One reserved lane for machinery. Never queue a backlog behind an impact.
            int i=bus==Bus.Machinery ? 5:0;
            if(i==0)
            {
                while(i<5 && details[i].isPlaying)i++;
                if(i==5)return;
            }
            var a=details[i];
            a.transform.localPosition=pos.U();
            a.clip=clip;routes[i]=bus;intensity[i]=gain;
            a.volume=gain*Level(bus);a.Play();
        }

        void StopDeckSound()
        {
            underway=false;mix=default;
            StopWinchAudio();
            engine.Stop();exhaust.Stop();dieselRunning=false;
            sideWater.Stop();lastSideClip=-1;
            pump.Stop();breeze.Stop();quay.Stop();boatHorn.Stop();boatHorn.volume=0;
            foreach(var a in details)a.Stop();
            foreach(var a in leaks)a.Stop();
            if(reelAudio)reelAudio.Stop();
            if(skiWash)skiWash.Stop();
            EndParty();
            nextClick=captionEnd=rulesUntil=cancelledUntil=0;caption=null;lastGear=0;
            marks.Clear();
            StopWeather();
        }

        void ObserveDeck(Snapshot n)
        {
            bool continuous=DeckDisplay.Continuous(latest.Tick,n.Tick,latest.Epoch,n.Epoch);
            bool active=n.DayClock>=0 && !n.RecoveryClock.Active && n.Get(Me).Id!=0;
            if(!continuous || !active || latest.RecoveryClock.Active || latest.DayClock<0 || latest.Get(Me).Id==0)
            {
                if(underway)StopDeckSound();
                if(active)rulesUntil=Time.unscaledTime+4;
                bottomKnown=false;
                return;
            }
            if(n.Pranks!=latest.Pranks)rulesUntil=Time.unscaledTime+4;
            int oldRail=latest.Fishing.Owned(Me);
            if(oldRail>=0 && n.Fishing.At(oldRail).Owner!=Me)
            {
                if(reelAudio)reelAudio.Stop();
                nextClick=0;captionEnd=0;
            }
            if(oldRail>=0 && DeckDisplay.OwnBite(Me,latest.Fishing.At(oldRail),n.Fishing.At(oldRail)))StartBite();
            DangerSounds(n);
            DepthSounds(n);
            CrewSounds(n);
            // The chain shakes the whole hull, so everybody aboard hears it just ahead of them.
            if(n.Anchored!=latest.Anchored && n.Anchored!=AnchorState.Holding)
                Spot("AnchorChain",Chest(n.Get(Me),n.Hull)+V.UnitZ*4,.6f,Bus.Gear,n.Anchored==AnchorState.Up?"Anchor up":"Anchor chain running");
            ImpactSound(n);
            var water=n.Risk.Water;
            var prev=latest.Risk.Water;
            if(latest.Panel.Blocked!=0 && n.Panel.Blocked==0)
                Spot(flushClip,Deck.Hatch,.55f,Bus.Machinery,"Intake flowing");
            RepairSounds(n);
            if(prev.Pump!=water.Pump)
                Spot("Shift",Deck.Hatch,.58f,Bus.Machinery,water.Pump!=0?"Pump running":"Pump stopped");
            if(prev.Holes!=water.Holes)
            {
                for(int side=1;side<=2;side++)
                {
                    if(prev.Open(side)==water.Open(side))continue;
                    string where=side==1?"Port":"Starboard";
                    if(water.Open(side))Caption("Leak · "+where);
                    else Spot("Patch",Danger.Seam(side),.75f,Bus.Gear,where+" seam sealed");
                }
            }
            if(n.Horn && !latest.Horn)Caption("Boat horn");
            if(n.Hatch!=latest.Hatch) Spot("Latch",Deck.Hatch,.47f);
            var chest=n.Hull.Local(Callouts.Point(Anchor.Ice,n.Hull,n.Fishing));
            var old=latest.Fishing.Hold;var h=n.Fishing.Hold;
            if(n.Ice!=latest.Ice)Spot("Latch",chest,.6f);
            if(h.Slots>old.Slots)Spot("Latch",Deck.Pad(h.Slots-1),.8f,Bus.Gear,"Box secured");
            else if(h.Stage!=old.Stage && h.Stage is Pack.Iced or Pack.Closed)
                Spot(h.Stage==Pack.Iced?"Ice":"Latch",chest,.66f,Bus.Gear,h.Stage==Pack.Iced?"Ice added":"Box sealed");
            bool landed=false;
            for(int i=0;i<6;i++)
            {
                var a=latest.Fishing.At(i);var b=n.Fishing.At(i);
                // The line and the rod are heard from whoever holds them.
                if(b.Owner!=0 && a.Phase!=b.Phase && (b.Phase==RodPhase.Waiting || b.Phase==RodPhase.Broken))
                {
                    bool cast=b.Phase==RodPhase.Waiting; // Otherwise the line has just parted.
                    Spot(cast?"Cast":"Snap",Chest(n.Get(b.Owner),n.Hull),cast ? .35f:.7f,Bus.Gear,b.Owner==Me && !cast?"Line parted":null);
                }
                if(a.Owner==Me && b.Owner==Me && a.Fish==b.Fish && n.Get(Me).Gloves==0 &&
                    FishGrip.Beat(b)>0 && FishGrip.Beat(b)<FishGrip.Peak && FishGrip.Beat(a)<=0)
                    Spot(fishHit[variant++%3],n.Get(Me).Pos+V.UnitY,.28f,Bus.Gear,"Fish thrashing");
                if(!landed && n.Fishing.Event(i)==latest.Fishing.Event(i) && b.Phase==RodPhase.Loose && a.Phase!=RodPhase.Loose && a.Fish==b.Fish)
                {
                    Spot(fishHit[variant++%3],b.Point,.73f,Bus.Gear,"Fish on deck");
                    landed=true;
                }
                var s=n.At(i);
                if(s.Id==0)continue;
                var past=latest.Get(s.Id);
                if(past.Id==0)continue;
                if(s.Hands==HandPose.Fumble && past.Hands!=HandPose.Fumble && s.Id==Me)
                    Caption("Fish slipped");
                if(s.Gloves!=past.Gloves && s.Id==Me)
                    Spot("Latch",s.Pos+V.UnitY,.18f,Bus.Gear,s.Gloves!=0?"Gloves on":"Gloves returned");
                if(s.Mode==Mode.Deck && (past.Mode==Mode.Climbing || Danger.Wet(past.Mode)) &&
                    (s.Id==Me || (eyes.transform.position-s.World(n.Hull).U()).sqrMagnitude<196))
                    Caption(NameOf(s.Id)+" aboard");
            }
        }

        // Chest height of a sailor in deck metres, on deck, ashore or in the air.
        static V Chest(Sailor s,Frame hull)=>hull.Local(s.World(hull))+V.UnitY;
        // Shoves, grabs, throws and falls. n: the new snapshot. latest is still the one before it.
        void CrewSounds(Snapshot n)
        {
            for(int i=0;i<6;i++)
            {
                var s=n.At(i);
                var past=latest.Get(s.Id); // The same person a moment ago.
                if(s.Id==0 || past.Id==0 || s.Mode==past.Mode)continue;
                var at=Chest(s,n.Hull);
                if(s.Mode==Mode.Stagger)Spot(variant++%2==0?"Shove0":"Shove1",at,.7f);
                else if(s.Mode==Mode.Held)Spot(hits[(int)FishImpact.Gloves],at,.4f,Bus.Gear,null);
                else if(s.Mode==Mode.Air && past.Mode==Mode.Held)Spot("Whoosh",at,.55f);
                else if(s.Mode==Mode.Down)Spot("Thud",at-V.UnitY,.75f);
            }
        }

        void Diesel(float power,float load)
        {
            // Start both recorded six-second stems together. Keep their
            // sample clocks together across throttle changes and radio fades.
            // The two big boats have a slower, deeper engine than Tin Minnow.
            engine.pitch=exhaust.pitch=mix.Pitch*(Deck.Big?BigEngine:1)*(1+.06f*TuneNow.Share); // A tuned engine runs a little higher.
            engine.volume=power*mix.BlockGain;
            exhaust.volume=power*mix.ExhaustGain(load);
            if(power<=.001f)
            {
                if(dieselRunning){engine.Stop();exhaust.Stop();dieselRunning=false;}
                return;
            }
            if(dieselRunning)return;
            double start=AudioSettings.dspTime+.055;
            engine.PlayScheduled(start);exhaust.PlayScheduled(start);
            dieselRunning=true;
        }

        // The boat's own horn, for as long as the captain holds the key. Every player hears it from the wheelhouse roof.
        // power: loudness of the machinery now, 0 to 1. dt: seconds since the last frame.
        void SoundHorn(float power,float dt)
        {
            boatHorn.transform.localPosition=new Vector3(0,Lookout.Top+.5f,Lookout.Edge.Z);
            float wanted=display.Horn?power*(1-.35f*mix.Room):0; // Quieter inside the wheelhouse, which it stands on.
            // The air takes a moment to build up and to die away. Without that, each end would click.
            Mix(boatHorn,Mathf.MoveTowards(boatHorn.volume,wanted,dt*(wanted>boatHorn.volume?9:6)),Deck.Pick(2,1.5f,1)); // The smaller the boat, the higher her horn.
        }
        void DeckSound(Sailor s,bool stalled)
        {
            float now=Time.unscaledTime;
            float dt=Time.unscaledDeltaTime;
            if(stalled || display.DayClock<0)
            {
                if(underway)StopDeckSound();
                return;
            }
            if(!underway)
            {
                underway=true;nextSlap=now+1;nextCreak=now+3;nextQuay=now+2;
                lastGear=display.Throttle<-.04f?-1:0;
            }
            var f=display.Hull;
            float room=exterior || !s.Local || s.Mode==Mode.Lookout ? 0:Deck.Big ? (Danger.InCabin(s.Pos)?1:0):Mathf.Clamp01((s.Pos.Z-.73f)*1.65f)*Mathf.Clamp01((1.55f-Mathf.Abs(s.Pos.X))*3);
            mix.Step(dt,display.Throttle,display.Panel.Red!=0,room,muffled,Radiocall);
            if(NetAboard)WinchSound();
            float speed=Mathf.Clamp01(Harbor.Speed(f)/15);
            float weather=Mathf.Clamp01(ocean.Severity*.5f);
            for(int i=0;i<contactSources.Length;i++)
                if(contactSources[i].isPlaying)contactSources[i].volume=contactLevel[i]*contactVolume*Level(Bus.Gear);
            float power=Level(Bus.Machinery)*mix.RadioGain*(1-.67f*mix.Under);
            float drive=mix.Drive;
            float distance=exterior ? 1:1-Mathf.InverseLerp(7,30,(eyes.transform.position-view.hull.position).magnitude);
            float throttle=display.Throttle;
            float load=Mathf.Clamp01(drive*1.25f-speed*.5f+(display.Panel.Red!=0?.21f:0));
            float filter=Mathf.Lerp(Mathf.Lerp(18000,2400,mix.Room),710,mix.Under);
            for(int i=2;i<tone.Length;i++)tone[i].cutoffFrequency=filter;
            tone[0].cutoffFrequency=DeckDisplay.EaseCutoff(18000,1150,mix.Room,mix.Under);
            tone[1].cutoffFrequency=DeckDisplay.EaseCutoff(18000,690,mix.Room,mix.Under);
            Diesel(power*distance,load);
            Mix(pump,power*(display.Risk.Water.Pump!=0?.32f:0));
            SoundHorn(power,dt);
            if(throttle<-.04f && lastGear>=0)
            {
                if(now-lastShift>.65f)Spot("Shift",Deck.Hatch,.82f,Bus.Machinery,"Reverse engaged");
                lastGear=-1;lastShift=now;
            }
            else if(throttle>-.01f)lastGear=0;
            float cross=ocean.settings?ocean.settings.crossWind*Mathf.Deg2Rad:0;
            var wind=new V(Mathf.Cos(cross),0,Mathf.Sin(cross))*(2+Mathf.Max(weather,windy)*10)-Fishery.Flat(f.Velocity);
            relativeAir=Mathf.Clamp01(wind.Length()/17);
            breeze.panStereo=.32f*Vector3.Dot(eyes.transform.right,-wind.U().normalized);
            Mix(breeze,Level(Bus.Sea)*mix.Outside*mix.RadioGain*(.055f+.27f*relativeAir),.76f+.36f*relativeAir);
            SweepAudio(dt);
            if(ocean.contact)
            {
                ocean.contact.ListenerLevel=Level(Bus.Sea)*mix.Outside*mix.RadioGain;
                ocean.contact.Cutoff=filter;
                ocean.contact.StrikeLevel=Level(Bus.Sea)*mix.HullGain*mix.RadioGain;
                ocean.contact.StrikeCutoff=mix.HullCutoff;
            }
            if(now>=nextSlap && ocean.contact && ocean.contact.isActiveAndEnabled)
            {
                nextSlap=now+(1.3f+3.3f*(float)detailRandom.NextDouble())/(1+speed+weather);
                if(now-ocean.contact.LastImpact>.52f && !sideWater.isPlaying)
                {
                    lastSideClip=(lastSideClip+detailRandom.Next(1,3))%3;
                    sideWater.clip=library[slap[lastSideClip]];
                    sideWater.transform.localPosition=new Vector3(detailRandom.Next(2)==0?-2.1f:2.1f,-.47f,detailRandom.Next(-5,4));
                    sideIntensity=(.207f+.07f*weather)*(.88f+.24f*(float)detailRandom.NextDouble());
                    sideWater.Play();
                }
            }
            sideFilter.cutoffFrequency=mix.HullCutoff;
            sideWater.volume=sideIntensity*Level(Bus.Sea)*mix.HullGain*mix.RadioGain;
            if(now>=nextCreak)
            {
                nextCreak=now+detailRandom.Next(9,24);
                Spot("Fender",new V(-2,.35f,-3),.072f+.045f*weather,Bus.Environment);
            }
            if(now>=nextQuay && harbor.gameObject.activeInHierarchy && Harbor.Offset(f).Length()<68)
            {
                nextQuay=now+detailRandom.Next(12,30);quay.Play();
            }
            quay.volume=EnvironmentGain*.25f*mix.RadioGain;
            for(int i=0;i<details.Length;i++)
            {
                if(!details[i].isPlaying)continue;
                var bus=routes[i];
                details[i].volume=intensity[i]*Level(bus)*(bus==Bus.Gear?1:mix.RadioGain)*
                    (bus==Bus.Environment||bus==Bus.Sea?mix.Outside:1-.6f*mix.Under);
            }
        }
    }
}
