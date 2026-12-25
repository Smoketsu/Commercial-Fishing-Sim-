using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    // Where the detailed quay models stand. Tools/Quay builds them, and Quayside.Props holds the solid sizes they fill.
    // Up close they take the place of the simple shapes in Wharf, Stops and Outfit, which stay as the far version.
    public sealed partial class InletArt
    {
        public readonly struct Model
        {
            public readonly string Name;                  // Folder in Art/Astra.
            public readonly V At,Size;                    // Origin from the part's pivot, metres. Stretch along the model's own axes.
            public readonly float Yaw;                    // Turn about the vertical, degrees.
            public Model(string name,V at,float yaw,V size){Name=name;At=at;Yaw=yaw;Size=size;}
        }
        // Bulbs of the yard lamps, from Harbor.Berth. InletBuilder puts a light at each.
        public static readonly V[] YardLamps={P(-16.55f,3.75f,-10),P(-16.55f,3.75f,-5),P(-16.55f,3.75f,0),P(-16.55f,3.75f,5),P(-16.55f,3.75f,10)};
        const float Plank=Quayside.Top;                   // Top of the decking above the water.
        const float Wall=-17.45f,Floor=.64f;              // Front of the pack house, and its floor above the water.

        // Stands a detailed model on a part. part: its number. x, y, z: metres from its pivot. yaw: degrees. size: stretch.
        void Put(int part,string name,float x,float y,float z,float yaw=0,V size=default)=>
            Parts[part].Models.Add(new Model(name,P(x,y,z),yaw,size==default?V.One:size));

        // Simple rubber fenders and bollards, for the far version.
        void Fenders()
        {
            const int black=0x13222b;
            for(int i=-2;i<=3;i++)B(black,-11.46f,.05f,(i*2-1)*2.51f,.24f,1.2f,.45f);
            for(int end=-1;end<=1;end+=2)
            {
                Pole(black,P(-11.76f,.66f,end*14),P(-11.76f,1.16f,end*14),.16f,10);
                Pole(ochre,P(-11.76f,1.13f,end*14),P(-11.76f,1.21f,end*14),.2f,10);
            }
        }
        // Each argument is a part number: the pack house, its shutter, the quay, the crane's hook and the empty fish boxes.
        void Quay(int house,int door,int dock,int hook,int[] stacks)
        {
            void D(string name,float x,float y,float z,float yaw=0,V size=default)=>Put(dock,name,x,y,z,yaw,size);

            for(int i=0;i<10;i++)                         // Decking. Two bays turned both ways give four looks.
            {
                float z=-15.3f+i*3.4f;
                D(i%2==0?"QuayDeckA":"QuayDeckB",-14,0,z,i/2%2*180);
                Put(house,"QuayApron",-16.97f,0,z,i%2*180);
            }
            for(int i=-6;i<=6;i++)
            {
                float z=i*2.51f;
                D("QuayFace",-11.9f,0,z);
                D("QuayPost",-11.76f,Plank,z,i*47%60-30); // Turned a little, so the ropes differ.
                if(i%2==0)D("QuayTyre",-11.6f,.1f,z);else D("QuayFender",-11.6f,.02f,z);
            }
            for(int end=-1;end<=1;end+=2)
            {
                D("QuayFace",-11.9f,0,end*16.62f,0,P(1,1,.24f));                     // Last short length to the corner.
                for(int k=-1;k<=1;k+=2)D("QuayFace",-14+k*1.255f,0,end*16.6f,-end*90); // Both ends of the quay.
                D("QuayBollard",-11.76f,Plank,end*14,end*20);
                Put(house,"QuaySide",-23.2f,Floor,end*14.15f,-end*90);
            }

            for(int i=-1;i<=1;i++)Put(house,"QuayRoof",Wall,Floor,i*9.5f);
            Put(house,"QuayWallSouth",Wall,Floor,-9.5f);Put(house,"QuayGableSouth",Wall,Floor,-9.5f);
            Put(house,"QuayWallCold",Wall,Floor,0);Put(house,"QuayGableCold",Wall,Floor,0);
            Put(house,"QuayWallNorth",Wall,Floor,9.5f);Put(house,"QuayGableNorth",Wall,Floor,9.5f);
            Put(house,"QuayDoor",Wall,Floor,0);
            Put(door,"QuayShutter",-.3f,0,0);
            // The signs have no simple shapes, so these models show at every distance and with low detail too.
            Put(Begin("Co-op • name board",Harbor.Berth),"QuayNameBoard",-17.12f,5.36f,0);
            int signs=Begin("Quay signs",default,parent:dock,range:125);
            Put(signs,"QuaySignBuyer",-16.42f,2.72f,-3.4f);Put(signs,"QuaySignOutfit",-16.42f,2.72f,12.6f);
            Put(signs,"QuaySignGear",-16.42f,2.72f,15.55f);Put(signs,"QuaySignBoats",-16.42f,3.05f,-13.6f);
            foreach(var lamp in YardLamps)Put(house,"QuayLamp",lamp.X,lamp.Y,lamp.Z);
            foreach(float z in new[]{-12,-7.6f,7.1f})Put(house,"QuayWallRope",-17.09f,3.28f,z);
            Put(house,"QuayHose",-17.13f,2,-3.1f);

            D("QuayCrane",-14,Plank,8);
            Put(hook,"QuayHook",0,0,0);
            D("QuayScale",-14.235f,Plank,2.01f);
            D("QuayIceChute",-15.41f,Plank,3.75f);
            D("QuayCratesFull",-15,Plank,-5.6f);
            foreach(int stack in stacks)Put(stack,"QuayCrates",0,Plank-.72f,0);
            for(int k=0;k<2;k++)for(int j=0;j<3;j++)for(int i=-1;i<=1;i+=2) // Twelve traps, two high.
                D("QuayTrap",-13.62f+i*.3f+.02f*(j%2),Plank+k*.39f,-11.17f+j*.94f+.03f*k,(i+j+k)%2==0?2:181);
            D("QuayBuoyRow",-16.42f,Plank+1.2f,5.78f);
            D("QuayRopeCoil",-12.6f,Plank,10);

            D("QuayBuyerCounter",-15.95f,Plank,-3.4f);
            D("QuayOutfitCounter",-15.95f,Plank,12.6f);
            D("QuayCoats",-17.4f,2.35f,12.6f);
            D("QuayGearStand",-13.9f,Plank,15.95f);
            D("LineTub",-13.15f,Plank+.373f,15.95f,40);
            D("QuayBoatBoard",-15.95f,Plank,-13.6f);
            D("QuayLadder",-11.3f,0,-13.2f);

            for(int part=0;part<Parts.Count;part++)       // The way aboard each boat, and to the Blue Heron on display.
            {
                if(!Parts[part].Name.StartsWith("Gangway"))continue;
                const float mid=(Quayside.GangwayAft+Quayside.GangwayFore)/2;
                bool show=Parts[part].Id==3;
                float from=show?-17:Quayside.QuayEdge-.1f;                                   // Edge of the quay, then the seaward end.
                float to=show?Quayside.ShowAft:Quayside.GangwayEnd((Boat)Parts[part].Id);
                int n=(int)Round(Abs(to-from)/.8f);
                float step=(to-from)/n;                   // Length of one section, metres.
                for(int i=0;i<n;i++)
                {
                    float along=from+(i+.5f)*step;        // Middle of this section.
                    if(show)Put(part,"QuayGangway",(Quayside.ShowLeft+Quayside.ShowRight)/2,0,along,90,P(-step/.8f,1,(Quayside.ShowRight-Quayside.ShowLeft)/2.7f));
                    else Put(part,"QuayGangway",along,0,mid,0,P(step/.8f,1,1));
                }
                for(int s=-1;s<=1;s+=2)
                    if(show)Put(part,"QuayPile",(Quayside.ShowLeft+Quayside.ShowRight)/2+s*1.3f,0,to+.2f);
                    else for(float x=to-.15f;x>-11;x-=3)Put(part,"QuayPile",x,0,mid+s*1.1f);
            }
            for(int part=0;part<Parts.Count;part++)       // The seiner beside the quay, and the boxes under her gantry.
            {
                if(Parts[part].Name=="Moss • coasting seiner")
                {
                    Put(part,"MossBoat",0,0,0);
                    for(int side=-1;side<=1;side+=2)      // A tyre fore and aft on each side; the hull is narrower forward.
                    {
                        Put(part,"QuayTyre",side*1.97f,.74f,-3,side<0?180:0);
                        Put(part,"QuayTyre",side*1.84f,.8f,2.1f,side<0?180:0);
                    }
                }
                if(Parts[part].Name=="Moss • offload")Put(part,"MossSling",0,0,0);
            }
        }
        // Marks the parts whose simple shapes give way to a detailed model near by. Runs once every part is there.
        void Replace()
        {
            foreach(var part in Parts)
                part.Replaced=part.Models.Count>0 || part.Name=="Scale and ice" || part.Name=="Hose • ropes • fasteners" ||
                    part.Name=="Quay stops" || part.Name=="Rescue ladder" || part.Name=="Village rooms • plain" ||
                    part.Name=="Primaries"; // The simple wings.
        }
    }
}
