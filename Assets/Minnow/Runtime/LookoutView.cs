using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Draws the ladder to the wheelhouse roof, and the binoculars of whoever sits up there. Presentation only.
    // shortcut: simple shapes built in code. Swap in detailed models when some are made.
    sealed class LookoutView
    {
        const float Half=.2f,Step=.3f;                       // Half the width of the ladder, and between two rungs, metres.
        readonly ShipView ship;
        readonly Transform root;                             // Parent of it all.
        readonly Transform[] glasses=new Transform[2];       // The binoculars of each seat.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.

        public LookoutView(ShipView ship)
        {
            this.ship=ship;
            root=NetRigView.Group(ship.hull,"Lookout",Vector3.zero);
            Material alloy=Paint("Ladder",new Color(.68f,.71f,.72f),.8f),black=Paint("Binoculars",new Color(.05f,.06f,.06f),.1f),lens=Paint("Lens",new Color(.25f,.12f,.3f),.6f);
            // From the feet of the ladder, just clear of the wall, to a little above the roof. It leans where the roof is farther in.
            Vector3 low=Lookout.Foot.U(),high=Lookout.Edge.U();
            var wall=Vector3.ProjectOnPlane(high-low,Vector3.up).normalized; // Towards the wheelhouse, level.
            bool upright=Deck.Boat==Boat.Northbound; // Hers stands in front of the edge of her roof, and does not lean.
            if(upright){low+=wall*.22f;high=new Vector3(low.x,high.y,low.z);}
            else{high-=wall*.1f;low+=wall*Mathf.Min(.3f,Vector3.Dot(high-low,wall));}
            var up=(high-low).normalized;var across=Vector3.Cross(Vector3.up,wall)*Half; // Along the ladder, and from its middle to one side.
            for(int side=-1;side<=1;side+=2)NetRigView.Pipe(root,alloy,low+across*side,high+up*.5f+across*side,.022f);
            for(float at=Step;at<(high-low).magnitude;at+=Step) // Metres up the ladder.
                NetRigView.Pipe(root,alloy,low+up*at-across,low+up*at+across,.015f);
            for(int side=-1;upright && side<=1;side+=2)
            {
                foreach(float at in new[]{.9f,2.5f,3.6f,5.55f}) // Metres up. Stays to the wall behind, which is .33 to .36 away, and none in front of the windows.
                    NetRigView.Pipe(root,alloy,low+up*at+across*side,low+up*at+across*side+wall*.36f,.015f);
                Vector3 top=high+up*.5f+across*side,over=top+wall*.4f; // A grab rail from the ladder's top to the roof.
                NetRigView.Pipe(root,alloy,top,over,.022f);
                NetRigView.Pipe(root,alloy,over,over-up*.52f,.022f);
            }
            for(int i=0;i<2;i++)
            {
                var g=glasses[i]=NetRigView.Group(root,"Binoculars",Vector3.zero);
                for(int side=-1;side<=1;side+=2)
                {
                    NetRigView.Pipe(g,black,new Vector3(side*.04f,0,0),new Vector3(side*.05f,0,.17f),.03f);
                    NetRigView.Pipe(g,lens,new Vector3(side*.05f,0,.168f),new Vector3(side*.05f,0,.173f),.026f);
                }
                NetRigView.Pipe(g,black,new Vector3(-.04f,0,.07f),new Vector3(.04f,0,.07f),.014f);
            }
        }
        Material Paint(string name,Color c,float metal=0)
        {
            var lit=Shader.Find("HDRP/Lit");
            var m=new Material(lit?lit:ship.panel.sharedMaterial.shader){name=name};
            m.SetColor("_BaseColor",c);m.SetFloat("_Metallic",metal);m.SetFloat("_Smoothness",.45f);
            paints.Add(m);return m;
        }
        // me: the player whose own eyes these are, or 0 when seen from outside. Their own binoculars are the frame on the screen.
        public void Show(Snapshot world,ulong me)
        {
            root.gameObject.SetActive(true);
            foreach(var g in glasses)g.gameObject.SetActive(false);
            for(int i=0;i<6;i++)
            {
                var s=world.At(i);
                if(s.Id==0 || s.Id==me || !Lookout.Up(s))continue;
                var body=ship.sailors[i];var g=glasses[s.Rescue&1];
                g.gameObject.SetActive(true);
                g.SetPositionAndRotation(body.TransformPoint(0,1.63f,.16f),body.rotation*Quaternion.Euler(s.Pitch,0,0));
                ship.ReachRod(i,g.TransformPoint(-.07f,-.02f,.08f),g.TransformPoint(.07f,-.02f,.08f));
            }
        }
        public void Hide()=>root.gameObject.SetActive(false);
        public void Dispose()
        {
            if(root)Object.Destroy(root.gameObject);
            foreach(var m in paints)Object.Destroy(m);
        }
    }
}
