using System;
using V=System.Numerics.Vector3;
using Shot=Minnow.Recovery;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void ReturnRules()
        {
            Check(ReturnClock.Cause(new Receipt())==ReturnKind.None,"Ordinary sale");
            Check(ReturnClock.Cause(new Receipt{Late=true})==ReturnKind.Late,"Overdue");
            Check(ReturnClock.Cause(new Receipt{Late=true,Disaster=Loss.Flood})==ReturnKind.Sinking,"Deadline precedence");
            Check(ReturnClock.Cause(new Receipt{Disaster=Loss.Wipe})==ReturnKind.Wipe,"Empty ship");
            foreach(var kind in new[]{ReturnKind.Sinking,ReturnKind.Wipe,ReturnKind.Late})
            {
                var c=ReturnClock.Begin(kind,new Bilge{Right=70,Left=24});
                int ticks=kind==ReturnKind.Sinking ? 900:500;
                for(int i=0;i<ticks;i++)
                {
                    Check(c.Tick==i && c.Active && c.Side==-1,"Clock drift");
                    Check(c.FinishStep()==(i==ticks-1),"Wrong settlement tick");
                }
                Check(!c.Active && !c.FinishStep(),"Replayed finish");
            }
        }

        static void TowGeometry()
        {
            try
            {
                foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
                {
                    Deck.Use(boat);
                    float afloat=Deck.Pick(.55f,HeronHull.Float,NorthboundHull.Float); // Her deck above flat water under tow. Tin Minnow sits 25 cm deep.
                    foreach(int side in new[]{-1,1})
                    for(int i=0;i<900;i++)
                    {
                        var r=Shot.Sample(ReturnKind.Sinking,i*Motor.Dt,side);
                        Check(r.Fade>=0 && r.Fade<=1 && V.Distance(r.Eye,r.Focus)>8 &&
                            MathF.Abs(r.BoatRotation.Length()-1)<.001f,"Invalid camera or attitude");
                        Check(r.Sinking==(i<400),"Recovery edit");
                        Check(Soundings.Depth(Fishery.Flat(r.Eye))>1,"Camera over land");
                        if(r.Sinking)
                        {
                            V look=V.Normalize(r.Focus-r.Eye),right=V.Normalize(V.Cross(V.UnitY,look)); // The camera's axes.
                            foreach(int end in new[]{-1,1})              // Her stern, then her bow.
                            {
                                V tip=r.Boat+V.Transform(V.UnitZ*(end*Deck.Pick(7.4f,9.5f,17.4f)),r.BoatRotation)-r.Eye; // From the camera to that end.
                                Check(MathF.Abs(V.Dot(tip,right))<.96f*.5625f*V.Dot(tip,look),"Sinking boat within 4% of the edge of a 16:9 picture. The 0.96 is a deliberate margin"); // .5625: half the picture's width at 1 m, with the 32 mm lens.
                            }
                            if(i==170)
                            {
                                var bow=V.Transform(V.UnitZ,r.BoatRotation);
                                Check(bow.Y>0 && V.Transform(V.UnitX,r.BoatRotation).Y*side>0,"Stern or list reversed");
                            }
                            if(i==398) Check(r.Boat.Y < -8 && r.Fade>.99f,"Hull visible at refloat");
                            continue;
                        }
                        var a=r.Boat+V.Transform(Shot.Bow,r.BoatRotation);
                        var b=r.Tug+V.Transform(Shot.Bitt,r.TugRotation);
                        Check(V.Distance(a,r.Hawser(0))<.001f && V.Distance(b,r.Hawser(1))<.001f,"Detached tow");
                        float sag=(a.Y+b.Y)*.5f-r.Hawser(.5f).Y;
                        Check(MathF.Abs(r.Boat.Y-afloat)<.2f,"Towed at another boat's height");
                        V eye=r.Eye-r.Boat;                          // From the boat to the camera.
                        Check(MathF.Abs(eye.X)>Deck.Width/2+4 || MathF.Abs(eye.Z)>Shot.Bow.Z+4,"Camera too close to the tow");
                        Check(b.Z-a.Z>3 && sag>.29f && sag<1.46f,"Invalid tow clearance");
                        if(i==400) Check(sag>1.4f && r.Wake==0,"Line already tight");
                        if(i>=650) Check(sag<.33f && r.Wake==1,"Line slack at speed");
                        // A direct tow and a guest joining mid-recovery reach the same pose.
                        var other=Shot.Sample(ReturnKind.Wipe,(i-400)*Motor.Dt,side);
                        Check(!other.Sinking && V.Distance(other.Tug,r.Tug)<.001f,"Tow mismatch");
                    }
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
            // Out of time: she runs home on her own engine, always moving, and no camera ends up inside her.
            try
            {
                foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
                {
                    Deck.Use(boat);
                    float half=Deck.Pick(7.4f,9.5f,17.4f),beam=Deck.Width/2,last=-1; // Half her length and width, and where she was a tick ago.
                    for(int i=0;i<500;i++)
                    {
                        var r=Shot.Sample(ReturnKind.Late,i*Motor.Dt,1);
                        Check(r.Home && !r.Sinking && r.Tension==0 && r.Boat.Z>last,"Under her own power");last=r.Boat.Z;
                        V eye=r.Eye-r.Boat;
                        Check(MathF.Abs(eye.X)>beam+4 || MathF.Abs(eye.Z)>half+4,"Camera too close");
                        Check(r.Eye.Y>2 && V.Distance(r.Eye,r.Focus)>8 && r.Fade>=0 && r.Fade<=1 && MathF.Abs(r.BoatRotation.Length()-1)<.001f,"Invalid late shot");
                    }
                    Check(Shot.Sample(ReturnKind.Late,9.96f,1).Fade>.99f && !Shot.Sample(ReturnKind.Wipe,1,1).Home,"Late ending");
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
        }
    }
}
