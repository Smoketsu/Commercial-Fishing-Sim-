using System.Collections.Generic;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        EngineeringKit service,patchTemplate;
        readonly Transform[] plates=new Transform[2];
        readonly MeshRenderer[] rivulets=new MeshRenderer[2]; // Wet trails from the leaks to the hatch on Tin Minnow, port and starboard.
        int priorHoles,closedSeams;
        float wrenchLift=.02f; // How far the wrench lies outside a bolt's place, metres. The detailed one has a real ring around the head.
        // Where the repair plate sits and the water comes from, deck metres. side: 1 port, 2 starboard.
        // Each place is measured on the boat's model: flat for the whole plate, .024 m behind its middle, and clear of signs, handles and ribs.
        static Vector3 SeamPlate(int side)
        {
            float sign=side==1?-1:1;
            if(!Deck.Big)return new Vector3(sign*2.17f,.37f,-2.08f); // On the bulwark, in the bay aft of the first rod's number.
            float low=Danger.Seam(side).Y;                           // The floor below deck.
            if(Deck.Boat==Boat.Northbound)return side==1?
                new Vector3(-3.206f,low+.6f,-7.75f):                 // The hull, between two ribs just forward of the engine stair.
                new Vector3(2.306f,low+.45f,-11.7f);                 // The switchboard, over its lower vent.
            return side==1?new Vector3(-1.876f,low+.72f,-4.4f):      // The face of the red locker.
                new Vector3(2.326f,low+.62f,-4.44f);                 // The hull, forward of a rib.
        }
        void SeamWork(Bilge water)
        {
            closedSeams=(closedSeams|priorHoles)&~water.Holes;
            priorHoles=water.Holes;
            for(int i=0;i<2;i++)
            {
                int bit=i+1;float sign=i==0?-1:1;
                if(water.Open(bit) && !rivulets[i] && !Deck.Big)
                {
                    var go=new GameObject("Bilge runnel");go.transform.SetParent(view.hull,false);
                    var trail=rivulets[i]=go.AddComponent<MeshRenderer>();
                    trail.sharedMaterial=view.seams[i].GetChild(0).GetComponent<Renderer>().sharedMaterial; // The puddle's.
                    trail.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
                    const int Rows=17;                       // Pairs of corners along the trail.
                    var points=new Vector3[2*Rows];          // Hull metres, lying on the deck.
                    var picture=new Vector2[2*Rows];         // Places in the puddle picture, stretched along the trail so that its ragged edge makes the sides.
                    var faces=new List<int>();
                    for(int j=0;j<2*Rows;j++)
                    {
                        float k=j/2/(Rows-1f),wide=Mathf.Lerp(.085f,.045f,k); // k: 0 at the leak to 1 at the hatch. wide: half the picture's width.
                        points[j]=new Vector3(sign*(1.63f-1.14f*k+.052f*Mathf.Sin(11*k)),.018f,Mathf.Lerp(SeamPlate(bit).z,-3.32f,k)+(j%2==0?-wide:wide));
                        picture[j]=new Vector2(.18f+.54f*k,j%2);
                        if(j<2 || j%2==0)continue;
                        int a=j-3,b=j-2,c=j-1;               // The other corners of this piece. The trail runs the other way on starboard.
                        faces.AddRange(i==0?new[]{a,b,c,c,b,j}:new[]{a,c,b,c,j,b});
                    }
                    var mesh=new Mesh{name="Bilge runnel",vertices=points,uv=picture,triangles=faces.ToArray()};
                    mesh.RecalculateNormals();go.AddComponent<MeshFilter>().sharedMesh=mesh;
                }
                if(rivulets[i])rivulets[i].enabled=water.Open(bit);
                bool done=(closedSeams&bit)!=0;         // Sealed earlier on this trip.
                int plate=display.Panel.Plate(bit);     // Its bolts, see Plate.
                if((done || plate!=0) && !plates[i])
                {
                    if(patchTemplate==null)
                    {
                        patchTemplate=new EngineeringKit(view.hull,"Seal",Vector3.zero,Quaternion.identity);
                        patchTemplate.Swap("jet",null);         // LeakSpray draws the water.
                        if(view.HasGear("RepairPlate") && view.HasGear("RepairWrench"))
                        {
                            var plateModel=view.AddGear("RepairPlate",patchTemplate.Root,Vector3.zero);
                            foreach(var bolt in boltNames)patchTemplate.Swap(bolt,plateModel.Find(bolt));
                            patchTemplate.Swap("Seal",plateModel);
                            patchTemplate.Swap("wrench",view.AddGear("RepairWrench",patchTemplate.Root,Vector3.zero));
                            wrenchLift=-.008f;
                        }
                        patchTemplate.Root.gameObject.SetActive(false);
                    }
                    plates[i]=Instantiate(patchTemplate.Root,view.hull,false);
                }
                if(!plates[i])continue;
                plates[i].gameObject.SetActive(done || plate!=0);
                if(done || plate!=0)PlateView(bit,plate,done);else hung[i]=0;
            }
        }
        void ResetSeams()
        {
            priorHoles=closedSeams=0;hung[0]=hung[1]=0;
            for(int i=0;i<2;i++)
            {
                if(rivulets[i])rivulets[i].enabled=false;
                if(plates[i])plates[i].gameObject.SetActive(false);
            }
        }
        readonly EngineeringKit[] fixtures=new EngineeringKit[3];
        readonly string[] runKeys={"run0","run1","run2","run3","run4"};
        readonly string[] tripKeys={"flag0","flag1","flag2","flag3","flag4"};
        readonly string[] leverKeys={"lever0","lever1","lever2","lever3","lever4"};
        AudioClip buzzClip,coastClip,relayClip,flushClip;
        AudioSource choked;
        void PrepareEngineering()
        {
            AudioClip Load(string name)=>Resources.Load<AudioClip>("Engineering/"+name);
            buzzClip=Load("BoardBuzz");coastClip=Load("Coast");relayClip=Load("Contactor");flushClip=Load("Flush");
            choked=Emitter("Intake strain",view.hull,Deck.Hatch);
            choked.clip=Load("Choked");choked.loop=true;
            service=new EngineeringKit(view.hull,"Service",Vector3.zero,Quaternion.identity);PlaceStrainer();
            service.Root.gameObject.SetActive(false);
        }
        // The sea strainer stands in the hose from the seacock to the engine. The gauges are at the helm on all three boats.
        // Tin Minnow: under a flap in the after starboard corner of the grate, beside the engine. Blue Heron: on the floor in front
        // of the diesel. Northbound: on the floor at the engine's after end, where nobody can walk.
        void PlaceStrainer()
        {
            service.Root.SetLocalPositionAndRotation(
                Deck.Hatch.U()+Deck.Pick(new Vector3(.41f,-.085f,-.386f),new Vector3(.36f,.42f,-.316f),new Vector3(-.91f,.42f,-.926f)),
                Quaternion.Euler(90,0,0));
            foreach(var part in new[]{"under","gate","valve0"})service.Show(part,!Deck.Big);
            foreach(var part in new[]{"floor","valve1"})service.Show(part,Deck.Big);
        }
        void DisposeEngineering()
        {
            patchTemplate?.Dispose();service?.Dispose();foreach(var kit in fixtures)kit?.Dispose();
            foreach(var paint in standPaint)Destroy(paint);
            foreach(var trail in rivulets)if(trail)Destroy(trail.GetComponent<MeshFilter>().sharedMesh); // Unity keeps a mesh made in code until told.
        }
        void EngineeringView(bool stalled)
        {
            var p=display.Panel;var b=display.Risk.Water;
            if(display.Risk.Enabled!=0)SeamWork(b);else if(priorHoles!=0 || closedSeams!=0)ResetSeams();
            float rough=p.Blocked!=0?.42f:.24f*Mathf.InverseLerp(53,70,p.Heat);
            Mix(choked,stalled?0:rough*Level(Bus.Machinery)*mix.RadioGain*(1-.67f*mix.Under),.86f+.2f*display.Throttle);
            bool open=display.Hatch!=0 && view.hatch.localPosition.z-Deck.Hatch.Z>.31f; // The cover has slid clear of the strainer.
            if(service.Root.gameObject.activeSelf!=open)service.Root.gameObject.SetActive(open);
            if(!open)helping=0; // Or a hatch that shut on the work shows that crewmate at the strainer when it opens again.
            if(open)
            {
                StrainerView(p);
            }
            if(!Powered)return;
            if(fixtures[0]==null)
            {
                for(int i=0;i<3;i++)
                {
                    var at=PowerTrial.Point(i).U();
                    at.x=i==0?2.05f:-2.05f;at.y=i==0?1.49f:1.4f;
                    fixtures[i]=new EngineeringKit(view.hull,i==0?"Board":i==1?"Drum":"Line",at,
                        Quaternion.Euler(0,i==0?90:-90,0));
                }
                if(view.HasGear("PowerBoard"))BoardModel(fixtures[0]);
            }
            foreach(var kit in fixtures)if(!kit.Root.gameObject.activeSelf)kit.Root.gameObject.SetActive(true);
            var boardKit=fixtures[0];var drum=fixtures[1];var lineKit=fixtures[2];
            var power=bench.Power;
            boardKit.Dial("DEMAND",power.Requested/8f);boardKit.Dial("BUS LOAD",power.Used/6f);
            boardKit.Dial("BILGE",b.Points*.01f);
            boardKit.Show("ready",bench.Ready);boardKit.Show("priority",bench.Priority);
            boardKit.Show("request",bench.Pump);boardKit.Show("buzz",power.Warning!=0);
            for(int i=0;i<5;i++)
            {
                var c=(Circuit)(1<<i);
                boardKit.Show(runKeys[i],power.Units(c)>0);boardKit.Show(tripKeys[i],(power.Trips&c)!=0);
                var lever=boardKit[leverKeys[i]];
                float y=(power.Trips&c)!=0?-.186f:power.Units(c)>0?-.154f:-.218f;
                lever.localPosition=Vector3.MoveTowards(lever.localPosition,new Vector3(lever.localPosition.x,y,-.043f),Time.deltaTime*.65f);
            }
            drum.Show("braked",bench.Brake);drum.Show("primed",bench.Ready);
            drum["spool"].localRotation=Quaternion.Euler(-bench.Turns*3,0,0);
            lineKit.Show("jam",bench.Jam);lineKit.Show("bypass",bench.Bypass!=0);
            lineKit.Show("cutlive",power.Units(Circuit.Cutter)>0);lineKit.Show("stopped",bench.Held);
            lineKit["knife"].localPosition=new Vector3(0,.08f+.058f*Mathf.Sin(bench.Cut*.125664f),-.178f);
            lineKit["tray"].localPosition=new Vector3(-.37f+.74f*bench.Cut/400,.07f,-.1f);
        }
        readonly List<Material> standPaint=new List<Material>(); // Paint of the breaker panel's posts and cables.
        // Draws the breaker panel with the detailed model. kit: the plain one. Only its lit lamps stay, moved out to the new front.
        void BoardModel(EngineeringKit kit)
        {
            var model=view.AddGear("PowerBoard",kit.Root,Vector3.zero);
            var needles=new[]{"DEMAND","BUS LOAD","BILGE"};                      // In the order of needle0 to needle2.
            for(int i=0;i<3;i++)kit.Swap(needles[i],model.Find("needle"+i));
            for(int i=0;i<5;i++)
            {
                kit.Swap(leverKeys[i],model.Find(leverKeys[i]));kit.Swap(tripKeys[i],model.Find(tripKeys[i]));
                kit[runKeys[i]].localPosition+=Vector3.back*.026f;
            }
            foreach(var lamp in new[]{"ready","priority","request","buzz"})kit[lamp].localPosition+=Vector3.back*.023f;
            kit.Swap("rim",null);kit.Swap("glass",null);kit.Swap("Board",model);
            // The posts it hangs on and the cables below it were part of the plain panel.
            var lit=Shader.Find("HDRP/Lit");
            var steel=NetRigView.Paint(standPaint,lit,"Panel posts",new Color(.42f,.45f,.46f),.6f);
            var cable=NetRigView.Paint(standPaint,lit,"Panel cables",new Color(.05f,.055f,.06f),0);
            foreach(int side in new[]{-1,1})
            {
                NetRigView.Pipe(kit.Root,steel,new Vector3(side*.5f,-.96f,.09f),new Vector3(side*.5f,.4f,.09f),.033f);
                for(int i=0;i<3;i++)
                {
                    float x=side*(.09f+.078f*i);                                 // Metres from the panel's middle.
                    NetRigView.Pipe(kit.Root,cable,new Vector3(x,-.99f,.04f),new Vector3(x,-.52f,.04f),.021f);
                }
            }
        }
        bool WorkHands(Sailor s)
        {
            if(s.Mode!=Mode.Deck || !presenceActive || exterior || menu || s.Holding || s.Partner!=0 ||
                display.Fishing.Busy(Me) || display.Line.User==Me || display.Box.Owner==Me || view.fish.hands.gameObject.activeInHierarchy)return false;
            var actor=display.Get(Me);var panel=display.Panel;
            int side=SealSide(actor);
            bool lean=side!=0 && panel.Plate(side)!=0 && actor.Braced!=0;             // Both palms on the plate.
            bool seal=lean || side!=0 && actor.Repair>0 && aimedBolt>=0 && plates[side-1]; // Or one on the wrench.
            bool clean=clearing;
            // u: how far the reach has gone. Working hands are always all the way there.
            float u=seal||clean?1:(Time.unscaledTime-stroke)*1.7f;
            if(!seal&&!clean&&(!Powered || u>1 || fixtures[strokeStation]==null))return false;
            var wrench=seal && !lean?plates[side-1].Find("wrench"):null; // Its ring is on the bolt and its handle points along its own X.
            Vector3 end;
            if(seal)end=lean?view.hull.TransformPoint(SeamPlate(side)):wrench.TransformPoint(.15f,0,-.015f);
            else if(clean)end=service["hook"].TransformPoint(0,0,-.17f); // Its handle.
            else end=fixtures[strokeStation].Root.TransformPoint(ButtonPoint(strokeStation,lastPress));
            var eye=eyes.transform.position;
            if(Vector3.Dot(eyes.transform.forward,(end-eye).normalized)<.38f)return false;
            var rotation=display.Hull.Rotation.U()*Quaternion.Euler(0,yaw,0);
            armRenderer.enabled=true;armRenderer.transform.SetPositionAndRotation(eye,rotation);
            if(wrench)
            {
                var plate=plates[side-1];               // The plate this player works on.
                V Way(Vector3 v)=>(Quaternion.Inverse(rotation)*v).N(); // A world direction in the frame of the arms.
                EngineeringMotion.Wrench(oilskins,Way(end-eye),Way(wrench.right),Way(plate.TransformPoint(-.224f,0,-.03f)-eye),Way(plate.forward));
            }
            else EngineeringMotion.Reach(oilskins,(Quaternion.Inverse(rotation)*(end-eye)).N(),u,seal,clean,lean,(hook/Weed.Steps-.5f)*2,
                clean && LeftHanded(view.hull.InverseTransformPoint(eye)));
            ShowOwnArms();return true;
        }
    }
}
