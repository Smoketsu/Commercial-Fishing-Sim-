using UnityEngine;

namespace Minnow.Heron
{
    // The Blue Heron's detailed deck fittings in the main game, and the plain shapes of her mesh bundle that they replace.
    // Everything is in model metres: X to starboard, Y up from the deck, Z forward from the transom.
    static class HeronFit
    {
        // Bundle part, then the two corners of a box. Triangles of that part wholly inside it are left out.
        static readonly (string part,Vector3 low,Vector3 high)[] plain=
        {
            ("08_Processing",Vector3.one*-50,Vector3.one*50),                                        // Fish line, cutting tables, box bench.
            ("07_Port_canopy",Vector3.one*-50,Vector3.one*50),
            ("06_Net_gear",new Vector3(-1.83f,-.01f,3.14f),new Vector3(-1.05f,1.01f,3.97f)),         // Landing box.
            ("06_Net_gear",new Vector3(-.67f,-.02f,.63f),new Vector3(-.31f,1.42f,1.67f)),            // Net winch's lever stand.
            ("Winch_HPU",new Vector3(-.78f,.84f,1.48f),new Vector3(-.33f,1.26f,1.61f)),              // Its other levers.
            ("Winch_HPU",new Vector3(-.86f,.58f,1.7f),new Vector3(-.18f,.78f,1.78f)),                // Its sign.
            ("06_Net_gear",new Vector3(-.9f,1.82f,4.26f),new Vector3(-.74f,2.07f,4.38f)),            // Top of the marker post by the line.
            ("02_Rescue",new Vector3(1.63f,2.15f,.02f),new Vector3(1.79f,2.35f,.12f)),               // Top of the life ring's post.
            ("Deck_outfit",new Vector3(-3.03f,.033f,4.42f),new Vector3(-1.7f,1.45f,8.95f)),          // The line's rails, signs and spray pipes.
            ("Deck_outfit",new Vector3(-3.15f,.1f,4.42f),new Vector3(-2.7f,.5f,8.95f)),              // Boxes under the line.
            ("shaft",new Vector3(-2.1f,.88f,7.82f),new Vector3(-1.57f,.94f,8.52f)),                  // The line's tray.
            ("Winch_HPU",new Vector3(3.1f,.79f,3.5f),new Vector3(3.48f,1.33f,4.96f)),                // Fenders stowed on the rail.
        };
        // Bundle parts that HeronHelm replaces, and the flat boxes of what stays of them: the lit screens and dials, and the painted signs.
        // The model has blank faces 5 mm behind these.
        static readonly (string part,Vector3 low,Vector3 high)[] faces=
        {
            ("05_Helm",new Vector3(-1.5f,2.04f,14.941f),new Vector3(-.2f,2.27f,14.956f)),            // Five dials and their needles.
            ("Navigation",new Vector3(.28f,2.02f,14.914f),new Vector3(1.54f,2.4f,14.916f)),          // Sounder and radar.
            ("Navigation",new Vector3(-1.4f,3.05f,14.984f),new Vector3(-.2f,3.14f,14.986f)),         // Radio displays.
            ("Navigation",new Vector3(-1.3f,1.7f,14.949f),new Vector3(-.24f,1.88f,14.951f)),         // Three breaker panels.
            ("Navigation",new Vector3(.4f,1.53f,14.935f),new Vector3(1.28f,1.84f,14.937f)),          // Grille under the chart bench.
        };
        static readonly float[] coils={3.72f,7.82f};           // Z of the rope coils on each rail.
        static readonly float[] fenders={1.1f,6.01f,11.58f};   // Z of the fenders along each side. The first is orange.
        const float Rail=3.17f,Side=3.59f;                     // X of the coils and of the hanging fenders.

        // Folds up the triangles of one bundle part that a detailed model replaces.
        // name: the part. vertices, offset: its points and where it sits. triangles: three vertex numbers each, changed here.
        public static void Leave(string name,Vector3[] vertices,Vector3 offset,int[] triangles)
        {
            foreach(var (part,low,high) in plain)
                if(part==name)Fold(vertices,offset,triangles,low,high);
            if(name=="05_Helm" || name=="Navigation")
            {
                var stay=new int[triangles.Length];              // The faces only: a copy with them folded shows which they are.
                System.Array.Copy(triangles,stay,stay.Length);
                foreach(var (part,low,high) in faces)
                    if(part==name)Fold(vertices,offset,stay,low,high);
                for(int i=0;i<triangles.Length;i+=3)
                    if(stay[i+1]==triangles[i+1])triangles[i+1]=triangles[i+2]=triangles[i];
            }
            if(name!="Guardrails")return;
            for(int side=-1;side<=1;side+=2)
            {
                foreach(float z in coils)
                    Fold(vertices,offset,triangles,new Vector3(side*Rail-.21f,.79f,z-.21f),new Vector3(side*Rail+.21f,.95f,z+.21f));
                foreach(float z in fenders)
                    Fold(vertices,offset,triangles,new Vector3(side*Side-.24f,-.16f,z-.24f),new Vector3(side*Side+.24f,.6f,z+.24f));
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
            Put("HeronHelm",0,0,0);                              // Modelled in the ship's own axes.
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
                foreach(float z in coils)Put("QuayRopeCoil",side*Rail,.8f,z,40*side,.3f);
                foreach(float z in fenders)Put(z<2?"HeronFenderOrange":"HeronFenderYellow",side*Side,-.15f,z);
            }
            for(int i=0;i<3;i++)Put("HeronFenderOrange",3.29f,.8f,3.69f+.535f*i,0,.74f);
        }
    }
}
