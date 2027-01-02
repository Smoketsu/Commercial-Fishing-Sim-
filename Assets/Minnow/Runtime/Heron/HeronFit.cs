using UnityEngine;

namespace Minnow.Heron
{
    // The Blue Heron's detailed deck fittings in the main game, and the plain shapes of her mesh bundle that they replace.
    // Everything is in model metres: X to starboard, Y up from the deck, Z forward from the transom.
    static class HeronFit
    {
        // Bundle parts that a detailed model replaces as a whole. HeronView hides them.
        static readonly string[] gone=
        {
            "Guardrails","02_Rescue","04_Mast","Rigging","Handling_rig","06_Net_gear","Winch_HPU", // The last two with the levers that HeronControls has.
            "13_Bridge_base","03_Bridge_roof","Bridge_joinery","14_Steps",                           // Wheelhouse. Its glass stays.
            "09_Lower_shell","15_Overhead","liner","10_Engine","Diesel_services","11_Hold",          // Engine room and fish hold. The chute in it stays.
            "12_Deck_marks","safeties",                                                             // Raised arrows, hatch frames and hold drains. HeronHullSigns has the paint.
        };
        public static bool Gone(string name)=>System.Array.IndexOf(gone,name)>=0;
        // Bundle part, then the two corners of a box. Triangles of that part wholly inside it are left out.
        static readonly (string part,Vector3 low,Vector3 high)[] plain=
        {
            ("08_Processing",Vector3.one*-50,Vector3.one*50),                                        // Fish line, cutting tables, box bench.
            ("07_Port_canopy",Vector3.one*-50,Vector3.one*50),
            ("Deck_outfit",new Vector3(-3.03f,.033f,4.42f),new Vector3(-1.7f,1.45f,8.95f)),          // The line's rails, signs and spray pipes.
            ("Deck_outfit",new Vector3(-3.15f,.1f,4.42f),new Vector3(-2.7f,.5f,8.95f)),              // Boxes under the line.
            ("shaft",new Vector3(-2.1f,.88f,7.82f),new Vector3(-1.57f,.94f,8.52f)),                  // The line's tray.
            ("Deck_outfit",new Vector3(1.18f,.02f,2.97f),new Vector3(1.96f,.09f,3.93f)),             // Corners of the deck hatch's old frame.
            // Raised hazard stripes of the fish lift. Each box ends just inside the dark strip behind them, so that the strip stays. HeronLiftSigns and HeronGateSigns paint them.
            ("shaft",new Vector3(.88f,.75f,8.325f),new Vector3(.9f,.81f,9.015f)),                    // Front of the deck's tray.
            ("shaft",new Vector3(.88f,-1.58f,8.325f),new Vector3(.9f,-1.52f,9.015f)),                // Front of the hold's tray.
            ("shaft",new Vector3(1.15f,1.4f,8.2f),new Vector3(1.17f,1.48f,9.14f)),                   // Over the opening on deck.
            ("shaft",new Vector3(1.15f,-.46f,8.2f),new Vector3(1.17f,-.38f,9.14f)),                  // Over the opening in the hold.
            ("shaft",new Vector3(1.05f,-1.25f,9.05f),new Vector3(1.07f,-1.2f,9.184f)),               // Under the brake lever.
            ("gate0",new Vector3(1.22f,.97f,8.315f),new Vector3(1.24f,1.05f,9.025f)),
            ("gate1",new Vector3(1.22f,-1.35f,8.315f),new Vector3(1.24f,-1.28f,9.025f)),
            ("Steel_Drum",new Vector3(1.12f,-1.772f,8.76f),new Vector3(1.1288f,-1.762f,8.853f)),     // Yellow line on the brake drum.
            ("Safety",new Vector3(-1.4f,-2.4f,6.7f),new Vector3(-1,-1.6f,7.1f)),                     // The hold's extinguisher.
        };
        // Bundle parts that a detailed model replaces, and the flat boxes of what stays of them. HeronHelm has blank faces 5 mm behind
        // the lit screens, dials and painted signs. HeronHull has no underside to its deck.
        static readonly (string part,Vector3 low,Vector3 high)[] faces=
        {
            ("01_Hull",new Vector3(-4,-.19f,-1),new Vector3(4,-.17f,19)),                            // Closes HeronHold's ceiling at the two hatches.
            ("05_Helm",new Vector3(-1.5f,2.04f,14.941f),new Vector3(-.2f,2.27f,14.956f)),            // Five dials and their needles.
            ("Navigation",new Vector3(.28f,2.02f,14.914f),new Vector3(1.54f,2.4f,14.916f)),          // Sounder and radar.
            ("Navigation",new Vector3(-1.4f,3.05f,14.984f),new Vector3(-.2f,3.14f,14.986f)),         // Radio displays.
            ("Navigation",new Vector3(-1.3f,1.7f,14.949f),new Vector3(-.24f,1.88f,14.951f)),         // Three breaker panels.
            ("Navigation",new Vector3(.4f,1.53f,14.935f),new Vector3(1.28f,1.84f,14.937f)),          // Grille under the chart bench.
        };
        static readonly float[] coils={3.72f,7.82f};           // Z of the rope coils on each rail.
        static readonly float[] fenders={1.1f,6.01f,11.58f};   // Z of the fenders along each side. The first is orange.
        const float Rail=3.35f,Top=.94f,Side=3.59f;            // X and height of the top of HeronHull's side rail. X of the hanging fenders.

        // Folds up the triangles of one bundle part that a detailed model replaces.
        // name: the part. vertices, offset: its points, changed for the hull, and where it sits. triangles: three vertex numbers each, changed here.
        public static void Leave(string name,Vector3[] vertices,Vector3 offset,int[] triangles)
        {
            foreach(var (part,low,high) in plain)
                if(part==name)Fold(vertices,offset,triangles,low,high);
            if(System.Array.Exists(faces,f=>f.part==name))
            {
                var stay=new int[triangles.Length];              // The faces only: a copy with them folded shows which they are.
                System.Array.Copy(triangles,stay,stay.Length);
                foreach(var (part,low,high) in faces)
                    if(part==name)Fold(vertices,offset,stay,low,high);
                for(int i=0;i<triangles.Length;i+=3)
                    if(stay[i+1]==triangles[i+1])triangles[i+1]=triangles[i+2]=triangles[i];
            }
            if(name=="01_Hull") // The ceiling was as wide as the old hull. Draw its edges in, or they would show outside the new one.
                for(int i=0;i<vertices.Length;i++)
                {
                    var p=vertices[i]+offset;
                    vertices[i]=new Vector3(Mathf.Clamp(p.x,-2.5f,2.5f),p.y,Mathf.Max(p.z,.05f))-offset;
                }
        }
        // low, high: corners of the box. A folded triangle has one point three times, so nothing of it is drawn.
        static void Fold(Vector3[] vertices,Vector3 offset,int[] triangles,Vector3 low,Vector3 high)
        {
            bool In(int i)
            {
                var p=vertices[i]+offset;
                return p.x>=low.x&&p.x<=high.x&&p.y>=low.y&&p.y<=high.y&&p.z>=low.z&&p.z<=high.z;
            }
            for(int i=0;i<triangles.Length;i+=3)
                if(In(triangles[i])&&In(triangles[i+1])&&In(triangles[i+2]))triangles[i+1]=triangles[i+2]=triangles[i];
        }
        // Puts the detailed models aboard. add: copies one by name, see ShipView.AddGear. deck: the boat model, their parent.
        public static void Place(System.Func<string,Transform,Vector3,float,Transform> add,Transform deck)
        {
            // name: the model. x, y, z: where its base goes. yaw: turn about the vertical, degrees. size: scale.
            void Put(string name,float x,float y,float z,float yaw=0,float size=1)
            {
                var copy=add(name,deck,new Vector3(x,y,z),yaw);
                if(copy&&size!=1)copy.localScale*=size;
            }
            foreach(string name in new[]{"HeronHull","HeronHullSigns","HeronHold","HeronEngine","HeronSigns","HeronLiftSigns","HeronRails","HeronRescue","HeronMast","HeronGantry","HeronNetGear","HeronWinchPower","HeronWheelhouse","HeronHelm"})
                Put(name,0,0,0);                                 // Modelled in the ship's own axes.
            foreach(string gate in new[]{"gate0","gate1"})add("HeronGateSigns",deck.Find(gate),Vector3.zero,0); // They move with the lift's two gates.
            Put("HeronLine",-2.4f,0,6.67f);
            Put("HeronCanopy",-2.1f,0,7.32f);
            Put("HeronControls",-.49f,0,1.15f);
            Put("HeronPackTable",1.57f,0,6.84f);
            Put("HeronLiftCase",1.57f,0,8.67f);
            Put("HeronMark",-.82f,1.84f,4.32f);
            Put("HeronMark",1.71f,2.13f,.07f);
            Put("LandingWell",-1.44f,0,3.55f,90);
            Put("PackingCod",1.54f,.915f,6.04f);
            Put("PackingCod",1.54f,.915f,6.84f,180);
            for(int side=-1;side<=1;side+=2)
            {
                foreach(float z in coils)Put("QuayRopeCoil",side*Rail,Top,z,40*side,.3f);
                foreach(float z in fenders)Put(z<2?"HeronFenderOrange":"HeronFenderYellow",side*Side,-.15f,z);
            }
            for(int i=0;i<3;i++)Put("HeronFenderOrange",-Rail,Top,5+.4f*i,0,.74f); // On the port rail, because the poles stand along the other one.
        }
    }
}
