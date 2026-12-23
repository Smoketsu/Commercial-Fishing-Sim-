using System;
using UnityEngine;

namespace Minnow
{
    // The Northbound's detailed buttons, levers and lamps in the main game, and the plain shapes of the R6 model that they replace.
    // Everything is in model metres: X to starboard, Y up from the main deck, Z forward from the transom.
    static class NorthboundFit
    {
        public static readonly Vector3 Valve=new Vector3(-1.2f,-1.35f,19.5f); // Spindle of the return lever, on the live well's rim. NorthboundHull.Valve is where the crew stands for it.

        // Mesh of the model, then the two corners of a box. Triangles of that mesh wholly inside it are left out.
        static readonly (string mesh,Vector3 low,Vector3 high)[] plain=
        {
            ("Control",Vector3.one*-50,Vector3.one*50),                                                         // Hauler's brake stand.
            ("Hauler - guide and drum",new Vector3(3.82f,1.44f,18.62f),new Vector3(4.21f,2.83f,18.72f)),       // Its rope, as thick as a plank: drum to mast,
            ("Hauler - guide and drum",new Vector3(4.13f,2.76f,18.65f),new Vector3(4.86f,3.15f,19.49f)),       // and mast to block.
            ("Hauling gear",new Vector3(1.29f,.68f,18.1f),new Vector3(1.79f,.88f,18.2f)),                       // Its sign.
            ("Hauling gear",new Vector3(-1.83f,-.01f,16.6f),new Vector3(-.95f,1.5f,16.96f)),                    // Crane's local stop.
            ("Receiving hatch",new Vector3(1.36f,.964f,24.57f),new Vector3(2.54f,2,24.75f)),                    // Intake's back plate.
            ("Receiver - lid hinges",new Vector3(1.48f,1,24.49f),new Vector3(2.42f,1.2f,24.86f)),               // Its lid stops.
            ("Live wells",new Vector3(-1.95f,-1.68f,19.63f),new Vector3(-1.12f,-1,19.96f)),                     // Pumps' switch box.
            ("Sorting",new Vector3(.96f,-2.01f,22.31f),new Vector3(1.18f,-1.74f,22.69f)),                       // Receiving rollers' box.
            ("Helm - binnacle",new Vector3(-2.06f,3.97f,9.41f),new Vector3(1.69f,4.017f,9.485f)),               // Buttons under the dials.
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
        };
        // The rope drawn instead: off the drum, straight to the sheave of the block, and over its top.
        public static readonly Vector3[] Lead={new Vector3(3.874f,1.604f,18.67f),new Vector3(4.785f,3.065f,19.33f),
            new Vector3(4.875f,3.157f,19.33f),new Vector3(5,3.19f,19.33f),new Vector3(5.125f,3.157f,19.33f),new Vector3(5.217f,3.065f,19.33f)};
        static readonly float[] doors={4.491f,6.129f,6.948f};  // Z of the switchboard doors with a breaker in the engine room.

        // Whether a detailed control replaces the triangle a, b, c of this mesh. Points are model metres.
        public static bool Replaced(string mesh,Vector3 a,Vector3 b,Vector3 c)
        {
            foreach(var (name,low,high) in plain)
                if(name==mesh&&In(a,low,high)&&In(b,low,high)&&In(c,low,high))return true;
            if(mesh=="Engineering - prior refit")
                foreach(float z in doors)
                {
                    Vector3 low=new Vector3(2.13f,-1.98f,z-.27f),high=new Vector3(2.405f,-1.45f,z+.27f);
                    if(In(a,low,high)&&In(b,low,high)&&In(c,low,high))return true;
                }
            return false;
        }
        // Whether anything of this mesh may be replaced, so the others need no search.
        public static bool Touches(string mesh)=>mesh=="Engineering - prior refit"||Array.Exists(plain,p=>p.mesh==mesh);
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
            foreach(float z in doors)Put("BreakerSet",2.372f,-1.513f,z,180);
        }
    }
}
