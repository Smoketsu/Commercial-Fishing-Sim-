using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Draws the harpoon against sharks: on its rack, in somebody's hands, in the air, and pulled back in on its line. The tuna gear draws its own.
    sealed class HarpoonView
    {
        static readonly Vector3 Y=Vector3.up;
        readonly ShipView view;             // Holds the model and the crew.
        readonly Transform hull,root;       // Drawn hull, and the parent of everything here.
        readonly Transform harpoon,line;    // Its point is toward +Y.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly Vector3[] grips=new Vector3[2]; // This player's left and right hand on it, world metres.
        bool fresh=true;                    // Nothing shown yet, so older throws are no news.
        byte throws;                        // Throws shown so far. One more starts a flight. A new day starts over at 0.
        float flown=1,back=1;               // How far it has flown, and how far it is pulled back in, 0 to 1.
        Vector3 start,end;                  // Where the flight started, and where it ends. Middle of the harpoon, hull metres.
        Quaternion aim;                     // The way it flies, in the hull.
        float rise=SharkHarpoon.Low;        // How high it flies over the straight way, metres.
        /// <summary>The last throw came down on the boat. It stays there until it is back in hand.</summary>
        public bool Aboard {get;private set;}
        /// <summary>The harpoon is in the air.</summary>
        public bool Aloft=>flown<1;
        /// <summary>Where the last throw came down, hull metres.</summary>
        public System.Numerics.Vector3 End=>end.N();
        public bool Bar {get;private set;}  // This player's hands are round it.
        /// <summary>Way it points from this player's hands, in the world.</summary>
        public Vector3 BarWay {get;private set;}
        /// <summary>Where a hand of this player is, world metres. side: 0 left, 1 right.</summary>
        public Vector3 Grip(int side)=>grips[side];

        public HarpoonView(ShipView ship)
        {
            view=ship;hull=ship.hull;
            root=NetRigView.Group(hull,"Shark harpoon",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            harpoon=ship.HasGear("TunaHarpoon")?TunaView.Harpoon(ship,root):
                NetRigView.Pipe(root,NetRigView.Paint(paints,lit,"Harpoon",new Color(.55f,.6f,.62f),.7f),-Vector3.forward,Vector3.forward,.016f); // A scene from before the model.
            line=NetRigView.Part(root,PrimitiveType.Cylinder,NetRigView.Paint(paints,lit,"Tarred line",new Color(.2f,.17f,.13f),0),Vector3.zero,Vector3.one);
        }
        /// <summary>The next state shown is the first of a day, or the first after joining. Its throws are over.</summary>
        public void Restart(){fresh=true;flown=back=1;Aboard=false;}
        public void Dispose()
        {
            if(root)Object.Destroy(root.gameObject);
            foreach(var m in paints)Object.Destroy(m);
        }
        // t: today's threat. world: blended crew. me: this player's id. eye: their camera. sharks: the drawn sharks, or null.
        public void Show(Threat t,in Snapshot world,ulong me,Transform eye,SharkView sharks,Ocean ocean)
        {
            Bar=false;
            Vector3 Afloat(Vector3 at){var w=hull.TransformPoint(at);w.y=ocean.DisplayHeight(w.N());return hull.InverseTransformPoint(w);} // On the drawn water above or below a place. at: hull metres.
            // Somebody who joins just after a throw into the boat finds the harpoon where it lies.
            bool late=fresh && t.Flight>0 && t.Struck==SharkHarpoon.OnBoat;
            if(late)Rest(t,world,me,eye);
            // A new throw starts where the harpoon was drawn last. A miss flies on to the water.
            if(late || !fresh && (byte)(t.Throws-throws)==1)
            {
                flown=back=0;start=harpoon.localPosition;aim=harpoon.localRotation;
                Vector3 o=harpoon.position,d=harpoon.up; // Its middle and its way.
                end=Afloat(hull.InverseTransformPoint(o+d*(d.y<-.05f?Mathf.Clamp((ocean.DisplayHeight((o+d*6).N())-o.y)/d.y,2,SharkHarpoon.Reach):SharkHarpoon.Reach))); // Where a miss comes down. A level pole gets there too.
                Aboard=t.Struck==SharkHarpoon.OnBoat;           // The thrower's screen decided that, for everybody.
                if(Aboard)
                {
                    var look=(aim*Y).N();                       // The way it goes, in the hull.
                    var who=t.Harpooner==0?default:world.At(t.Harpooner-1);
                    // From beside the thrower and not from the pole, because its point can be through a near wall already.
                    var from=who.Id==0?SharkHarpoon.Rack:SharkHarpoon.Beside(who.Pos+System.Numerics.Vector3.UnitY*(.62f*who.Height),start.N()-look*TunaView.Ahead(who.Id==me),look);
                    var point=SharkHarpoon.Contact(from,ref look).U();
                    aim=Quaternion.FromToRotation(aim*Y,look.U())*aim;end=point-look.U()*TunaView.Pole; // Its point stays at the surface.
                }
                else if(t.Hit>=0 && sharks!=null)end=hull.InverseTransformPoint(sharks.Fin(t.Hit));
                rise=Aboard?SharkHarpoon.Low:SharkHarpoon.Arc(start.N(),end.N());
                if(late){flown=1;harpoon.localPosition=end;harpoon.localRotation=aim;}
            }
            fresh=false;throws=t.Throws;
            bool gone=Aloft || t.Flight>0;  // Thrown, and not back yet.
            if(Aloft)
            {
                if(t.Hit>=0 && sharks!=null)end=hull.InverseTransformPoint(sharks.Fin(t.Hit)); // The shark swims on while it flies.
                else if(!Aboard)end=Afloat(end);    // The boat rolls and the waves move while it flies.
                flown=Mathf.Min(1,flown+Time.deltaTime*TunaView.Throw/Mathf.Max(1,Vector3.Distance(start,end)));
                harpoon.localPosition=SharkHarpoon.Along(start.N(),end.N(),flown,rise).U();harpoon.localRotation=aim;
                // A crewmate's arms stay out behind it until it lands. This player's own hands are free.
                if(t.Harpooner!=0 && world.At(t.Harpooner-1).Id!=me)TunaView.Hold(view,world,t.Harpooner-1,me,eye,null,grips,out _,out _);
            }
            else if(gone && !Aboard)
            {
                back=Mathf.Min(1,back+Time.deltaTime*.35f); // About three seconds, so a full throw is alongside before it is in hand.
                var near=new Vector3(Mathf.Sign(end.x)*3.2f,0,Mathf.Clamp(end.z,-5,5)); // Beside the hull.
                var w=hull.TransformPoint(Vector3.Lerp(end,near,back));w.y=ocean.DisplayHeight(w.N());
                var half=hull.right*Mathf.Sign(end.x)*TunaView.Pole; // Half its length, away from the boat.
                TunaView.Lay(harpoon,w-half,w+half,hull.up);
            }
            else if(!gone)Rest(t,world,me,eye);
            // Its line, from the rail to its butt. None when it never went over the side.
            bool roped=gone && !Aboard;
            if(line.gameObject.activeSelf!=roped)line.gameObject.SetActive(roped);
            if(roped)TunaView.Stretch(line,hull.TransformPoint(new Vector3(Mathf.Sign(end.x)*2.2f,1,Mathf.Clamp(end.z,-5,5))),harpoon.position-harpoon.up*TunaView.Pole,.012f);
        }
        // Draws it in somebody's hands or on its rack. The parameters are those of Show.
        void Rest(Threat t,in Snapshot world,ulong me,Transform eye)
        {
            if(t.Harpooner!=0 && TunaView.Hold(view,world,t.Harpooner-1,me,eye,null,grips,out var hand,out var look)) // hand: the right hand. look: the way it points. World.
            {
                bool mine=world.At(t.Harpooner-1).Id==me;
                TunaView.Carry(harpoon,hand,look,hull.up,mine);
                if(mine){Bar=true;BarWay=look;}
                return;
            }
            var rack=hull.TransformPoint(SharkHarpoon.Rack.U());
            TunaView.Lay(harpoon,rack+hull.up*TunaView.Pole,rack-hull.up*TunaView.Pole,hull.forward);
        }
    }
}
