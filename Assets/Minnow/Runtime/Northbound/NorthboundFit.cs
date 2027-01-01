using System;
using UnityEngine;

namespace Minnow
{
    // The Northbound's detailed controls and deck gear in the main game, and the plain shapes of the R6 model that they replace.
    // Everything is in model metres: X to starboard, Y up from the main deck, Z forward from the transom.
    static class NorthboundFit
    {
        public static readonly Vector3 Valve=new Vector3(-1.2f,-1.35f,19.5f); // Spindle of the return lever, on the live well's rim. NorthboundHull.Valve is where the crew stands for it.

        // Middle of the live chart on the monitor over the windows, model metres, 3 mm in front of BridgeGlow's standby picture there.
        // Tools/Quay/models.py has the same place as SCREENS["overhead chart"]: turned 8 degrees to starboard and leaning 9 down.
        static readonly Vector3 overheadOut=new Vector3(.1375f,-.1564f,-.9781f); // From the glass toward the captain.
        public static readonly Vector3 OverheadChart=new Vector3(-1.12f,5.12f,9.15f)+overheadOut*.003f;
        public static readonly Quaternion OverheadTurn=Quaternion.LookRotation(-overheadOut);

        // Meshes of the model that are not drawn at all, because the Northbound's own detailed pieces, see Place, take their whole room.
        static readonly string[] gone={"Hull - formed plates","Hull - strakes","Main deck","Deck","Deck fittings","Deck - recovery fittings",
            "Forecastle","Rail","Mast - signal gear","House","House - exterior trim","House - portholes and vents",
            "Engineering - prior refit","Live wells","Cold hold","Lower passage",
            "Engine stair tread 11","Engine stair tread 12","Engine stair landing"}; // The last three are NorthboundWalkBuilder's plain blocks. NorthboundEngine has those steps itself.
        // Middle of each window pane of the lower house, model metres. The first eight look to the sides, the last two forward.
        public static readonly Vector3[] Panes={new Vector3(-2.66f,1.9f,2.35f),new Vector3(-2.66f,1.9f,4.35f),new Vector3(-2.66f,1.9f,6.3f),new Vector3(-2.66f,1.9f,8.7f),
            new Vector3(3.41f,1.9f,2.35f),new Vector3(3.41f,1.9f,4.35f),new Vector3(3.41f,1.9f,6.3f),new Vector3(3.41f,1.9f,8.7f),
            new Vector3(-1.64f,1.5f,10.14f),new Vector3(1.71f,1.5f,10.14f)};
        // Mesh of the model, then the two corners of a box. Triangles of that mesh wholly inside it are left out.
        static readonly (string mesh,Vector3 low,Vector3 high)[] plain=
        {
            ("Control",Vector3.one*-50,Vector3.one*50),                                                         // Hauler's brake stand.
            ("Crane",Vector3.one*-50,Vector3.one*50),
            ("Crane - knuckle and ram",Vector3.one*-50,Vector3.one*50),
            ("Hauling gear",new Vector3(-2.4f,.2f,17.9f),new Vector3(-1.2f,1.8f,19.1f)),                        // Rings and bolts of the crane's post,
            ("Hauling gear",new Vector3(-1.95f,1.1f,17.8f),new Vector3(-.8f,5.9f,18.9f)),                       // and its hoses.
            ("Hauling gear",new Vector3(-1.1f,5.3f,17.7f),new Vector3(4,6,20.4f)),
            ("Block",Vector3.one*-50,Vector3.one*50),                                                           // Hauler's mast and arm,
            ("Hauler - guide and drum",Vector3.one*-50,Vector3.one*50),                                         // its drum, and collars of both posts,
            ("Hauling gear",new Vector3(4.6f,2.6f,19.2f),new Vector3(5.4f,3.3f,19.8f)),                         // and the sheave.
            ("Hauling gear",new Vector3(3.9f,-.1f,21.6f),new Vector3(4.4f,3.9f,22.1f)),                         // Landing boom's post,
            ("Hauling gear",new Vector3(4,2.4f,19.8f),new Vector3(6.6f,4.9f,22)),                               // boom, ram and hook.
            ("Rack",Vector3.one*-50,Vector3.one*50),                                                            // Stowed pots,
            ("Rack - lashings and floats",Vector3.one*-50,Vector3.one*50),                                      // and what holds them.
            ("Hauling gear",new Vector3(-2.3f,-.05f,11.5f),new Vector3(2.3f,2.1f,16.1f)),                       // Posts and sills round them.
            ("Galley",new Vector3(.7f,-.01f,5.75f),new Vector3(3.3f,1.4f,10)),                                  // Mess: counter, benches and table,
            ("House outfit",new Vector3(1.4f,1,6.6f),new Vector3(3,1.1f,7.3f)),                                 // plates,
            ("House outfit",new Vector3(1.6f,1,9.1f),new Vector3(3.2f,2.2f,9.87f)),                             // pans and hood,
            ("Mess - supper and coffee",new Vector3(1.2f,.9f,5.85f),new Vector3(3.3f,1.3f,8.05f)),              // mugs and hand rails,
            ("Mess - supper and coffee",new Vector3(2.8f,1,9.4f),new Vector3(3.15f,1.12f,9.7f)),                // more plates,
            ("Outfit - plastic_thermos",Vector3.one*-50,Vector3.one*50),                                        // the flask on the table, which is loose now, see LooseProps,
            ("Mess - backsplash and rail",new Vector3(1.1f,.29f,9),new Vector3(2.4f,.9f,9.25f)),              // the towel and the tags on the drawers.
            ("Bunks",Vector3.one*-50,Vector3.one*50),                                                           // Crew cabins: bunks, partitions, pipes and ceiling lamps,
            ("Berth joinery",Vector3.one*-50,Vector3.one*50),                                                   // panels, lockers and switches,
            ("Quarters - runner and brass",Vector3.one*-50,Vector3.one*50),                                     // the matting and handles,
            ("Berth 01 - linen and privacy",Vector3.one*-50,Vector3.one*50),                                    // and the bedding of the six bunks.
            ("Berth 02 - linen and privacy",Vector3.one*-50,Vector3.one*50),
            ("Berth 03 - linen and privacy",Vector3.one*-50,Vector3.one*50),
            ("Berth 04 - linen and privacy",Vector3.one*-50,Vector3.one*50),
            ("Berth 05 - linen and privacy",Vector3.one*-50,Vector3.one*50),
            ("Berth 06 - linen and privacy",Vector3.one*-50,Vector3.one*50),
            ("Mess - backsplash and rail",new Vector3(-1.9f,.9f,2),new Vector3(-1.8f,2.1f,4.5f)),               // Fronts of the switches over the bunks.
            ("Mess - backsplash and rail",new Vector3(1.8f,.9f,2),new Vector3(1.9f,2.1f,2.45f)),
            ("Helm - captain chair",Vector3.one*-50,Vector3.one*50),
            ("Bridge",new Vector3(-2.56f,3.1f,3.2f),new Vector3(-1.7f,4.3f,5.3f)),                              // Settee.
            ("Bridge",new Vector3(1.9f,3.1f,3.4f),new Vector3(3.2f,4.13f,5.95f)),                               // Chart table,
            ("House outfit",new Vector3(1.9f,4.1f,3.6f),new Vector3(3.1f,4.16f,5.6f)),                          // and the lines on its chart.
            ("Hauling gear",new Vector3(1.29f,.68f,18.1f),new Vector3(1.79f,.88f,18.2f)),                       // Its sign.
            ("Hauling gear",new Vector3(-1.83f,-.01f,16.6f),new Vector3(-.95f,1.5f,16.96f)),                    // Crane's local stop.
            ("Receiving hatch",new Vector3(1.36f,.964f,24.57f),new Vector3(2.54f,2,24.75f)),                    // Intake's back plate.
            ("Receiver - lid hinges",new Vector3(1.48f,1,24.49f),new Vector3(2.42f,1.2f,24.86f)),               // Its lid stops.
            ("Sorting",new Vector3(-.7f,-1.4f,30.6f),new Vector3(.7f,-1.09f,30.7f)),                            // Sign on the forward bulkhead.
            ("Sorting - splash guards",new Vector3(-2.9f,-2.8f,11.9f),new Vector3(2.9f,-1.3f,15)),              // Nets before the shelves of the cold hold.
            ("Deck - washdown",new Vector3(-1,-.1f,21),new Vector3(3,1.6f,23.6f)),                              // Deck wash. The corner posts of the hatch's
            ("Deck - washdown",new Vector3(-1,-.1f,24.6f),new Vector3(3,1.6f,27)),                              // rim stay: they are between these boxes.
            ("Deck - washdown",new Vector3(-1,-.1f,21),new Vector3(3,.935f,27)),
            ("Sorting",new Vector3(.96f,-2.01f,22.31f),new Vector3(1.18f,-1.74f,22.69f)),                       // Receiving rollers' box.
            ("Helm - binnacle",new Vector3(-2.06f,3.97f,9.41f),new Vector3(1.69f,4.017f,9.485f)),               // Buttons under the dials.
            ("Helm - binnacle",new Vector3(-2.07f,4.03f,9.405f),new Vector3(1.69f,4.245f,9.472f)),              // The five dials.
            ("Helm - steering wheel",new Vector3(-1.49f,3.755f,9.35f),new Vector3(-.53f,3.87f,9.45f)),          // Row of switches.
            ("Helm - steering wheel",new Vector3(.8f,3.76f,9.37f),new Vector3(1.34f,3.86f,9.51f)),              // Knobs for the chart.
            ("Helm - steering wheel",new Vector3(-.2f,3.72f,8.98f),new Vector3(.42f,4.33f,9.48f)),              // Wheel and its shaft.
            ("Helm - display surround",new Vector3(-.655f,4.02f,9.4f),new Vector3(-.625f,4.34f,9.445f)),        // Keys beside the radar.
            ("Helm - display surround",new Vector3(1.49f,4.02f,9.4f),new Vector3(1.52f,4.34f,9.445f)),          // Keys beside the chart.
            ("Bridge",new Vector3(-1.81f,3.83f,9.06f),new Vector3(-1.67f,4.27f,9.36f)),                         // Port lever.
            ("Bridge",new Vector3(2.41f,3.83f,9.06f),new Vector3(2.68f,4.27f,9.36f)),                           // Starboard levers.
            ("Bridge",new Vector3(-1.6f,5.37f,9.15f),new Vector3(2.29f,5.57f,9.25f)),                           // Switches over the windows.
            ("Helm - overhead console",Vector3.one*-50,Vector3.one*50),
            ("Bridge outfit",new Vector3(1.49f,5.25f,9.13f),new Vector3(1.6f,5.37f,9.17f)),                     // Lamp of the live wells' pumps.
            ("Bridge",new Vector3(-2.4f,3.15f,9.45f),new Vector3(3.1f,3.95f,9.499f)),                           // Ribs on the front under the dash.
            ("Bridge",new Vector3(-2.75f,3.1f,1.2f),new Vector3(-2.57f,5.75f,10.1f)),                           // Outer walls and window posts: port,
            ("Bridge",new Vector3(3.32f,3.1f,1.2f),new Vector3(3.5f,5.75f,10.1f)),                              // starboard,
            ("Bridge",new Vector3(-2.75f,3.1f,1.2f),new Vector3(3.5f,5.75f,1.4f)),                              // aft
            ("Bridge",new Vector3(-2.75f,3.1f,9.905f),new Vector3(3.5f,5.75f,10.1f)),                           // and in front.
            ("Bridge",new Vector3(-2.1f,5.85f,1.5f),new Vector3(2,10,8)),                                       // Masts and aerials. The roof under them stays.
            ("Bridge",new Vector3(-2.5f,5.35f,3.8f),new Vector3(-2.15f,5.65f,9.6f)),                            // Lamps on the ceiling.
            ("Bridge",new Vector3(2.8f,5.35f,3.8f),new Vector3(3.15f,5.65f,9.6f)),
            ("Bridge outfit",new Vector3(-2.35f,4.5f,9),new Vector3(-1.6f,5.65f,9.65f)),                        // Radios to port, with their microphone.
        };
        // Mesh of the model, two corners of a box, and how far its points in that box move to lie on NorthboundCabins.
        static readonly (string mesh,Vector3 low,Vector3 high,Vector3 by)[] moved=
        {
            ("House outfit",new Vector3(.96f,.7f,3.7f),new Vector3(1,1.85f,5.1f),new Vector3(.0155f,0,0)),      // Name tags on the lockers.
            ("Mess - backsplash and rail",new Vector3(.9f,1.66f,5.69f),new Vector3(1.38f,2.14f,5.8f),new Vector3(-.1f,0,-.0145f)), // Clock in the mess, also clear of the new door.
            ("House outfit",new Vector3(-.47f,2.21f,5.78f),new Vector3(.47f,2.47f,5.82f),new Vector3(0,0,-.044f)), // Sign over the cabins' doorway.
        };
        // How far point p of this mesh moves. Model metres.
        public static Vector3 Shift(string mesh,Vector3 p)
        {
            foreach(var m in moved)if(m.mesh==mesh&&In(p,m.low,m.high))return m.by;
            return Vector3.zero;
        }
        // The rope drawn instead: off the drum, straight to the sheave of the block, and over its top.
        public static readonly Vector3[] Lead={new Vector3(3.874f,1.604f,18.67f),new Vector3(4.785f,3.065f,19.33f),
            new Vector3(4.875f,3.157f,19.33f),new Vector3(5,3.19f,19.33f),new Vector3(5.125f,3.157f,19.33f),new Vector3(5.217f,3.065f,19.33f)};
        static readonly float[] doors={4.491f,6.129f,6.948f};  // Z of the switchboard doors with a breaker in the engine room.

        // Whether a detailed control replaces the triangle a, b, c of this mesh. Points are model metres.
        public static bool Replaced(string mesh,Vector3 a,Vector3 b,Vector3 c)
        {
            foreach(var (name,low,high) in plain)
                if(name==mesh&&In(a,low,high)&&In(b,low,high)&&In(c,low,high))return true;
            return false;
        }
        // Whether this whole mesh is replaced.
        public static bool Gone(string mesh)=>Array.IndexOf(gone,mesh)>=0;
        // Whether anything of this mesh may be replaced, so the others need no search.
        public static bool Touches(string mesh)=>Array.Exists(plain,p=>p.mesh==mesh);
        static bool In(Vector3 p,Vector3 low,Vector3 high)=>
            p.x>=low.x&&p.x<=high.x&&p.y>=low.y&&p.y<=high.y&&p.z>=low.z&&p.z<=high.z;

        // Puts the detailed controls aboard. add: copies one by name, see ShipView.AddGear. ship: the boat model, their parent.
        // They are made with their front toward +X. A yaw of 90 turns it aft, toward the reader, and 180 turns it to port.
        public static void Place(Func<string,Transform,Vector3,float,Transform> add,Transform ship)
        {
            void Put(string name,float x,float y,float z,float yaw=90)=>add(name,ship,new Vector3(x,y,z),yaw);
            Put("HaulerBrake",1.54f,0,18.31f);
            Put("CraneStand",-1.39f,1.13f,16.81f);
            Put("IntakePanel",1.95f,1.475f,24.69f);
            Put("CircBox",-1.535f,-1.342f,19.834f);
            Put("SortButtons",1.091f,-1.877f,22.5f,180);
            Put("ReturnPipe",Valve.x,Valve.y,Valve.z,0);
            Put("HelmWheel",.105f,4.023f,9.066f);
            Put("HelmDash",0,3.9f,9.45f);
            Put("HelmThrottle",-1.74f,3.905f,9.22f);
            Put("HelmThrottle",2.48f,3.905f,9.22f);
            Put("HelmClutch",2.61f,3.905f,9.22f);
            Put("HelmOverhead",0,5.44f,9.2f);
            Put("ShipCrane",-1.78f,0,18.5f,0);
            Put("ShipHauler",4.26f,0,18.63f,0);
            Put("ShipLanding",4.14f,0,21.83f,0);
            Put("ShipRack",0,0,13.8f,0);
            Put("ShipPorthole",-1.542f,1.653f,1.23f);
            Put("ShipPorthole",1.625f,1.653f,1.23f);
            Put("ShipDinette",2.23f,0,6.955f,0);
            Put("ShipGalley",2,0,9.87f);
            Put("NorthboundCabins",0,0,0,0);                     // Modelled in the ship's own axes.
            foreach(string name in new[]{"NorthboundHull","NorthboundHullSigns","NorthboundHouse","NorthboundForedeck","NorthboundDeck","NorthboundFloors","NorthboundRails",
                "NorthboundMast","NorthboundEngine","NorthboundStairs","NorthboundWells","NorthboundColdHold","NorthboundSigns"})Put(name,0,0,0,0); // The ship herself, in the same axes.
            Put("BridgeLining",0,3.15f,0,0);
            Put("BridgeFloor",0,3.15f,0,0);
            Put("BridgeConsole",0,3.15f,9.45f);
            Put("BridgeOutfit",0,3.15f,9.45f);
            Put("BridgeGlow",0,3.15f,9.45f);
            Put("BridgeGauges",0,3.9f,9.45f);
            Put("ShipChair",.105f,3.15f,8.2f,-90);
            Put("ShipSettee",-2.2f,3.15f,4.25f,0);
            Put("ShipChartTable",2.55f,3.15f,4.68f,180);
            Put("ShipEngineEnd",0,-1.791f,7.37f,-90);
            Put("BilgePump",-2.42f,-2.85f,1.65f,-90); // In the after port corner, with its hose and pipe.
            Put("BilgeLines",-2.42f,-2.85f,1.65f,-90);
            Put("EngineBoard",1.54f,-1.3f,9.84f);
            for(int i=0;i<8;i++) // Eight stowed pots: two high, two across and two along. The upper ones carry their line and floats.
            {
                float x=i%2==0?-1.1f:1.1f,z=i/2%2==0?12.7f:14.9f;
                bool upper=i>3;
                var pot=add("CrabPot",ship,new Vector3(x,upper?1.045f:.125f,z),i*90);
                var levels=pot?pot.GetComponentInChildren<LODGroup>(true):null;
                if(levels) // Full detail only within about 2.5 m, because each has 60,000 triangles.
                {
                    var steps=levels.GetLODs();steps[0].screenRelativeTransitionHeight=.7f;levels.SetLODs(steps);
                }
                if(upper)add("ShipPotLine",ship,new Vector3(x-.35f,1.96f,z+.4f-i%3*.35f),i*70);
            }
            foreach(float z in doors)Put("BreakerSet",2.372f,-1.513f,z,180);
        }
    }
}
