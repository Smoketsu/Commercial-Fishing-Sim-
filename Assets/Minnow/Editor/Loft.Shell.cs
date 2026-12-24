using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        // Longitudinal stations from the square transom to the raked stem.
        // Each section carries keel, chine, boot stripe, sheer and a returned inner wall.
        void Shell()
        {
            Start("Welded hull");
            float[] stations={-5.5f,-4,-2,0,1.5f,3,4.4f,5.35f,5.62f,5.87f,6.12f,6.35f,6.57f,6.78f,6.97f,7.14f,7.29f,7.39f};
            float[] beams={2.3f,2.3f,2.3f,2.3f,2.3f,2.3f,2.3f,2.3f,2.234f,2.12f,1.966f,1.79f,1.58f,1.34f,1.07f,.77f,.41f,.056f};
            foreach(int s in Sides)
            {
                V[] prev=null;
                for(int j=0;j<stations.Length;j++)
                {
                    float z=stations[j],w=beams[j];
                    float rise=Clamp01((z-1)/6.32f), rake=Clamp01((z-3)/4.32f);
                    float top=.56f+.39f*rise, belt=-.37f+.37f*rise*rise;
                    V At(float y,float scale=1)=>P(s*w*scale,y,z-rake*rake*(top-y)*.72f);
                    V[] rib={At(-1.66f,0),At(-1.32f,.77f),At(-.91f,.96f),At(-.68f,.985f),
                        At(belt,.998f),At(belt+.118f),At(top),At(top,.954f),At(0,.954f)};
                    string[] finish={Dark,Dark,Steel,Plate,Stripe,Alloy,Light,Plate};
                    if(prev!=null)
                    {
                        for(int k=0;k<finish.Length;k++)
                        {
                            // One opening per straight bay, using matching holes on both skins.
                            if(j<=Ports.Length && (k==5 || k==7))
                            {
                                OpenPlate(s,j-1,k==5,prev,rib);
                                continue;
                            }
                            V n=k==0 ? -Y : k==6 ? Y : (k==7 ? -s : s)*X;
                            Panel(k>=2 && k!=6 ? Finishes.Shell : finish[k],n,prev[k],prev[k+1],rib[k+1],rib[k]);
                        }
                        Pipe(Light,prev[6],rib[6],.054f);
                        // aft: 1 cm overhang, in metres, so the end caps stand clear of the transom instead of flickering in it.
                        V aft=j==1 ? -.01f*Z : V.Zero;
                        Pipe(Plate,prev[2]+aft,rib[2],.037f,8);
                        if(j<8)
                        {
                            Pipe(Plate,prev[5]+Y*.103f+aft,rib[5]+Y*.103f,.045f,12);
                            Pipe(Light,prev[3]+Y*.13f+aft,rib[3]+Y*.13f,.033f,10);
                            if(j>Ports.Length) Pipe(Light,prev[8]+Y*.08f,rib[8]+Y*.08f,.028f,8);
                        }
                        // Raised, sealed forepeak beyond the working deck.
                        if(j>=8)
                        {
                            V Mid(V p)=>P(0,p.Y,p.Z);
                            Panel(Finishes.Decking,Y,prev[7],rib[7],Mid(rib[7]),Mid(prev[7]));
                        }
                    }
                    if(j==stations.Length-1)
                    {
                        V centre=P(0,-.45f,z-.97f);
                        for(int k=0;k<6;k++)
                            Tri(k<2 ? Dark : Plate,Z,centre,rib[k],rib[k+1]);
                        Tri(Plate,Z,centre,rib[6],P(0,top,z));
                    }
                    if(j==0)
                    {
                        // mid: centre of the dark lower transom, level with rib[3] where the painted sill plate begins.
                        V mid=P(0,-.68f,z);
                        for(int k=0;k<3;k++) Tri(Dark,-Z,mid,rib[k],rib[k+1]);
                    }
                    prev=rib;
                }

                // Reinforced rail with a gap for the swimmer and three sockets per side.
                // Tops step down so none flicker through each other: rail cap .56 m, this plate .555 m, the posts below .55 m.
                Box(Finishes.Shell,1.45f*s,.2775f,-5.45f,1.7f,.555f,.105f);
                Pipe(Light,P(.61f*s,.56f,-5.5f),P(2.3f*s,.56f,-5.5f),.054f);
                Pipe(Alloy,P(.61f*s,.98f,-5.45f),P(2.25f*s,.98f,-5.45f),.036f);
                // x: stern rail posts, metres from the centreline. The corner post comes from the side rail loop below.
                foreach(float x in new[]{.61f,1.26f})
                    Pipe(Alloy,P(x*s,.48f,-5.45f),P(x*s,.98f,-5.45f),.031f);
                for(int i=0;i<=12;i++)
                {
                    float z=-5.45f+10.9f*i/12;
                    Box(Alloy,s*2.2f,.275f,z,.073f,.55f,.07f);
                    Pipe(Light,P(s*2.25f,.54f,z),P(s*2.25f,.98f,z),.029f,8);
                    if(i>0 && i<12)
                    {
                        Pipe(Plate,P(s*2.302f,.018f,z),P(s*2.302f,.542f,z),.007f,6);
                        foreach(float y in new[]{.047f,.513f})
                            Pipe(Steel,P(s*2.302f,y,z),P(s*2.319f,y,z),.014f,6);
                    }
                    float cap=.56f+.39f*Clamp01((z-1)/6.32f);
                    Pipe(Plate,P(s*2.25f,cap,z),P(s*2.25f,cap+.037f,z),.049f,16,.038f);
                    // Weld under the top rail, and the four bolts of the foot.
                    Pipe(Light,P(s*2.25f,.928f,z),P(s*2.25f,.952f,z),.029f,12,.040f);
                    for(int k=0;k<4;k++)
                    {
                        V bolt=P(s*2.25f,cap+.004f,z)+.044f*P(Cos(k*PI/2+PI/4),0,Sin(k*PI/2+PI/4));
                        Pipe(Steel,bolt,bolt+.018f*Y,.0075f,6);
                    }
                }
                Fabrication(s);
                // Toe plates, tensioned stays and a chock at each end.
                foreach(float z in new[]{-4.15f,.71f})
                {
                    Pipe(Steel,P(s*2.25f,.54f,z),P(s*2.25f,.64f,z),.075f,16);
                    Pipe(Plate,P(s*2.25f,.54f,z),P(s*2.25f,.94f,z),.043f,16);
                    Hoop(Dark,P(2.275f*s,.987f,z),X,Y,.057f,.013f,18);
                }
                Pipe(Light,P(s*2.25f,.98f,-5.45f),P(s*2.25f,.98f,5.45f),.037f);
                Pipe(Alloy,P(s*2.25f,.98f,5.45f),P(0,.98f,5.45f),.035f);
                Pipe(Light,P(s*1.12f,.65f,5.45f),P(s*1.12f,.98f,5.45f),.03f);
                Box(Plate,s*1.15f,.42f,5.45f,2.3f,.84f,.09f);
                InkFace(null,P(s*2.303f,.183f,3.716f),s*Z*1.26f,Y*.131f,8,8,1008,100);
                // Bracket for the life ring: two posts clamped to the inside of the stern rail, each with an arm and a cradle.
                // The ring rests on two tilted rubber pads per cradle, with a gap between them for its grab line.
                // e: -1 for the port post, 1 for starboard. x: the post. toRing: from the cradle to the ring's middle. along: at a right angle to that.
                // seat: where the ring's skin touches the inner edge of the pads, .412 m from its middle. side: fore or aft pad.
                if(s>0)
                    foreach(int e in Sides)
                    {
                        float x=Deck.Rack.X+.19f*e;
                        V toRing=V.Normalize(P(-.19f*e,.3554f,0)),along=P(toRing.Y,-toRing.X,0),seat=Deck.Rack-.412f*toRing;
                        Pipe(Steel,P(x,.56f,-5.397f),P(x,1.30f,-5.397f),.018f,12);
                        Pipe(Rubber,P(x,1.30f,-5.397f),P(x,1.312f,-5.397f),.020f,12);
                        Bevel(Plate,x,.98f,-5.392f,.062f,.05f,.046f,.008f);
                        Pipe(Steel,P(x,.63f,-5.397f),P(x,.63f,-5.23f),.015f,12);
                        foreach(int side in Sides)
                        {
                            V pad=seat+Z*(.036f*side);
                            Beam(Rubber,pad-.007f*toRing,along*.032f,toRing*.007f,Z*.013f);
                            Beam(Dark,pad-.020f*toRing,along*.036f,toRing*.006f,Z*.015f);
                            Beam(Plate,(pad-.026f*toRing+P(x,.63f,pad.Z))/2,X*.012f,Y*((pad.Y-.026f*toRing.Y-.63f)/2),Z*.005f);
                        }
                        Pipe(Stripe,P(x+.030f*e,.63f,-5.23f),P(x+.030f*e,.78f,-5.23f),.010f,10);
                        Pipe(Steel,P(x,.63f,-5.23f),P(x+.030f*e,.63f,-5.23f),.012f,10);
                    }
                for(int i=0;i<2;i++) Fender(s,i==0 ? -4.15f : .71f);
                // Boarding ladder, with handrails returning over the sill.
                float lx=s*.41f;
                Pipe(Plate,P(lx,0,-5.22f),P(lx,.022f,-5.22f),.079f,12);
                Pipe(Rubber,P(lx,.81f,-5.62f),P(lx,.81f,-5.32f),.048f,12);
                for(int j=0;j<=4;j++)
                    Pipe(Gold,P(lx,.81f,-5.61f+j*.067f),P(lx,.81f,-5.602f+j*.067f),.05f,10);
                Pipe(Stripe,P(lx,-1.8f,-5.72f),P(lx,.81f,-5.72f),.043f);
                Pipe(Stripe,P(lx,.81f,-5.72f),P(lx,.81f,-5.22f),.043f);
                Pipe(Stripe,P(lx,.81f,-5.22f),P(lx,0,-5.22f),.043f);
                for(int i=0;i<2;i++)
                    Pipe(Steel,P(lx,-.24f-i*.78f,-5.72f),P(lx,-.24f-i*.78f,-5.36f),.038f);
            }
            for(int i=0;i<6;i++)
            {
                Box(i==0 ? Gold : Alloy,0,-.045f-i*.306f,-5.72f,.82f,.062f,.145f);
                for(int j=-1;j<=1;j++)
                    Box(Rubber,0,-.012f-i*.306f,-5.72f+j*.037f,.679f,.006f,.017f);
            }
            // Gap is flush. The ladder has no hidden wall above deck level.
            // The sill fills z -5.5 to Sill and y -.68 to 0. The deck and the lower transom meet it edge to edge.
            Box(Finishes.Shell,0,-.34f,(-5.5f+Sill)/2,4.598f,.68f,Sill+5.5f); // 1 mm inside the hull's sides.
            Foredeck();
        }
        // Forward face of the stern sill plate and aft end of the deck, in metres along the boat.
        const float Sill=-5.42f;
        static float Clamp01(float x)=>Max(0,Min(1,x));
    }
}
