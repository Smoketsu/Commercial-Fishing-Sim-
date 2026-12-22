using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        EngineeringKit service,patchTemplate;
        readonly Transform[] plates=new Transform[2],locks=new Transform[2];
        readonly LineRenderer[] rivulets=new LineRenderer[2];
        int priorHoles,closedSeams;
        // Where the repair plate sits on the hull wall, deck metres. side: 1 port, 2 starboard.
        static Vector3 SeamPlate(int side)
        {
            float sign=side==1?-1:1;
            if(!Deck.Big)return new Vector3(sign*2.105f,.54f,-1.67f);
            var p=Danger.Seam(side).U();
            if(Deck.Boat==Boat.Northbound)return new Vector3(side==1?-2.18f:2.33f,p.y+.62f,p.z); // Against the plating outboard.
            return new Vector3(side==1?-1.71f:2.18f,p.y+.62f,p.z); // Port on the tank face.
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
                    var line=rivulets[i]=go.AddComponent<LineRenderer>();line.useWorldSpace=false;
                    line.sharedMaterial=view.seams[i].GetChild(0).GetComponent<Renderer>().sharedMaterial;
                    line.positionCount=5;line.numCornerVertices=3;
                    for(int j=0;j<5;j++)
                    {
                        float k=j*.25f;
                        line.SetPosition(j,new Vector3(sign*(1.63f-1.14f*k+.052f*Mathf.Sin(11*k)),.018f,-1.67f-1.65f*k));
                    }
                }
                if(rivulets[i])
                {
                    rivulets[i].enabled=water.Open(bit);
                    rivulets[i].startWidth=.069f+.011f*Mathf.Sin(display.Tick*.14f);
                    rivulets[i].endWidth=.022f;
                }
                float progress=(closedSeams&bit)!=0?1:0;
                for(int slot=0;slot<6;slot++)
                {
                    var actor=display.At(slot);
                    if(actor.Id!=0 && actor.Repair>0 && Danger.Nearby(actor.Pos)==bit)
                        progress=Mathf.Max(progress,actor.Repair/(float)Danger.Seal);
                }
                if(progress>0 && !plates[i])
                {
                    if(patchTemplate==null)
                    {
                        patchTemplate=new EngineeringKit(view.hull,"Seal",Vector3.zero,Quaternion.identity);
                        patchTemplate.Root.gameObject.SetActive(false);
                    }
                    plates[i]=Instantiate(patchTemplate.Root,view.hull,false);
                    locks[i]=plates[i].Find("clamp");
                }
                if(!plates[i])continue;
                var plate=plates[i];plate.gameObject.SetActive(progress>0);
                plate.localRotation=Quaternion.Euler(0,sign*90,0);
                plate.localPosition=SeamPlate(bit)+Vector3.down*(.39f*Mathf.Clamp01(1-progress*3));
                locks[i].localRotation=Quaternion.Euler(0,0,90*(1-progress));
            }
        }
        void ResetSeams()
        {
            priorHoles=closedSeams=0;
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
            service=new EngineeringKit(view.hull,"Service",Deck.Hatch.U()+new Vector3(0,.02f,-.207f),Quaternion.Euler(90,0,0));
            service.Root.gameObject.SetActive(false);
        }
        void DisposeEngineering()
        {
            patchTemplate?.Dispose();service?.Dispose();foreach(var kit in fixtures)kit?.Dispose();
        }
        void EngineeringView(bool stalled)
        {
            var p=display.Panel;var b=display.Risk.Water;
            if(display.Risk.Enabled!=0)SeamWork(b);else if(priorHoles!=0 || closedSeams!=0)ResetSeams();
            float rough=p.Blocked!=0?.42f:.24f*Mathf.InverseLerp(53,70,p.Heat);
            Mix(choked,stalled?0:rough*Level(Bus.Machinery)*mix.RadioGain*(1-.67f*mix.Under),.86f+.2f*display.Throttle);
            bool open=display.Hatch!=0 && view.hatch.localPosition.z-Deck.Hatch.Z>.51f;
            if(service.Root.gameObject.activeSelf!=open)service.Root.gameObject.SetActive(open);
            if(open)
            {
                service.Dial("HEAT",p.Heat*.01f);service.Dial("WATER",b.Points*.01f);
                service.Show("weed",p.Blocked!=0);service.Show("flow",p.Blocked==0);
                service["weed"].localScale=Vector3.one*(1-.0075f*p.Clear);
                service["weed"].localRotation=Quaternion.Euler(0,0,p.Clear*3);
                service["flow"].localRotation=Quaternion.Euler(0,0,display.Tick*6);
                service.Show("hot",p.Blocked!=0);service.Show("port",b.Open(1));
                service.Show("star",b.Open(2));service.Show("pump",b.Pump!=0);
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
                lever.localPosition=Vector3.MoveTowards(lever.localPosition,new Vector3(lever.localPosition.x,y,.043f),Time.deltaTime*.65f);
            }
            drum.Show("braked",bench.Brake);drum.Show("primed",bench.Ready);
            drum["spool"].localRotation=Quaternion.Euler(-bench.Turns*3,0,0);
            lineKit.Show("jam",bench.Jam);lineKit.Show("bypass",bench.Bypass!=0);
            lineKit.Show("cutlive",power.Units(Circuit.Cutter)>0);lineKit.Show("stopped",bench.Held);
            lineKit["knife"].localPosition=new Vector3(0,.08f+.058f*Mathf.Sin(bench.Cut*.125664f),-.178f);
            lineKit["tray"].localPosition=new Vector3(-.37f+.74f*bench.Cut/400,.07f,-.1f);
        }
        bool WorkHands(Sailor s)
        {
            if(s.Mode!=Mode.Deck || !presenceActive || exterior || menu || s.Holding || s.Partner!=0 ||
                display.Fishing.Busy(Me) || display.Line.User==Me || display.Box.Owner==Me || view.fish.hands.gameObject.activeInHierarchy)return false;
            var actor=display.Get(Me);var panel=display.Panel;
            bool seal=actor.Repair>0;
            bool clean=panel.Clear>0 && panel.Engineer>0 && display.At(panel.Engineer-1).Id==Me;
            float u=seal?actor.Repair/(float)Danger.Seal:clean?panel.Clear*.01f:(Time.unscaledTime-stroke)*1.7f;
            if(!seal&&!clean&&(!Powered || u>1 || fixtures[strokeStation]==null))return false;
            Vector3 end;
            if(seal)
            {
                int side=Danger.Nearby(actor.Pos);if(side==0)return false;
                end=view.hull.TransformPoint(SeamPlate(side));
            }
            else if(clean)end=service.Root.TransformPoint(0,.026f,-.055f);
            else end=fixtures[strokeStation].Root.TransformPoint(ButtonPoint(strokeStation,lastPress));
            var eye=eyes.transform.position;
            if(Vector3.Dot(eyes.transform.forward,(end-eye).normalized)<.38f)return false;
            var rotation=display.Hull.Rotation.U()*Quaternion.Euler(0,yaw,0);
            armRenderer.enabled=true;armRenderer.transform.SetPositionAndRotation(eye,rotation);
            EngineeringMotion.Reach(oilskins,(Quaternion.Inverse(rotation)*(end-eye)).N(),u,seal,clean);
            UploadSleeves(localArms,ref rigBuilt);return true;
        }
    }
}
