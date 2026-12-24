using System;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Draws the things of LooseProps on one boat. Presentation only: no colliders and nothing on the network.
    sealed class LooseView
    {
        const float Smallest=.012f;       // Share of the screen's height under which a thing is not drawn. A mug goes at about 6 m. Trial.
        readonly LooseProps props;        // Where they are.
        readonly Transform[][] shapes;    // Their objects, by room and then in the order of Room.Props.
        readonly GameObject[][] coffee;   // What is in each mug, or null. Hidden once the mug has fallen over.
        bool tidy;                        // Everything is in its place, and drawn there.

        // gear: the hidden LooseGear model with their meshes, or null on Tin Minnow, whose own objects move. deck: what they are drawn on, in deck metres.
        public LooseView(LooseProps props,Transform gear,Transform deck)
        {
            this.props=props;
            shapes=Array.ConvertAll(props.Rooms,room=>new Transform[room.Props.Length]);
            coffee=Array.ConvertAll(props.Rooms,room=>new GameObject[room.Props.Length]);
            for(int r=0;r<shapes.Length;r++)
                for(int i=0;i<shapes[r].Length;i++)
                {
                    string part=props.Rooms[r].Props[i].Kind.Part;
                    bool mug=part.Contains("ug"); // "MugRed" or "Coffee mug".
                    if(!gear)
                    {
                        shapes[r][i]=deck.Find(part);
                        if(!mug)continue;
                        var drink=deck.Find("Coffee");
                        drink.SetParent(shapes[r][i],true);
                        coffee[r][i]=drink.gameObject;
                        continue;
                    }
                    var shape=shapes[r][i]=Copy(gear,part,deck,true);
                    if(mug)coffee[r][i]=Copy(gear,"Coffee",shape,false).gameObject;
                    var levels=shape.gameObject.AddComponent<LODGroup>(); // Only leaves them out from far away, so that nobody on deck pays for them.
                    levels.SetLODs(new[]{new LOD(Smallest,shape.GetComponentsInChildren<Renderer>())});
                    levels.RecalculateBounds();
                }
            Draw();tidy=true;
        }
        // A new object with the mesh of one part. gear: the model. part: its name there; the logbook is the model itself. shadow: whether it casts one.
        static Transform Copy(Transform gear,string part,Transform parent,bool shadow)
        {
            var source=part==gear.name?gear:gear.Find(part);
            var copy=new GameObject(part){layer=source.gameObject.layer};
            copy.transform.SetParent(parent,false);
            copy.AddComponent<MeshFilter>().sharedMesh=source.GetComponent<MeshFilter>().sharedMesh;
            var look=copy.AddComponent<MeshRenderer>();
            look.sharedMaterial=source.GetComponent<MeshRenderer>().sharedMaterial;
            bool thin=part=="Fork" || part=="Knife" || part=="Pencil"; // Their shadows are too thin to see.
            if(thin || !shadow)look.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            return copy.transform;
        }
        // Puts everything back in its place.
        public void Tidy()
        {
            if(tidy)return;
            props.Tidy();Draw();tidy=true;
        }
        // hull: the boat as drawn, with her speeds. dt: seconds since the last frame. landed: see LooseProps.
        public void Step(Frame hull,float dt,Action<V,float> landed)
        {
            if(!props.Step(hull,dt,landed))return;
            Draw();tidy=false;
        }
        void Draw()
        {
            for(int r=0;r<shapes.Length;r++)
                for(int i=0;i<shapes[r].Length;i++)
                {
                    ref var p=ref props.Rooms[r].Props[i];
                    shapes[r][i].SetLocalPositionAndRotation(p.Foot.U(),p.Turn.U());
                    if(coffee[r][i] && coffee[r][i].activeSelf==p.Fallen)coffee[r][i].SetActive(!p.Fallen);
                }
        }
    }
}
