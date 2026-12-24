using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Draws sea junk: the piece itself, the hook and rope, what comes out, and the finds on the wheelhouse roof. Presentation only.
    // Simple shapes built in code stand in for every detailed model that the scene lacks.
    sealed class JunkView
    {
        static readonly float[] Lids={235,255,200,225};      // How far the lid of each kind opens, degrees. Its far end then rests on the deck.
        const int Pieces=8;                                  // Straight pieces of the rope.
        const float Swing=.7f;                               // Seconds from the water to the deck.
        const float Grown=1.6f;                              // Times its size that the flag is drawn from 70 m away, so that somebody can spot it.
        readonly ShipView ship;
        readonly Transform root,flag,hook,prizes;            // Parent of it all, the pole on floating junk, the hook, and parent of the contents.
        readonly Transform[] kinds=new Transform[4],lids=new Transform[4]; // One for each JunkKind, and its lid.
        readonly Transform[] finds=new Transform[8];         // One for each JunkPrize, shown as it comes out.
        readonly Transform[] roof=new Transform[SeaJunk.Keepers]; // The same finds up on the roof.
        readonly Transform[] rope=new Transform[Pieces];
        readonly Transform gnome,cup;                        // The gnome and the trophy when they are off the roof.
        float stare=180;                                      // Which way it looks while it stands about, degrees from the bow.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly Shader lit;
        int number=-1;                                       // The piece that the next fields belong to.
        JunkPhase phase;                                     // Its phase in the last frame.
        Vector3 near,from;                                   // Where it is drawn and where its swing aboard began, deck metres.
        Vector3 flight,speed;                                // The flying hook and its speed, world axes.
        public float Twirl=40;                               // How fast the disco ball turns, degrees a second,
        float spin;                                          // and how far it has turned.
        float under;                                         // Metres it is pulled under now, eased.
        public Vector3 At {get;private set;}                 // Where it is drawn, world metres.

        public JunkView(ShipView ship)
        {
            this.ship=ship;
            lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            root=NetRigView.Group(ship.hull,"Sea junk",Vector3.zero);
            Material wood=Paint("Old wood",new Color(.45f,.27f,.12f)),dark=Paint("Dark wood",new Color(.25f,.14f,.07f)),iron=Paint("Rust",new Color(.36f,.17f,.09f),.5f),
                leather=Paint("Leather",new Color(.5f,.16f,.1f)),enamel=Paint("Enamel",new Color(.88f,.9f,.87f),.2f),red=Paint("Flag",new Color(.85f,.1f,.06f)),
                line=Paint("Hook rope",new Color(.82f,.7f,.42f)),steel=Paint("Hook",new Color(.5f,.53f,.55f),.8f);

            // Each stands on its origin, about 0.9 m tall. Its lid is a group hinged at the back.
            Transform Kind(JunkKind kind,float hinge,float back)
            {
                var g=kinds[(int)kind]=NetRigView.Group(root,kind.ToString(),Vector3.zero);
                lids[(int)kind]=NetRigView.Group(g,"Lid",new Vector3(0,hinge,back));
                return g;
            }
            // The detailed model of a kind in place of the shapes below, when the scene has it. Its lid hangs on our hinge.
            bool Detailed(JunkKind kind)
            {
                string name="Junk"+kind;                     // Such as JunkCrate.
                if(!ship.HasGear(name))return false;
                var lid=ship.AddGear(name,kinds[(int)kind],Vector3.zero).Find("Lid");
                if(lid)lid.SetParent(lids[(int)kind],true);
                return true;
            }
            var t=Kind(JunkKind.Crate,.8f,-.45f);
            if(!Detailed(JunkKind.Crate))
            {
                Box(t,wood,0,.4f,0,.9f,.8f,.9f);
                foreach(float y in new[]{.1f,.7f})Box(t,dark,0,y,0,.95f,.12f,.95f);
                Box(lids[0],dark,0,.04f,.45f,.98f,.08f,.98f);
            }
            t=Kind(JunkKind.Barrel,.9f,-.35f);
            if(!Detailed(JunkKind.Barrel))
            {
                NetRigView.Part(t,PrimitiveType.Cylinder,wood,new Vector3(0,.45f,0),new Vector3(.74f,.45f,.74f));
                foreach(float y in new[]{.15f,.45f,.75f})NetRigView.Part(t,PrimitiveType.Cylinder,iron,new Vector3(0,y,0),new Vector3(.78f,.035f,.78f));
                NetRigView.Part(lids[1],PrimitiveType.Cylinder,dark,new Vector3(0,.03f,.35f),new Vector3(.7f,.03f,.7f));
            }
            t=Kind(JunkKind.Suitcase,.4f,-.35f);
            if(!Detailed(JunkKind.Suitcase))
            {
                Box(t,leather,0,.2f,0,1.05f,.4f,.7f);
                Box(lids[2],leather,0,.09f,.35f,1.05f,.18f,.7f);Box(lids[2],dark,0,.1f,.73f,.3f,.05f,.05f);
                foreach(float x in new[]{-.3f,.3f})Box(lids[2],line,x,.09f,.35f,.07f,.2f,.73f);
            }
            t=Kind(JunkKind.Bathtub,.62f,-.4f);
            if(!Detailed(JunkKind.Bathtub))
            {
                Box(t,enamel,0,.16f,0,1.3f,.1f,.7f);
                foreach(int k in new[]{-1,1}){Box(t,enamel,k*.66f,.38f,0,.08f,.5f,.8f);Box(t,enamel,0,.38f,k*.36f,1.35f,.5f,.08f);
                    foreach(int q in new[]{-1,1})Ball(t,steel,k*.5f,.07f,q*.26f,.14f,.14f,.14f);}
                Box(lids[3],wood,0,.03f,.4f,1.4f,.06f,.85f);     // Somebody boarded it up.
            }

            flag=NetRigView.Group(root,"Pole",Vector3.zero);
            NetRigView.Pipe(flag,dark,new Vector3(0,.3f,0),new Vector3(0,2.9f,0),.025f);Box(flag,red,.52f,2.5f,0,1,.7f,.02f);
            hook=NetRigView.Group(root,"Hook",Vector3.zero);
            if(ship.HasGear("GrapnelHook"))ship.AddGear("GrapnelHook",hook,Vector3.zero);
            else NetRigView.Pipe(hook,steel,Vector3.zero,Vector3.up*.3f,.02f);
            if(!ship.HasGear("GrapnelHook"))for(int k=0;k<4;k++)NetRigView.Pipe(hook,steel,Vector3.zero,Quaternion.Euler(0,90*k,0)*new Vector3(.16f,.12f,0),.018f);
            for(int k=0;k<Pieces;k++)rope[k]=NetRigView.Part(root,PrimitiveType.Cube,line,Vector3.zero,Vector3.one);
            prizes=NetRigView.Group(root,"Contents",Vector3.zero);
            for(int i=0;i<8;i++)finds[i]=Find((JunkPrize)i,prizes);
            gnome=Find(JunkPrize.Gnome,root);cup=Find(JunkPrize.Trophy,root);
            for(int i=0;i<roof.Length;i++)
            {
                roof[i]=Find((JunkPrize)i,root);
                roof[i].localPosition=SeaJunk.Shelf(i).U();
                roof[i].localRotation=Quaternion.Euler(0,180,0); // They look at the crew on deck.
            }
        }
        Material Paint(string name,Color tint,float metal=0)=>NetRigView.Paint(paints,lit,name,tint,metal);
        // Middle x, y, z and size w, h, d in metres.
        static Transform Box(Transform parent,Material m,float x,float y,float z,float w,float h,float d)=>
            NetRigView.Part(parent,PrimitiveType.Cube,m,new Vector3(x,y,z),new Vector3(w,h,d));
        static Transform Ball(Transform parent,Material m,float x,float y,float z,float w,float h,float d)=>
            NetRigView.Part(parent,PrimitiveType.Sphere,m,new Vector3(x,y,z),new Vector3(w,h,d));
        readonly Dictionary<string,Material> tints=new Dictionary<string,Material>(); // Paint of the finds, by name.
        Material Tint(string name,float r,float g,float b,float metal=0)
        {
            if(!tints.TryGetValue(name,out var m))tints[name]=m=Paint(name,new Color(r,g,b),metal);
            return m;
        }
        // One find, facing +Z and standing on its origin, 0.6 to 0.9 m tall.
        Transform Find(JunkPrize prize,Transform parent)
        {
            var g=NetRigView.Group(parent,prize.ToString(),Vector3.zero);
            string model="Junk"+prize;                       // The detailed model, such as JunkGnome. It stands the same way.
            if(prize==JunkPrize.Seal && ship.HasGear("HarbourSeal")) // The seal of the inlet, 1.5 m long. A young one fits in a box.
            {
                ship.AddGear("HarbourSeal",g,Vector3.zero).localScale*=.7f;
                return g;
            }
            if(ship.HasGear(model)){ship.AddGear(model,g,Vector3.zero);return g;}
            Material black=Tint("Black",.03f,.03f,.03f),white=Tint("White",.92f,.92f,.88f);
            void Eyes(float x,float y,float z,float size){foreach(int k in new[]{-1,1}){Ball(g,white,k*x,y,z,size,size,size);Ball(g,black,k*x,y,z+size*.35f,size*.5f,size*.5f,size*.5f);}}
            switch(prize)
            {
                case JunkPrize.Duck:
                    var yellow=Tint("Duck",1,.76f,.04f);
                    Ball(g,yellow,0,.27f,0,.62f,.5f,.8f);Ball(g,yellow,0,.66f,.2f,.42f,.42f,.42f);Ball(g,yellow,0,.42f,-.4f,.2f,.2f,.26f);
                    Ball(g,Tint("Beak",.95f,.35f,.03f),0,.62f,.43f,.24f,.09f,.22f);Eyes(.11f,.74f,.36f,.08f);break;
                case JunkPrize.Gnome:
                    Ball(g,Tint("Gnome coat",.12f,.3f,.62f),0,.25f,0,.46f,.5f,.4f);Ball(g,Tint("Skin",.86f,.58f,.42f),0,.52f,0,.3f,.28f,.28f);
                    Ball(g,white,0,.4f,.12f,.3f,.34f,.16f);Ball(g,Tint("Skin",0,0,0),0,.52f,.16f,.09f,.08f,.1f);Eyes(.07f,.57f,.12f,.05f);
                    for(int k=0;k<5;k++)NetRigView.Part(g,PrimitiveType.Cylinder,Tint("Gnome hat",.78f,.06f,.05f),new Vector3(0,.63f+k*.075f,-.006f*k*k),new Vector3(.3f-k*.058f,.04f,.3f-k*.058f));
                    break;
                case JunkPrize.Disco:
                    Ball(g,Tint("Mirror",.8f,.84f,.9f,.95f),0,.42f,0,.6f,.6f,.6f);NetRigView.Pipe(g,black,new Vector3(0,0,0),new Vector3(0,.14f,0),.05f);
                    for(int k=0;k<40;k++)                    // Mirrors all round, evenly spread.
                    {
                        float y=1-2*(k+.5f)/40,a=k*2.39996f;var way=new Vector3(Mathf.Cos(a)*Mathf.Sqrt(1-y*y),y,Mathf.Sin(a)*Mathf.Sqrt(1-y*y));
                        var tile=NetRigView.Part(g,PrimitiveType.Cube,k%3==0?Tint("Pink mirror",.9f,.3f,.6f,.7f):k%3==1?Tint("Blue mirror",.25f,.5f,.95f,.7f):white,
                            new Vector3(0,.42f,0)+way*.295f,new Vector3(.085f,.085f,.02f));
                        tile.localRotation=Quaternion.LookRotation(way);
                    }
                    break;
                case JunkPrize.Flamingo:
                    var pink=Tint("Flamingo",.98f,.32f,.5f);
                    foreach(int k in new[]{-1,1})NetRigView.Pipe(g,black,new Vector3(k*.07f,0,0),new Vector3(k*.07f,.45f,0),.012f);
                    Ball(g,pink,0,.55f,-.03f,.27f,.28f,.48f);NetRigView.Pipe(g,pink,new Vector3(0,.6f,.17f),new Vector3(0,.86f,.27f),.035f);
                    Ball(g,pink,0,.9f,.29f,.14f,.14f,.18f);Ball(g,black,0,.85f,.4f,.05f,.1f,.1f);Eyes(.05f,.93f,.33f,.04f);break;
                case JunkPrize.Trophy:
                    var gold=Tint("Gold",.95f,.65f,.12f,.85f);
                    Box(g,black,0,.07f,0,.34f,.14f,.34f);NetRigView.Pipe(g,gold,new Vector3(0,.14f,0),new Vector3(0,.4f,0),.035f);Ball(g,gold,0,.53f,0,.36f,.36f,.36f);
                    NetRigView.Pipe(g,gold,new Vector3(0,.55f,0),new Vector3(0,.74f,0),.19f);
                    foreach(int k in new[]{-1,1})Ball(g,gold,k*.23f,.6f,0,.12f,.22f,.05f);
                    break;
                case JunkPrize.Seal:
                    var fur=Tint("Seal",.27f,.3f,.33f);
                    Ball(g,fur,0,.3f,-.12f,.5f,.6f,.85f);Ball(g,fur,0,.66f,.12f,.38f,.36f,.4f);Ball(g,Tint("Muzzle",.6f,.62f,.62f),0,.6f,.3f,.22f,.15f,.16f);
                    Ball(g,black,0,.65f,.38f,.07f,.05f,.05f);Eyes(.1f,.73f,.27f,.08f);
                    foreach(int k in new[]{-1,1}){Ball(g,fur,k*.3f,.12f,.05f,.34f,.07f,.2f).localRotation=Quaternion.Euler(0,0,-k*25);
                        for(int q=0;q<3;q++)NetRigView.Pipe(g,white,new Vector3(k*.08f,.59f,.36f),new Vector3(k*.27f,.55f+.04f*q,.38f),.004f);}
                    break;
                case JunkPrize.Glove:
                    var spring=Tint("Spring",.6f,.62f,.64f,.8f);
                    for(int k=0;k<8;k++)NetRigView.Pipe(g,spring,new Vector3(k%2==0?-.1f:.1f,k*.1f,0),new Vector3(k%2==0?.1f:-.1f,k*.1f+.1f,0),.014f);
                    var boxing=Tint("Boxing glove",.8f,.05f,.05f);
                    Ball(g,boxing,0,1,0,.42f,.44f,.4f);Ball(g,boxing,.2f,.92f,.08f,.18f,.26f,.18f);NetRigView.Pipe(g,white,new Vector3(0,.76f,0),new Vector3(0,.86f,0),.13f);
                    break;
                case JunkPrize.Smaller:                      // A smaller crate, drawn as the next piece once it is out. Half the size of the detailed one.
                    if(ship.HasGear("JunkCrate")){ship.AddGear("JunkCrate",g,Vector3.zero).localScale*=.5f;break;}
                    Box(g,Tint("Small crate",.45f,.27f,.12f),0,.22f,0,.45f,.44f,.45f);break;
            }
            return g;
        }

        public void Hide(){if(root.gameObject.activeSelf)root.gameObject.SetActive(false);number=-1;}
        // j: the junk as this player knows it. age: seconds in this phase. show: the boat and crew as drawn. eye: the camera, world metres.
        public void Show(Junk j,float age,Snapshot show,Ocean ocean,Vector3 eye)
        {
            root.gameObject.SetActive(true);
            var hull=show.Hull;
            bool ridden=false,trailed=false;                 // Somebody has the duck, or the flamingo, out behind the boat.
            for(int i=0;i<6;i++){ridden|=Ski.OnDuck(show.At(i));trailed|=Trail.Pink(show.At(i));}
            for(int i=0;i<roof.Length;i++)roof[i].gameObject.SetActive((j.Kept>>i&1)!=0 && !(j.Phase==JunkPhase.Opened && (int)j.Prize==i) && !(ridden && i==(int)JunkPrize.Duck) && !(trailed && i==(int)JunkPrize.Flamingo));
            roof[(int)JunkPrize.Disco].localRotation=Quaternion.Euler(0,spin=Mathf.Repeat(spin+Time.deltaTime*Twirl,360),0);

            bool floats=j.Phase==JunkPhase.Adrift || j.Phase==JunkPhase.Thrown,deck=j.Phase==JunkPhase.Aboard || j.Phase==JunkPhase.Opened;
            var told=floats?hull.Local(j.Point).U():j.Point.U(); // Where the host says it is, deck metres.
            bool fresh=number!=j.Number || phase==JunkPhase.None; // Not drawn before.
            if(fresh)near=told;
            if(j.Phase==JunkPhase.Aboard && phase!=JunkPhase.Aboard)from=phase==JunkPhase.Hooked && !fresh?near:told;
            if(j.Phase==JunkPhase.Thrown && phase!=JunkPhase.Thrown){flight=hull.World(j.Hook).U();speed=j.Speed.U();}
            number=j.Number;phase=j.Phase;

            // The piece: on the waves of this screen, or swinging aboard, or standing on deck.
            Quaternion turn;
            under=Mathf.MoveTowards(under,j.Diving!=0?SeaJunk.Dip:0,Time.deltaTime*4);
            if(deck)
            {
                float t=j.Phase==JunkPhase.Aboard?Mathf.Clamp01(age/Swing):1;
                near=Vector3.Lerp(from,told,t)+Vector3.up*(t<1?4*t*(1-t)*1.4f:0);
                if(t>=1)near=from=told;
                float shake=j.Phase==JunkPhase.Aboard && j.Hits>0?2+j.Hits:0; // Degrees it rocks once somebody has been at the lid.
                At=hull.World(new V(near.x,near.y,near.z)).U();
                turn=hull.Rotation.U()*Quaternion.Euler(0,j.Rail.X<0?75:-75,shake*Mathf.Sin(Time.time*13)); // The hinge is at the rail, so the crew sees in.
            }
            else
            {
                near=floats?told:Vector3.Lerp(near,told,1-Mathf.Exp(-Time.deltaTime*9));
                var p=floats?j.Point:hull.World(new V(near.x,near.y,near.z));
                At=new Vector3(p.X,ocean.DisplayHeight(p)-.4f-under,p.Z);
                turn=Quaternion.Euler(9*Mathf.Sin(Time.time*1.3f),j.Number*70+12*Mathf.Sin(Time.time*.4f),11*Mathf.Sin(Time.time*1.7f+1));
            }
            bool there=j.Phase!=JunkPhase.None;
            float size=j.Small!=0?.55f:1;
            for(int i=0;i<4;i++)
            {
                bool on=there && i==(int)j.Kind;kinds[i].gameObject.SetActive(on);
                if(!on)continue;
                kinds[i].SetPositionAndRotation(At,turn);kinds[i].localScale=Vector3.one*size;
                float open=j.Phase==JunkPhase.Opened?Mathf.Min(1,age*5):0; // How far the lid is thrown back.
                lids[i].localRotation=Quaternion.Euler(-Lids[i]*open-(j.Phase==JunkPhase.Aboard?j.Hits*1.5f:0),0,0);
                if(i==(int)JunkKind.Barrel)lids[i].localPosition=new Vector3(0,.9f-.22f*open,-.35f-.01f*open); // Too short to reach the deck from the rim, so it slides down and leans on the barrel.
            }
            flag.gameObject.SetActive(there && !deck);
            var away=At-eye;away.y=0;                        // The cloth keeps its broad side to whoever looks, and flaps.
            var lean=Quaternion.Euler(6*Mathf.Sin(Time.time*1.3f),0,8*Mathf.Sin(Time.time*1.7f+1));
            flag.SetPositionAndRotation(At,lean*Quaternion.Euler(0,(away.sqrMagnitude>.01f?Quaternion.LookRotation(away).eulerAngles.y:0)+22*Mathf.Sin(Time.time*5),0));
            flag.localScale=Vector3.one*Mathf.Lerp(1,Grown,(away.magnitude-20)/50);

            Contents(j,age,hull,turn);
            Rope(j,show,hull);
        }
        // The trophy on the head of whoever has the day's best catch. champion: them, or 0. show: the boat and crew as drawn.
        // me: this player when seen from inside, else 0. After the dancers, so it goes along with every move.
        public void ShowCup(ulong champion,Snapshot show,ulong me)
        {
            int at=-1;                                       // Their crew place.
            for(int i=0;i<6;i++)if(champion!=0 && show.At(i).Id==champion)at=i;
            if(at>=0)roof[Cup.Roof].gameObject.SetActive(false);
            bool worn=at>=0 && champion!=me && ship.sailors[at].gameObject.activeInHierarchy;
            cup.gameObject.SetActive(worn);
            if(!worn)return;
            var body=ship.sailors[at];
            float sway=Mathf.Min(1,show.At(at).Velocity.Length()/3); // It wobbles the more the faster they go.
            var tilt=Quaternion.Euler(3*sway*Mathf.Sin(Time.time*9),0,(2+5*sway)*Mathf.Sin(Time.time*5));
            cup.SetPositionAndRotation(body.TransformPoint(0,1.82f,0),body.rotation*tilt);
            cup.localScale=Vector3.one*.6f;
            ship.Figure(at)?.Crown(cup,tilt);                // The modelled crew are of three heights, and wear hats.
        }
        // The gnome off the roof. g, age: its last known state, and seconds since that arrived. then: the hull at that time.
        // show: the boat and crew as drawn. eye: the camera. me: this player when seen from inside, else 0.
        public void ShowGnome(Gnome g,float age,Frame then,Snapshot show,Ocean ocean,Transform eye,ulong me)
        {
            const float middle=.45f;                         // Height of its middle, metres.
            if(g.Out!=0)roof[GnomeToss.Roof].gameObject.SetActive(false);
            var watched=g.Out!=0?gnome:roof[GnomeToss.Roof]; // The one that stands somewhere.
            var hull=show.Hull;var b=g.Body;
            gnome.gameObject.SetActive(g.Out!=0);
            if(g.Out!=0 && b.Mode==ToteMode.Held)
            {
                for(int i=0;i<6;i++)
                {
                    if(show.At(i).Id!=b.Owner)continue;
                    if(b.Owner==me)                          // Like a baby across the arms, so it leaves the view clear. It looks up at them.
                    {
                        var ahead=Quaternion.Euler(0,eye.eulerAngles.y,0);var along=new Vector3(-.86f,.4f,0); // along: from its boots to its hat.
                        gnome.SetPositionAndRotation(eye.position+ahead*new Vector3(.3f,-.6f,.52f),ahead*Quaternion.LookRotation(Vector3.ProjectOnPlane(new Vector3(0,.5f,-1),along),along));
                    }
                    else
                    {
                        var body=ship.sailors[i];
                        gnome.SetPositionAndRotation(body.TransformPoint(0,.72f,.42f),body.rotation);
                        for(int side=0;side<2;side++)ship.Reach(i,side,body.TransformPoint(side*.44f-.22f,1.1f,.4f));
                    }
                }
                return;                                      // It looks where they look.
            }
            if(g.Out!=0 && b.Mode==ToteMode.Flight)
            {
                // Thrown on from the last message, against the deck, so the boat's own way does not matter. It turns head over heels.
                var speed=Quaternion.Inverse(then.Rotation.U())*(b.Velocity-then.At(b.Point)).U();
                var p=then.Local(b.Point).U()+speed*age+Vector3.down*(4.905f*age*age);
                p.y=Mathf.Max(p.y,middle*.5f);
                var spin=hull.Rotation.U()*Quaternion.LookRotation(new Vector3(speed.x,0,speed.z+.001f))*Quaternion.Euler(Time.time*600,0,0);
                gnome.SetPositionAndRotation(hull.World(new V(p.x,p.y,p.z)).U()-spin*Vector3.up*middle,spin);
                return;
            }
            // Standing on deck, on the roof or in the sea. It never moves while you look, but whenever you look back, it is looking at you.
            var to=watched.position+Vector3.up*middle-eye.position;
            if(Vector3.Dot(to.normalized,eye.forward)<.3f)
            {
                var way=Quaternion.Inverse(hull.Rotation.U())*-to;stare=Mathf.Atan2(way.x,way.z)*Mathf.Rad2Deg;
            }
            if(g.Out==0){watched.localRotation=Quaternion.Euler(0,stare,0);return;}
            if(b.Mode==ToteMode.Deck){gnome.localPosition=(b.Point-V.UnitY*Tote.HalfHeight).U();gnome.localRotation=Quaternion.Euler(0,stare,0);return;}
            gnome.SetPositionAndRotation(new Vector3(b.Point.X,ocean.DisplayHeight(b.Point)-.5f-.004f*g.Idle,b.Point.Z),Quaternion.Euler(8*Mathf.Sin(Time.time*2),hull.Heading+stare,0)); // Only the hat, going down.
        }
        void Contents(Junk j,float age,Frame hull,Quaternion turn)
        {
            bool open=j.Phase==JunkPhase.Opened;
            for(int i=0;i<8;i++)finds[i].gameObject.SetActive(open && i==(int)j.Prize);
            if(!open)return;
            var f=finds[(int)j.Prize];
            float rise=Mathf.Clamp01(age*3),left=SeaJunk.Show*Motor.Dt-age; // How far out it is, and seconds until it goes.
            var at=At+Vector3.up*(.75f*rise);
            var face=turn*Quaternion.Euler(0,j.Prize==JunkPrize.Seal?25*Mathf.Sin(Time.time*2):age*50,0);
            float grow=rise;
            if(j.Prize==JunkPrize.Glove){grow=1;at=At+Vector3.up*(.3f+.12f*Mathf.Sin(age*22)*Mathf.Exp(-age*2));face=turn;f.localScale=new Vector3(1,Mathf.Min(1,age*14),1);}
            else
            {
                if(j.Prize==JunkPrize.Seal && left<1.2f)     // It has had enough, and goes over the side.
                {
                    float t=1-Mathf.Clamp01(left/1.2f);
                    var over=hull.World(j.Rail+new V(j.Rail.X<0?-3:3,-1.5f,0)).U();
                    at=Vector3.Lerp(at,over,t)+Vector3.up*(4*t*(1-t)*1.5f);
                }
                else if(left<.4f && j.Prize!=JunkPrize.Smaller)grow=Mathf.Clamp01(left/.4f);
                f.localScale=Vector3.one*Mathf.Max(.01f,grow);
            }
            f.SetPositionAndRotation(at,face);
        }
        void Rope(Junk j,Snapshot show,Frame hull)
        {
            bool thrown=j.Phase==JunkPhase.Thrown,on=thrown || j.Phase==JunkPhase.Hooked;
            hook.gameObject.SetActive(on);
            foreach(var piece in rope)piece.gameObject.SetActive(on);
            if(!on)return;
            Vector3 start,end;                               // The crew's end of the rope, and the hook.
            if(thrown)
            {
                speed+=Vector3.down*(9.81f*Time.deltaTime);flight+=speed*Time.deltaTime;
                var s=show.Get(j.User);                      // Who threw it.
                start=s.Id!=0?s.World(hull).U()+Vector3.up*1.1f:flight;end=flight;
            }
            else{start=hull.World(j.Rail+V.UnitY*1.05f).U();end=At+Vector3.up*.6f;}
            float shiver=j.Diving!=0?.03f*Mathf.Sin(Time.time*70):0; // Metres the tight rope shakes in the middle.
            hook.SetPositionAndRotation(end,Quaternion.Euler(thrown?Time.time*500:20,0,0));
            end+=hook.up*.3f;                                // The rope is tied to the eye at the top of the hook.
            float sag=thrown?.5f:j.Diving!=0?.02f:.35f;      // Metres it hangs in the middle. A dive pulls it tight, which tells the crew to wait.
            var a=start;
            for(int k=0;k<Pieces;k++)
            {
                float u=(k+1f)/Pieces;                       // Share of the way to the hook.
                var b=Vector3.Lerp(start,end,u)+Vector3.down*(4*u*(1-u)*(sag+shiver));
                rope[k].SetPositionAndRotation((a+b)*.5f,a==b?Quaternion.identity:Quaternion.LookRotation(b-a));
                rope[k].localScale=new Vector3(.03f,.03f,(b-a).magnitude+.01f);
                a=b;
            }
        }
        public void Dispose()
        {
            if(root)Object.Destroy(root.gameObject);
            foreach(var p in paints)Object.Destroy(p);
        }
    }
}
