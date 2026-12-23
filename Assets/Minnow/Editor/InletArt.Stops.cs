using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    // The places on the quay where the crew does business, and the way on and off the boat.
    // Quayside.Props and Quayside.Stile hold the solid sizes. Everything is measured from Harbor.Berth.
    public sealed partial class InletArt
    {
        // Painted name on the pack house wall. z: middle of the board. y: height of the board.
        void Sign(string text,float y,float z)
        {
            const float dot=.062f;                        // Size of one stencil square, metres.
            float wide=text.Length*6*dot;                 // Width of the letters with their gaps.
            B(0x173c43,-16.38f,y,z,.08f,.66f,wide+.24f);
            B(ochre,-16.35f,y-.3f,z,.05f,.05f,wide+.2f);
            Lettering(text,P(-16.32f,y+3*dot,z-wide/2+dot),dot);
        }
        // Counter with a plank top. z: middle. wide: length along the wall.
        void Counter(int paint,float z,float wide)
        {
            B(paint,-15.95f,1.18f,z,.6f,.94f,wide-.1f);
            B(wood,-15.95f,1.69f,z,.72f,.07f,wide);
            for(float k=-wide/2+.25f;k<wide/2;k+=.3f)B(Shade(paint,.8f),-15.64f,1.18f,z+k,.03f,.9f,.04f);
        }
        // dock: the quay's part number. All of this goes wherever the quay goes.
        void Business(int dock)
        {
            Begin("Quay stops",default,parent:dock,range:125);
            Sign("BUYER",2.72f,-3.4f);
            Counter(teal,-3.4f,1.7f);
            B(white,-15.86f,1.735f,-3.65f,.34f,.02f,.46f);            // Open ledger.
            B(iron,-15.86f,1.747f,-3.65f,.34f,.006f,.015f);
            B(iron,-16.05f,1.85f,-2.9f,.3f,.26f,.34f);                // Cash box.

            Sign("OUTFIT",2.72f,12.6f);
            Counter(0x6d4c39,12.6f,2.2f);
            for(int i=0;i<3;i++)                                      // Coats on the wall behind.
            {
                float z=11.95f+i*.65f;int coat=i==0?ochre:i==1?red:teal;
                B(coat,-16.34f,2.02f,z,.12f,.62f,.36f);
                for(int s=-1;s<=1;s+=2)B(Shade(coat,.86f),-16.33f,2,z+s*.225f,.1f,.52f,.09f);
            }
            for(int i=0;i<2;i++)for(int s=-1;s<=1;s+=2)               // Two pairs of boots on the counter.
            {
                V foot=P(-15.86f,1.725f,12.2f+i*.75f+s*.09f);
                Box(i==0?pine:ochre,foot+P(-.04f,.17f,0),P(.13f,.34f,.12f));
                Box(iron,foot+P(.02f,.035f,0),P(.27f,.07f,.125f));
            }

            Sign("GEAR",2.72f,15.55f);
            for(int s=-1;s<=1;s+=2)Pole(wood,P(-16.44f,.65f,15.55f+s*.7f),P(-16.44f,3.05f,15.55f+s*.7f),.06f,6); // Past the end of the wall.
            B(wood,-13.9f,1.02f,15.95f,2.6f,.08f,1.1f);               // Trestle.
            for(int s=-1;s<=1;s+=2)for(int k=-1;k<=1;k+=2)
                Pole(wood,P(-13.9f+s*1.1f,.7f,15.95f+k*.4f),P(-13.9f+s*1.1f,1,15.95f+k*.4f),.06f,6);
            Pole(iron,P(-15,1.45f,15.95f),P(-13.9f,1.45f,15.95f),.07f);         // Net wound on its roller.
            Pole(0x2f7a6d,P(-14.85f,1.45f,15.95f),P(-14.05f,1.45f,15.95f),.34f,12);
            for(int i=0;i<4;i++)Ball(ochre,P(-14.75f+i*.2f,1.45f+.33f,15.95f),P(.07f,.07f,.09f),7,5);
            for(int s=-1;s<=1;s+=2)B(iron,-14.45f+s*.48f,1.25f,15.95f,.05f,.5f,.3f);
            Pole(blue,P(-13.15f,1.06f,15.95f),P(-13.15f,1.5f,15.95f),.36f,14,.42f); // Tub of longline.
            for(int i=0;i<3;i++)Loop(salt,P(-13.15f,1.5f+i*.035f,15.95f),X*(.34f-i*.05f),Z*(.34f-i*.05f),.022f);
            for(int i=0;i<6;i++)B(iron,-13.15f+.4f,1.55f,15.7f+i*.1f,.05f,.09f,.012f);

            Sign("BOATS",3.05f,-13.6f);
            B(white,-15.95f,1.75f,-13.6f,.08f,1.7f,2.4f);
            for(int s=-1;s<=1;s+=2)Pole(wood,P(-15.98f,.7f,-13.6f+s*1.1f),P(-15.98f,2.7f,-13.6f+s*1.1f),.075f,6);
            // Two boats drawn to one scale. low: waterline height. size: half length in metres on the board.
            void Drawing(int paint,float low,float size)
            {
                B(paint,-15.895f,low+.09f,-13.6f,.03f,.18f,size*2);
                Tri(paint,P(-15.88f,low+.18f,-13.6f+size),P(-15.88f,low+.27f,-13.6f+size*1.16f),P(-15.88f,low,-13.6f+size));
                B(iron,-15.895f,low+.3f,-13.6f+size*.45f,.03f,.24f,size*.55f);
                B(blue,-15.9f,low-.03f,-13.6f,.02f,.025f,2.1f);
            }
            Drawing(red,2.08f,.5f);
            Drawing(teal,1.25f,.86f);

            Begin("Rescue ladder",default,parent:dock,range:125);
            for(int s=-1;s<=1;s+=2)Pole(ochre,P(-11.3f,-1.1f,-13.2f+s*.24f),P(-11.3f,1.62f,-13.2f+s*.24f),.032f,6);
            for(int i=0;i<8;i++)Pole(ochre,P(-11.3f,-.95f+i*.25f,-13.44f),P(-11.3f,-.95f+i*.25f,-12.96f),.024f,6);

            foreach(Boat boat in System.Enum.GetValues(typeof(Boat)))   // One for each boat. Only the one in port shows.
            {
                float end=Quayside.GangwayEnd(boat);                   // Seaward end of the planks.
                const float aft=Quayside.GangwayAft,fore=Quayside.GangwayFore,mid=(aft+fore)/2;
                Begin("Gangway • "+(boat==Minnow.Boat.TinMinnow?"Tin Minnow":boat==Minnow.Boat.BlueHeron?"Blue Heron":"Northbound"),default,InletMotion.Gangway,(int)boat,dock,200);
                for(float x=-11.4f;x<end-.01f;x+=.3f)
                    B(Shade(wood,.86f+.05f*((int)Round(x*10)&3)),x+.145f,Quayside.Landing-.03f,mid,.28f,.06f,fore-aft);
                B(wood,-11.48f,Quayside.Landing-.03f,mid,.16f,.06f,fore-aft);      // Closes the strip to the quay.
                for(int s=-1;s<=1;s+=2)
                {
                    B(0x4c3c31,(end-11.4f)/2,Quayside.Landing-.17f,mid+s*1.1f,end+11.4f,.2f,.14f);
                    for(float x=end-.15f;x>-11;x-=3)Pole(wood,P(x,-1.6f,mid+s*1.1f),P(x,Quayside.Landing-.05f,mid+s*1.1f),.12f,8);
                }
                B(ochre,end-.06f,Quayside.Landing+.004f,mid,.1f,.012f,fore-aft);   // Painted edge over the water.
                B(ochre,(end-11.4f)/2,Quayside.Landing+.004f,aft+.06f,end+11.4f,.012f,.1f);
                if(boat==Minnow.Boat.BlueHeron)
                {
                    Begin("Steps • Blue Heron",default,InletMotion.Gangway,(int)boat,dock,200);
                    Steps(Quayside.Moored(boat)-Harbor.Berth+Y*HeronHull.Float);
                }
            }

            // Platform and steps to the Blue Heron on display off the quay's south end.
            const float left=Quayside.ShowLeft,right=Quayside.ShowRight,back=Quayside.ShowAft,front=-17,wide=right-left;
            Begin("Gangway • Display",default,InletMotion.Gangway,3,dock,200);
            for(int i=0;i<10;i++)
                B(Shade(wood,.86f+.05f*(i&3)),(left+right)/2,Quayside.Landing-.03f,front-.145f-i*.29f,wide,.06f,.27f);
            for(int s=-1;s<=1;s+=2)
            {
                B(0x4c3c31,(left+right)/2+s*(wide/2-.3f),Quayside.Landing-.17f,(back+front)/2,.14f,.2f,front-back);
                Pole(wood,P((left+right)/2+s*(wide/2-.3f),-1.6f,back+.2f),P((left+right)/2+s*(wide/2-.3f),Quayside.Landing-.05f,back+.2f),.12f,8);
                B(ochre,s<0?left+.06f:right-.06f,Quayside.Landing+.004f,(back+front)/2,.1f,.012f,front-back);
            }
            Begin("Steps • Display",default,InletMotion.Gangway,3,dock,200);
            shift=Quayside.Display.Origin-Harbor.Berth;angle=PI;   // She points south.
            Steps(default);
        }
        // Steps and handrails over the Blue Heron's stern. hull: her deck origin.
        void Steps(V hull)
        {
            foreach(var step in Quayside.Stile)
            {
                float deep=step.fore-step.aft;                      // Front to back, metres.
                float wide=step.top>.8f?.88f:1.1f;                  // The top tread fits between the rails of her own ladder.
                Box(wood,hull+P(Quayside.StileX,step.top-.03f,(step.aft+step.fore)/2),P(wide,.06f,deep-.02f));
                Box(ochre,hull+P(Quayside.StileX,step.top+.002f,step.aft+.03f),P(wide,.008f,.04f));
            }
            for(int s=-1;s<=1;s+=2)
            {
                V side=hull+X*(Quayside.StileX+s*.58f); // One side beam and its handrail, outside her ladder.
                Pole(iron,side+P(0,-.5f,-10.95f),side+P(0,.8f,-9.45f),.045f,6);
                Pole(iron,side+P(0,.8f,-9.45f),side+P(0,.8f,-8.72f),.045f,6);
                Pole(iron,side+P(0,.8f,-8.72f),side+P(0,.05f,-8.2f),.045f,6);
                Pole(ochre,side+P(0,.55f,-10.95f),side+P(0,1.75f,-9.45f),.03f,6);
                Pole(ochre,side+P(0,1.75f,-9.45f),side+P(0,1.75f,-8.72f),.03f,6);
                Pole(ochre,side+P(0,-.5f,-10.95f),side+P(0,.55f,-10.95f),.03f,6);
                Pole(ochre,side+P(0,.8f,-9.45f),side+P(0,1.75f,-9.45f),.03f,6);
                Pole(ochre,side+P(0,.8f,-8.72f),side+P(0,1.75f,-8.72f),.03f,6);
            }
        }
    }
}
