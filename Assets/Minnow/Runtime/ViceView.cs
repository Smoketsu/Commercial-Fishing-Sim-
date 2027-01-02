using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Draws beer cans, lit cigarettes and the dice. Presentation only: the host has decided everything before this sees it.
    // Uses the detailed models when the scene has them, and plain shapes of the same size when it was generated before them.
    sealed class ViceView
    {
        const float Die=.09f;                               // Edge of one die, metres. Large, so everyone round the deck can read it.
        static readonly int Daylight=Shader.PropertyToID("_FoamLight"),Place=Shader.PropertyToID("_Place"); // Inputs of the smoke and ember shaders: daylight, and whose smoke it is.
        readonly ShipView ship;
        readonly Transform root;                            // Parent of everything that is not in somebody's hand or mouth.
        readonly List<Material> paints=new List<Material>();// Destroyed with the view.
        readonly bool[] had=new bool[6],glass=new bool[6];  // By crew place: whether they held a drink at the last look, and whether it is a pint from the tap.
        readonly Material beer,foam;                        // The pint and its head.
        readonly Material can,band,lid,paper,ember,coal,smoke,bone,red,pip; // ember: tip of the plain cigarette. coal: tip of the detailed one.
        readonly Transform[] cans=new Transform[6],cigs=new Transform[6]; // One for each crew place.
        readonly Transform[] plumes=new Transform[6];      // The smoke above each crew place's cigarette.
        readonly Transform[] dice=new Transform[4];         // The first two belong to the player who offered.
        // Outward direction of the face with 1, 2, 3, 4, 5 and 6 spots. Opposite faces add up to 7.
        static readonly Vector3[] Faces={Vector3.up,Vector3.forward,Vector3.right,Vector3.left,Vector3.back,Vector3.down};
        int game=-1;                                        // Number of the dice game that spot belongs to.
        Vector3 spot,away;                                  // Middle of that game on the deck, and the direction from one player to the other, in the hull's own metres.

        public ViceView(ShipView ship)
        {
            this.ship=ship;
            root=NetRigView.Group(ship.hull,"Beer, cigarettes and dice",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=0)=>NetRigView.Paint(paints,lit,name,tint,metal);
            can=Paint("Can",new Color(.05f,.36f,.42f),.3f);band=Paint("Can label",new Color(.93f,.86f,.66f));
            lid=Paint("Can lid",new Color(.72f,.74f,.75f),.8f);
            beer=Paint("Beer",new Color(.78f,.45f,.07f));foam=Paint("Foam",new Color(.95f,.92f,.82f));
            paper=Paint("Cigarette",new Color(.92f,.9f,.84f));ember=Paint("Ember",new Color(1,.3f,.06f));
            smoke=new Material(Resources.Load<Shader>("Vices/CigaretteSmoke")){name="Cigarette smoke"};paints.Add(smoke);
            coal=new Material(Resources.Load<Shader>("Vices/CigaretteEmber")){name="Cigarette ember"};paints.Add(coal);
            bone=Paint("Pale die",new Color(.93f,.9f,.8f));red=Paint("Red die",new Color(.72f,.09f,.07f));pip=Paint("Die spots",new Color(.05f,.05f,.05f));
            if(ember.HasProperty("_EmissiveExposureWeight"))
            {
                ember.SetFloat("_EmissiveExposureWeight",0);// Glows the same at noon and at night.
                ember.SetVector("_EmissiveColor",new Vector4(1.4f,.35f,.05f,1));
            }
            var mark=new MaterialPropertyBlock();           // Carries the crew place to the shader.
            for(int i=0;i<6;i++)
            {
                plumes[i]=NetRigView.Part(root,PrimitiveType.Quad,smoke,Vector3.zero,Vector3.one);
                var draw=plumes[i].GetComponent<Renderer>();
                mark.SetFloat(Place,i);draw.SetPropertyBlock(mark);
                draw.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;draw.receiveShadows=false;
            }
            for(int i=0;i<4;i++)dice[i]=BuildDie(i<2?bone:red);
        }
        // The detailed model called name, put on t. Null when the scene lacks it.
        Transform Detailed(string name,Transform t)=>ship.HasGear(name)?ship.AddGear(name,t,Vector3.zero):null;
        Transform BuildCan()
        {
            var c=NetRigView.Group(root,"Soggy Gull lager",Vector3.zero);
            if(Detailed("BeerCan",c))return c;
            // Unity's cylinder is 2 m tall and 1 m wide.
            NetRigView.Part(c,PrimitiveType.Cylinder,can,Vector3.zero,new Vector3(.066f,.058f,.066f));
            NetRigView.Part(c,PrimitiveType.Cylinder,band,Vector3.zero,new Vector3(.0675f,.022f,.0675f));
            NetRigView.Part(c,PrimitiveType.Cylinder,lid,Vector3.up*.06f,new Vector3(.056f,.004f,.056f));
            return c;
        }
        // As tall as a can, so that the same hand and the same sip fit it.
        Transform BuildPint()
        {
            var c=NetRigView.Group(root,"Pint",Vector3.zero);
            NetRigView.Part(c,PrimitiveType.Cylinder,lid,Vector3.down*.06f,new Vector3(.068f,.006f,.068f)); // The glass's foot.
            NetRigView.Part(c,PrimitiveType.Cylinder,beer,Vector3.down*.006f,new Vector3(.076f,.05f,.076f));
            NetRigView.Part(c,PrimitiveType.Cylinder,foam,Vector3.up*.057f,new Vector3(.079f,.013f,.079f));
            return c;
        }
        // Points along +Z from the lips to the lit end.
        Transform BuildCigarette()
        {
            var c=NetRigView.Group(root,"Damp Squib cigarette",Vector3.zero);
            var model=Detailed("Cigarette",c);
            if(model)
            {
                var tip=model.Find("Ember");                // The lit end, a part of its own so that it can glow.
                if(tip)
                {
                    var draw=tip.GetComponent<Renderer>();
                    coal.SetTexture("_Coal",draw.sharedMaterial.GetTexture("_BaseColorMap"));
                    draw.sharedMaterial=coal;
                }
                return c;
            }
            NetRigView.Part(c,PrimitiveType.Cylinder,paper,Vector3.forward*.045f,new Vector3(.011f,.045f,.011f)).localRotation=Quaternion.Euler(90,0,0);
            NetRigView.Part(c,PrimitiveType.Sphere,ember,Vector3.forward*.092f,Vector3.one*.013f);
            return c;
        }
        Transform BuildDie(Material body)
        {
            var d=NetRigView.Group(root,"Die",Vector3.zero);
            if(Detailed(body==red?"DieRed":"DieBone",d))return d; // Their spots are on the same sides as Faces.
            NetRigView.Part(d,PrimitiveType.Cube,body,Vector3.zero,Vector3.one*Die);
            var spots=body==red?band:pip;                   // Pale spots on red.
            for(int n=1;n<=6;n++)
            {
                Vector3 face=Faces[n-1],across=new Vector3(face.y,face.z,face.x),up=Vector3.Cross(face,across);
                void Spot(float x,float y)
                {
                    var t=NetRigView.Part(d,PrimitiveType.Sphere,spots,(face*.5f+(across*x+up*y)*.27f)*Die,new Vector3(.19f,.19f,.03f)*Die);
                    t.localRotation=Quaternion.LookRotation(face,up);
                }
                if(n%2==1)Spot(0,0);
                if(n>1){Spot(-1,-1);Spot(1,1);}
                if(n>3){Spot(-1,1);Spot(1,-1);}
                if(n==6){Spot(-1,0);Spot(1,0);}
            }
            return d;
        }
        // How far a can is lifted to the mouth, 0 to 1. held: seconds since it was opened.
        public static float Sip(float held)=>SeaMotion.Ease(1.6f*Mathf.Sin((held-.6f)*1.95f));

        public void Hide()
        {
            if(root.gameObject.activeSelf)root.gameObject.SetActive(false);
            HideMouths(-1);
            System.Array.Clear(had,0,had.Length);           // Nobody drinks while this is hidden, so the next drink is a new one.
        }
        void HideMouths(int i)                              // One place, or all of them for -1.
        {
            for(int k=0;k<6;k++)if((i<0 || i==k) && cigs[k])cigs[k].gameObject.SetActive(false);
        }
        public void OwnCan(Vector3 at,Quaternion turn)
        {
            if(own<0 || !cans[own])return;
            cans[own].localScale=Vector3.one;               // A crew mate's is drawn larger.
            cans[own].gameObject.SetActive(true);cans[own].SetPositionAndRotation(at,turn);
        }
        int own=-1;                                         // This player's crew place.

        // now: what the host sent. age: seconds since it arrived. thrown: seconds since the dice were thrown.
        // world, self: what this screen draws. outside: this player sees their own figure. eye: the camera.
        // day: HullContact.SmokeLight, the light on the smoke and the fog. Zero when there is none yet.
        public void Show(ViceImage now,float age,float thrown,Snapshot world,Sailor self,bool outside,Transform eye,Vector4 day)
        {
            if(day!=Vector4.zero){smoke.SetVector(Daylight,day);coal.SetVector(Daylight,day);}
            root.gameObject.SetActive(true);
            for(int i=0;i<6;i++)
            {
                var s=world.At(i);var h=now.At(i);
                bool me=s.Id==self.Id && s.Id!=0;           // This player.
                if(me)own=i;
                bool firstPerson=me && !outside,known=s.Id!=0 && s.Id==h.Id && s.Mode!=Mode.Ghost;
                var figure=ship.Figure(i);                  // Null for the plain box crew.
                bool drinks=known && h.Can && Vices.Free(s,world.Box.Owner,world.Line.User,world.Fishing.Busy(s.Id)) && !(figure && figure.Busy);
                if(known && h.Can && !had[i])               // A new drink. In the bar it comes in a glass.
                {
                    bool tap=LanternRow.InBar(s.Pos-Harbor.Berth);
                    if(tap!=glass[i] && cans[i]){Object.Destroy(cans[i].gameObject);cans[i]=null;}
                    glass[i]=tap;
                }
                had[i]=known && h.Can;
                if(drinks && !cans[i])cans[i]=glass[i]?BuildPint():BuildCan();
                if(cans[i])cans[i].gameObject.SetActive(drinks && !firstPerson); // OwnCan shows this player's own.
                if(drinks && !firstPerson)
                {
                    float sip=Sip(h.Held+age);
                    var body=ship.sailors[i];
                    if(figure)figure.Drink(cans[i],sip);
                    else
                    {
                        var at=body.TransformPoint(Vector3.Lerp(new Vector3(.21f,1.12f,.36f),new Vector3(.05f,1.46f,.22f),sip));
                        ship.Reach(i,1,at);
                        cans[i].SetPositionAndRotation(at,body.rotation*Quaternion.Euler(-65*sip,0,0));
                    }
                }
                Mouth(i,known && h.Smoke>0 && !Danger.Wet(s.Mode),firstPerson,eye);
            }
            Throw(now.Game,thrown,world,self);
        }
        // lit: this person is smoking. firstPerson: hold it in front of the camera, because their own head is not drawn.
        void Mouth(int i,bool lit,bool firstPerson,Transform eye)
        {
            var figure=ship.Figure(i);
            if(!firstPerson && !figure)lit=false;           // Only the modelled crew have a mouth.
            plumes[i].gameObject.SetActive(lit);
            if(!lit){HideMouths(i);return;}
            if(!cigs[i])cigs[i]=BuildCigarette();           // Also after a change of clothes, which takes the old one with it.
            var c=cigs[i];
            c.gameObject.SetActive(true);
            if(firstPerson)
            {
                if(c.parent!=root){c.SetParent(root,false);}
                c.localScale=Vector3.one*.7f;
                c.SetPositionAndRotation(eye.TransformPoint(.035f,-.095f,.1f),eye.rotation*Quaternion.Euler(8,6,0));
            }
            else figure.Bite(c);
            var tip=c.TransformPoint(0,0,.095f);
            float size=firstPerson ? .3f:1;                 // Full size this close to the eye would block the view.
            var plume=plumes[i];                            // An upright quad with its lower edge at the lit end, turned about that upright to the camera.
            plume.SetPositionAndRotation(tip+Vector3.up*(.225f*size),Quaternion.LookRotation(Vector3.Cross(eye.right,Vector3.up),Vector3.up));
            plume.localScale=new Vector3(.18f,.45f,1)*size;
        }
        void Throw(Dice d,float thrown,Snapshot world,Sailor self)
        {
            foreach(var die in dice)die.gameObject.SetActive(d.Rolled);
            if(!d.Rolled)return;
            if(game!=d.Number)
            {
                Vector3 Feet(ulong id){var s=id==self.Id?self:world.Get(id);return ship.hull.InverseTransformPoint(s.World(world.Hull).U());}
                Vector3 a=Feet(d.From),b=Feet(d.To);
                spot=(a+b)*.5f;spot.y=Mathf.Min(a.y,b.y)+Die/2;
                away=b-a;away.y=0;away=away.sqrMagnitude<.01f?Vector3.forward:away.normalized;
                game=d.Number;
            }
            float u=Mathf.Clamp01(thrown/1.2f),rest=1-u;    // Progress of the throw, and what is left of it.
            var side=new Vector3(away.z,0,-away.x);
            for(int i=0;i<4;i++)
            {
                int value=i==0?d.A:i==1?d.B:i==2?d.C:d.D;
                var end=spot+away*(i<2?-.16f:.16f)+side*(i%2==0?-.09f:.09f); // Each pair stops nearer its owner.
                var start=end+(i<2?away:-away)*-.45f;       // Thrown from its owner's side.
                dice[i].localPosition=Vector3.Lerp(start,end,1-rest*rest)+Vector3.up*(.45f*rest*Mathf.Abs(Mathf.Cos(u*Mathf.PI*2.5f)));
                var spin=Quaternion.AngleAxis(1100*rest*rest,new Vector3(1,.4f*i-.5f,.7f-.3f*i).normalized);
                dice[i].localRotation=spin*Quaternion.Euler(0,20*i-25,0)*Quaternion.FromToRotation(Faces[value-1],Vector3.up);
            }
        }
        public void Dispose()
        {
            foreach(var c in cigs)if(c)Object.Destroy(c.gameObject); // They may be on somebody's face.
            if(root)Object.Destroy(root.gameObject);
            foreach(var p in paints)Object.Destroy(p);
        }
    }
}
