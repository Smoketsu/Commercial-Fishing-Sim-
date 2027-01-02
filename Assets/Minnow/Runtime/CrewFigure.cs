using System.Collections.Generic;
using UnityEngine;
using Palm=Minnow.SeaMotion.Palm;

namespace Minnow
{
    // What a face shows. Cosmetic only.
    public enum Mood : byte { Calm, Grin, Glance, Alarm, Strain, Sheepish }

    /// <summary>
    /// A modelled crew member, dressed from the wardrobe. The box crew member stays underneath, unseen, and keeps taking every pose the game
    /// gives it. After each frame's posing this reads the boxes and bends real joints to match, so nothing that
    /// moves the crew has to know about the skeleton. Tools/Crew makes the model.
    /// </summary>
    [DefaultExecutionOrder(10000)]                               // After every LateUpdate that poses the boxes.
    public sealed class CrewFigure : MonoBehaviour
    {
        CrewCloset closet;int[] worn;                            // Models and paints, and the item worn in each slot.
        bool brim;                                               // Wearing a hat that sits low in front. Eyebrows that rise or tilt would come through it.
        GameObject ice,grips;                                    // Icicles, and the cuffs that show handling gloves are on. Bare hands have none.
        readonly Dictionary<string,Material> paints=new Dictionary<string,Material>(); // This figure's own copies by texture set, so each can be tinted and wetted.
        readonly Dictionary<string,Color> tints=new Dictionary<string,Color>();        // Colour each of those is when dry.
        readonly Transform[] boots=new Transform[2],shoulders=new Transform[2]; // Boxes to follow, left then right.
        /// <summary>How high this body's shoulders are when it stands, in the box crew member's metres.</summary>
        public float Shoulder {get;private set;}
        /// <summary>How far down it is drawn in a crouch, 0 to 1. Changes over a sixth of a second.</summary>
        public float Crouch=>crouch;
        float size;                                              // Drawn size against the model file.

        const float FinTilt=.3f;                                 // Share of a boot's tilt that a flipper takes. More and the leg folds to keep its tip out of the deck.
        const float BoxEye=1.536f;                               // Eye height of the box crew, metres.
        const float Sleeve=.56f;                                 // Length of a box sleeve, shoulder to glove, metres.
        const float Stretch=1.4f;                                // Longest an arm is drawn to reach a grip, as the box sleeves do.
        static readonly string[] Sides={".L",".R"};
        static readonly string[] Digits={"index","middle","ring","pinky"};
        static readonly Vector3 BootRest=new Vector3(.125f,.135f,.035f); // Where a standing box boot is, right side.

        sealed class Limb
        {
            public Transform Upper,Lower,End;                    // Arm, forearm, hand or thigh, shin, foot.
            public float UpperLength,LowerLength;                // Metres in the model's own size.
            public Vector3 Rest;                                 // Where End is in the rest pose.
            public Quaternion Turn;                              // End's rotation in the rest pose, in the model's own frame.
        }
        readonly Limb[] arms=new Limb[2],legs=new Limb[2];
        readonly Transform[,,] fingers=new Transform[2,4,3];     // Side, finger, joint.
        readonly Transform[,] thumbs=new Transform[2,3];
        readonly Transform[] brows=new Transform[2],lips=new Transform[2],eyes=new Transform[2],lids=new Transform[2];
        readonly Vector3[] along=new Vector3[2],palm=new Vector3[2]; // Rest direction of each hand, and out of its palm.
        Transform[] bones;
        Vector3[] places;Quaternion[] turns;                     // Rest pose of every bone, against its parent.
        Transform hips,spine,chest,head,jaw;
        Transform whiskers,mane;                                 // The part of a beard below the chin, and what hangs behind: long hair, a rain hat's brim.
        CrewWardrobe.Shape shape;                                // This body's measurements.
        float down;                                              // How far the eyes roll down to make up for the head, degrees.
        float nod;                                               // How far the head tips down against the chest, degrees. Below 0 it tips up.
        Quaternion headTurn;                                     // The head's rotation in the rest pose.

        float tall=1,crouch,pitch,wet,shownWet=-1,blinkAt;       // Size, 0 to 1 squat, look down in degrees, 0 to 1 soaked.
        float[] grip=new float[2];                               // 0 is a resting hand, 1 a closed one.
        bool stroke;                                             // Hands are given by the swim or ladder motion this frame.
        readonly Palm[] strokes=new Palm[2];
        Vector3 strokeEye;Quaternion strokeBasis;                // Frame those hands are in.
        Mood mood;
        Face face=Faces[0];
        public bool Waving;                                      // The right arm waves hello instead of following its box.
        HandSign playSign;                                       // Shape of the right hand in rock paper scissors, for one frame. None otherwise.
        Vector3 playReach,playWay,playPalm;                      // Where that hand is from the shoulder in arm lengths, along its fingers, and out of its palm.
        Vector3 taken;                                           // What one hand holds in a crouch, in the world.
        int taker;                                               // That hand, 0 left or 1 right.
        float taking;                                            // How far that hand has gone there, 0 to 1, for one frame. 0 otherwise.
        readonly bool[] holding=new bool[2];                     // Hands closed round a bar this frame, left then right.
        readonly bool[] flat=new bool[2];                        // Those hands lie open against a side instead, left then right.
        readonly Vector3[] bar=new Vector3[2],wrap=new Vector3[2],thumbway=new Vector3[2]; // Middle of what each of them holds, then the ways its fingers and its thumb point. All in the world.
        bool fins;                                               // Wears flippers, which are too long to roll over the toe as a boot does.
        bool ready;                                              // The right hand on the wheel may let go of it to hold a can.
        bool steering;                                           // A hand is on the wheel, for one frame.
        CrewMotion.State going;                                  // How they walk and stand, for one frame.
        Vector2 lean;                                            // How far they lean against the deck, degrees: X forward, Y to the left. It follows the deck a moment late.
        float look;                                              // How far the face is turned to the right, degrees.
        /// <summary>Leg length against the Fisherman's as drawn, for the length of their strides.</summary>
        public float Legs {get;private set;}
        /// <summary>How far each standing boot is from the middle of the body as drawn, metres.</summary>
        public float Apart {get;private set;}
        bool drinking;                                           // The right hand holds a can, for one frame.
        Vector3 canWrist,canWay,canPalm;                         // Where that wrist is, along its fingers, and out of its palm, all in the world.
        Transform crown;                                         // What stands on the head for one frame, or null.
        Quaternion crownTilt;                                    // How it leans there.
        Vector3 crownAt;                                         // The top of the head or the hat, in the head bone's own frame.
        // How high each hat reaches above the middle of the head where something can stand on it, metres. Measured on Heads.fbx.
        // The bobble of the beanie sinks into it a little. Without a hat it is .21.
        static readonly (string hat,float top)[] Tops={("hat_beanie",.39f),("hat_captain",.3f),("hat_duck",.44f),("hat_goggles",.27f),("hat_mackerel",.33f),("hat_souwester",.34f)};
        bool frozen;                                             // Freezing spray has caked on.
        float squat=1;                                           // How deep this body crouches: its hip height against .8 metre, and less for short legs, which would fold their knees above the hips.

        struct Face
        {
            public Vector2 Brow,Tilt,Lid,Gaze,Lip;               // Brow rise and lip rise in metres, left then right. Rest in degrees.
            public float Jaw;                                    // How far the mouth opens, degrees.
            public Face(Vector2 brow,Vector2 tilt,Vector2 lid,Vector2 gaze,float jaw,Vector2 lip)
            {Brow=brow;Tilt=tilt;Lid=lid;Gaze=gaze;Jaw=jaw;Lip=lip;}
            public static Face Mix(Face a,Face b,float t)=>new Face(Vector2.Lerp(a.Brow,b.Brow,t),Vector2.Lerp(a.Tilt,b.Tilt,t),
                Vector2.Lerp(a.Lid,b.Lid,t),Vector2.Lerp(a.Gaze,b.Gaze,t),Mathf.Lerp(a.Jaw,b.Jaw,t),Vector2.Lerp(a.Lip,b.Lip,t));
        }
        // In the order of Mood. Lids: 0 is wide open. Tilt: + is angry.
        static readonly Face[] Faces=
        {
            new Face(default,default,new Vector2(14,4),default,0,default),
            new Face(new Vector2(.012f,.003f),new Vector2(6,14),new Vector2(14,12),default,19,new Vector2(.026f,.024f)),
            new Face(new Vector2(.016f,-.004f),new Vector2(-4,16),new Vector2(24,12),new Vector2(32,0),9,new Vector2(.026f,.002f)),
            new Face(new Vector2(.014f,.014f),new Vector2(-16,-16),default,default,26,new Vector2(-.006f,-.006f)),
            new Face(new Vector2(-.008f,-.008f),new Vector2(24,24),new Vector2(34,28),new Vector2(0,-5),6,new Vector2(-.01f,-.01f)),
            new Face(new Vector2(.016f,.016f),new Vector2(-20,-20),new Vector2(16,4),new Vector2(20,-14),3,new Vector2(.012f,.01f)),
        };

        /// <summary>
        /// Puts a figure on a box crew member. sailor: the box crew member. closet: every model and paint.
        /// worn: item index for each wardrobe slot. To change clothes, Remove the figure and dress again.
        /// </summary>
        public static CrewFigure Dress(Transform sailor,CrewCloset closet,int[] worn)
        {
            var body=closet.Clothes.Shapes[worn[closet.Clothes.Find("body")]]; // Which of the three bodies.
            var figure=Instantiate(System.Array.Find(closet.bodies,m=>m.name==body.Key),sailor,false).AddComponent<CrewFigure>();
            figure.name=body.Key;
            figure.closet=closet;figure.worn=worn;
            figure.brim=closet.Clothes.Wears(worn,"hat_souwester") || closet.Clothes.Wears(worn,"hat_captain") || closet.Clothes.Wears(worn,"hat_goggles");
            figure.fins=closet.Clothes.Wears(worn,"outfit_lifevest");
            figure.shape=body;figure.Fit(sailor,body);
            return figure;
        }
        void Fit(Transform sailor,CrewWardrobe.Shape body)
        {
            var clothes=closet.Clothes;
            transform.localPosition=Vector3.zero;transform.localRotation=Quaternion.identity;
            // The shared head parts are placed in the model's own frame first, then handed to the neck to carry.
            var face=Instantiate(closet.heads,transform,false).transform;
            face.name="Face";face.localPosition=body.Face;face.localRotation=Quaternion.identity;face.localScale=body.Stretch;
            foreach(var b in GetComponentsInChildren<Transform>(true))if(b.name=="head"){face.SetParent(b,true);break;}
            // shortcut: each worn piece is its own skinned mesh, about sixteen a figure. Merge them if six crew cost too much.
            foreach(var piece in GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                var part=piece.name.Split('~');                  // The piece, such as hat_duck, and the texture set it is painted in.
                bool state=part[0].StartsWith("state_");         // Shown and hidden during play.
                if(part[0]=="state_ice")ice=piece.gameObject;
                if(part[0]=="state_grips")grips=piece.gameObject;
                piece.gameObject.SetActive(!state && clothes.Wears(worn,part[0]));
                if(!state && !piece.gameObject.activeSelf){Destroy(piece.gameObject);continue;}
                piece.sharedMaterial=Paint(part[1]);
                // Arms reach well past the resting shape, so keep the bounds wide enough to hold them.
                piece.localBounds=new Bounds(piece.localBounds.center,piece.localBounds.size+Vector3.one*1.2f);
            }
            foreach(Transform child in sailor)
            {
                if(child.name=="Boot")boots[boots[0] ? 1:0]=child; // The left one comes first. In a diagonal stride both can be on one side.
                if(child.name=="Left shoulder")shoulders[0]=child;
                if(child.name=="Right shoulder")shoulders[1]=child;
            }
            bones=System.Array.FindAll(GetComponentsInChildren<Transform>(true),b=>b!=transform && !b.GetComponent<Renderer>());
            places=new Vector3[bones.Length];turns=new Quaternion[bones.Length];
            for(int i=0;i<bones.Length;i++){places[i]=bones[i].localPosition;turns[i]=bones[i].localRotation;}
            hips=Bone("hips");spine=Bone("spine");chest=Bone("chest");head=Bone("head");jaw=Bone("jaw");whiskers=Bone("whiskers");mane=Bone("mane");
            headTurn=Quaternion.Inverse(transform.rotation)*head.rotation;
            float top=.21f;                                      // Of this one, metres above the middle of the head.
            foreach(var t in Tops)if(clothes.Wears(worn,t.hat))top=t.top;
            crownAt=head.InverseTransformPoint(transform.TransformPoint(body.Face+Vector3.Scale(body.Stretch,new Vector3(0,top,0))));
            for(int s=0;s<2;s++)
            {
                arms[s]=Make("arm","forearm","hand",s);legs[s]=Make("thigh","shin","foot",s);
                for(int f=0;f<4;f++)for(int j=0;j<3;j++)fingers[s,f,j]=Bone(Digits[f]+(j+1)+Sides[s]);
                for(int j=0;j<3;j++)thumbs[s,j]=Bone("thumb"+(j+1)+Sides[s]);
                brows[s]=Bone("brow"+Sides[s]);lips[s]=Bone("lip"+Sides[s]);eyes[s]=Bone("eye"+Sides[s]);
                lids[s]=Bone("lidU"+Sides[s]);
                // The middle finger continues the forearm. Index to pinky runs across the hand.
                along[s]=(Local(fingers[s,1,0])-Local(arms[s].End)).normalized;
                palm[s]=Vector3.Cross(along[s],Local(fingers[s,0,0])-Local(fingers[s,3,0])).normalized;
                if(palm[s].x*(s==0 ? 1:-1)<0)palm[s]=-palm[s];   // Resting palms face the thighs.
            }
            squat=Local(hips).y/.8f*(Local(hips).y<.8f ? .7f:1);
            // Halfway to the box crew's eye height: near enough to talk to, and still a short one and a tall one.
            size=Mathf.Sqrt(BoxEye/Local(eyes[0]).y);
            Shoulder=Local(arms[0].Upper).y*size;
            Legs=Mathf.Clamp((legs[0].UpperLength+legs[0].LowerLength)*size/.457f,.7f,1.3f); // .457: the Fisherman's, metres.
            Apart=Mathf.Abs(legs[1].Rest.x)*size;
            blinkAt=Time.time+2+sailor.GetSiblingIndex()*.7f;    // The crew do not blink together.
        }
        /// <summary>Takes the figure away. Destroying it is not enough: Unity never calls OnDestroy on one that was never shown.</summary>
        public void Remove(){Release();Destroy(gameObject);}
        /// <summary>Frees this figure's own paints. Safe to call twice.</summary>
        public void Release(){foreach(var paint in paints.Values)Destroy(paint);paints.Clear();}
        void OnDestroy()=>Release();
        // This figure's own copy of the paint called set, tinted where the player picks the colour.
        Material Paint(string set)
        {
            if(paints.TryGetValue(set,out var paint))return paint;
            var clothes=closet.Clothes;
            paint=new Material(System.Array.Find(closet.paints,m=>m.name==set));
            var tint=paint.GetColor("_BaseColor");
            if(set=="Skin")ColorUtility.TryParseHtmlString("#"+clothes.Skins[worn[clothes.Find("skin")]],out tint);
            if(set=="Hair")ColorUtility.TryParseHtmlString("#"+clothes.Dyes[worn[clothes.Find("dye")]],out tint);
            tints[set]=tint;paint.SetColor("_BaseColor",tint);
            return paints[set]=paint;
        }
        Transform Bone(string name)
        {
            foreach(var b in bones)if(b.name==name)return b;
            throw new MissingReferenceException("Crew model has no bone "+name);
        }
        Vector3 Local(Transform b)=>transform.InverseTransformPoint(b.position);
        Limb Make(string a,string b,string c,int side)
        {
            var l=new Limb{Upper=Bone(a+Sides[side]),Lower=Bone(b+Sides[side]),End=Bone(c+Sides[side])};
            l.Rest=Local(l.End);l.Turn=Quaternion.Inverse(transform.rotation)*l.End.rotation;
            l.UpperLength=Vector3.Distance(Local(l.Upper),Local(l.Lower));
            l.LowerLength=Vector3.Distance(Local(l.Lower),l.Rest);
            return l;
        }

        // s: this crew member as displayed. busy: hands are on a rod, a fish or the tote.
        public void Feel(Sailor s,bool busy)
        {
            pitch=s.Pitch;
            if(grips && grips.activeSelf!=(s.Gloves!=0))grips.SetActive(s.Gloves!=0);
            bool falling=s.Mode==Mode.Ski && Ski.Down(s) || s.Mode==Mode.Down || s.Mode==Mode.Stagger || s.Mode==Mode.Held || ((s.Mode==Mode.Air || s.Mode==Mode.Ashore) && s.Thrown!=0);
            if(falling)mood=Mood.Alarm;
            else if(s.ShoveCooldown>19 || s.Mode==Mode.Ski)mood=Mood.Grin;
            else if(s.Holding || s.Braced!=0 || s.Mode==Mode.Swim || s.Mode==Mode.Climbing || s.Mode==Mode.InPot)mood=Mood.Strain;
            else if(mood==Mood.Alarm || mood==Mood.Sheepish && face.Jaw>3.5f)mood=Mood.Sheepish; // Back on their feet.
            else if(busy)mood=Mood.Strain;
            // Now and then a look to the side, at a different moment for each of them.
            else mood=Mathf.Repeat(Time.time+blinkAt*5,17)<1.4f ? Mood.Glance:Mood.Calm;
        }
        // A big smile instead of the mood that Feel chose. Lasts until the next Feel.
        public void Smile()=>mood=Mood.Grin;
        // eye, basis: frame of the palms. hands: the pair the swim or ladder motion just worked out. Lasts one frame.
        public void Stroke(Vector3 eye,Quaternion basis,Oilskins hands)
        {
            stroke=true;strokeEye=eye;strokeBasis=basis;strokes[0]=hands.Left;strokes[1]=hands.Right;
        }
        // Puts prop, such as a cigarette, in the right corner of the mouth, pointing ahead. From then on it follows the head.
        public void Bite(Transform prop)
        {
            if(prop.parent==lips[1])return;
            prop.SetParent(lips[1],false);
            var size=lips[1].lossyScale;                         // The model's own scale, taken out so the prop keeps its size.
            prop.localScale=new Vector3(1/size.x,1/size.y,1/size.z);
            prop.SetPositionAndRotation(lips[1].position,head.rotation*Quaternion.Inverse(headTurn));
        }
        // Stands prop, such as the trophy, on the head or the hat. It goes along with every nod. tilt: how it leans there. Lasts one frame.
        public void Crown(Transform prop,Quaternion tilt){crown=prop;crownTilt=tilt;}
        // The right arm plays rock paper scissors, or slaps. The arguments are those of SlapMotion.Arm. Lasts one frame.
        public void Play(HandSign shape,Vector3 reach,Vector3 way,Vector3 palm,bool grin)
        {
            playSign=shape;playReach=reach;playWay=way;playPalm=palm;
            if(grin)mood=Mood.Grin;
        }
        // One hand goes down to something low, such as the hook in the strainer. point: its handle, in the world.
        // amount: how far the hand has gone there, 0 to 1. side: 0 left, 1 right. Lasts one frame.
        public void Take(Vector3 point,float amount,int side){taken=point;taking=amount;taker=side;}
        // Closes a hand round a bar, such as a rod or a crank's knob, so that the bar runs through the fist. side: 0 left, 1 right.
        // point: the middle of the grip. fingers: the way they reach across the bar. thumb: along the bar, on the thumb's side. All in the world. Lasts one frame.
        public void Grasp(int side,Vector3 point,Vector3 fingers,Vector3 thumb){holding[side]=true;flat[side]=false;bar[side]=point;wrap[side]=fingers;thumbway[side]=thumb;ready&=side==0;}
        // Lays an open hand flat against something, such as the side of a crate. point: where the palm touches it. fingers: the way they point.
        // thumb: the way the thumb points. The palm faces the middle of the body. All in the world. side: 0 left, 1 right. Lasts one frame.
        public void Press(int side,Vector3 point,Vector3 fingers,Vector3 thumb){Grasp(side,point,fingers,thumb);flat[side]=true;}
        // As Grasp, but round the wheel, which the right hand leaves for a can.
        public void Steer(int side,Vector3 point,Vector3 fingers,Vector3 thumb){Grasp(side,point,fingers,thumb);ready|=side==1;steering=true;}
        // How they walk, balance and look around. Without it the body only breathes. Lasts one frame.
        public void Move(in CrewMotion.State state)=>going=state;
        public bool Busy=>playSign!=HandSign.None || taking>0 && taker==1 || holding[1] && !ready; // The right hand has something else to do this frame.
        // The right hand holds can, low on its side so that the label shows, and drinks from it.
        // sip: 0 between sips, 1 with its lid at the mouth. Lasts one frame.
        public void Drink(Transform can,float sip)
        {
            const float Big=1.5f;                                // Drawn this much larger than life, because these gloves are too.
            var turn=transform.rotation*Quaternion.Euler(-65*sip,0,0); // Tips the lid toward the face.
            Vector3 up=turn*Vector3.up,mouth=(lips[0].position+lips[1].position)*.5f; // up: from the can's middle to its lid.
            var drunk=mouth-up*(.075f*Big)+transform.rotation*new Vector3(0,-.01f,.035f); // Middle of the can with its lid at the lips.
            float chin=transform.parent.InverseTransformPoint(mouth).y-.21f; // Height between sips on a short body, so that it isn't beside the face.
            var rest=transform.parent.TransformPoint(.21f,Mathf.Min(1.12f,chin),.36f); // Where it is between sips.
            can.localScale=Vector3.one*Big;
            can.SetPositionAndRotation(Vector3.Lerp(rest,drunk,sip),turn);
            drinking=true;
            canWay=turn*new Vector3(-.25f,0,1).normalized;canPalm=turn*new Vector3(-1,0,-.25f).normalized;
            canWrist=can.position-up*.075f-canWay*.09f-canPalm*.075f; // Below its middle, behind it and to its right, metres.
        }
        // amount: 0 dry, 1 just out of the water.
        public void Wet(float amount)=>wet=amount;
        // Icicles and a cold look for freezing spray.
        public void Freeze(bool on)
        {
            if(ice.activeSelf==on)return;
            ice.SetActive(on);frozen=on;shownWet=-1;
        }

        void LateUpdate()
        {
            float height=transform.parent.localScale.y;          // The boxes squash to crouch. A skeleton bends instead.
            bool low=height<.8f;
            if(!low)tall=height;
            crouch=Mathf.MoveTowards(crouch,low ? 1:0,Time.deltaTime*6);
            transform.localScale=new Vector3(tall,tall/height,tall)*size;
            for(int i=0;i<bones.Length;i++){bones[i].localPosition=places[i];bones[i].localRotation=turns[i];}

            var upright=Vector2.zero;                            // The lean that would stand them straight up.
            if(going.Balance)
            {
                var sky=transform.parent.InverseTransformDirection(Vector3.up); // Up, as the body sees it.
                upright=Vector2.ClampMagnitude(new Vector2(Mathf.Atan2(sky.z,sky.y),Mathf.Atan2(-sky.x,sky.y))*Mathf.Rad2Deg,CrewMotion.MostLean);
            }
            lean=Vector2.Lerp(lean,upright,1-Mathf.Exp(-Time.deltaTime*7));
            float clock=Time.time+7*transform.parent.GetSiblingIndex(); // Seconds, different for each of them.
            // Hands at work keep the eyes on the work, except at the wheel. A box arm is only ever resized to reach something.
            bool working=!steering && (holding[0] || holding[1] || taking>0 || shoulders[0].localScale.y!=1 || shoulders[1].localScale.y!=1);
            look=Mathf.Lerp(look,(working ? 0:going.Glance)*CrewMotion.Look(clock),1-Mathf.Exp(-Time.deltaTime*8));
            var bend=CrewMotion.Body(going,lean.x,lean.y,look,clock,crouch,Legs*.457f/(.443f*size)); // Legs in the model file's size.
            hips.position+=transform.TransformVector(new Vector3(0,(-.40f*crouch-.012f)*squat-going.Drop/(tall*size),-.05f*crouch)+bend.Hip.U());
            Turn(hips,bend.Hips.U());
            float breath=Mathf.Sin(Time.time*1.7f+blinkAt);
            // Extra bend of the back for a grip near the deck, degrees. None from half a metre up.
            float stoop=25*taking*Mathf.InverseLerp(.5f,.15f,Vector3.Dot(taken-transform.position,transform.up));
            Turn(spine,new Vector3(16*crouch+.5f*stoop,0,0)+bend.Back.U()); // Any further and the clothes fold into themselves.
            Turn(chest,new Vector3(10*crouch+.5f*stoop+breath,0,0)+bend.Chest.U());
            // Less down than up, and a little forward with it, or the chin goes into the collar. A body with little neck keeps its
            // head level, and throws it back to open its mouth, but not so far that long hair goes into the back. The eyes do the rest.
            face=Face.Mix(face,Faces[(int)mood],1-Mathf.Exp(-Time.deltaTime*11));
            float asked=Mathf.Clamp(pitch,-40,45)*(pitch>0 ? .5f:.7f)-22*crouch-.5f*stoop+bend.Head.X; // Tip of the head with room to spare, degrees.
            nod=shape.Beard>0 ? Mathf.Clamp(asked,-46,-.9f*face.Jaw-8*crouch):asked;
            down=Mathf.Clamp(Mathf.Clamp(pitch,0,45)*.35f+(asked-nod)*.6f,0,28);
            Turn(head,new Vector3(nod,bend.Head.Y,bend.Head.Z));
            head.position+=transform.TransformVector(Vector3.forward*(.001f*Mathf.Max(0,nod)));
            if(crown)crown.SetPositionAndRotation(head.TransformPoint(crownAt),head.rotation*Quaternion.Inverse(headTurn)*crownTilt);
            crown=null;
            for(int side=0;side<2;side++){Leg(side);Arm(side);}
            Expression();
            Soak();
            going=default;ready=steering=false;
            stroke=drinking=false;playSign=HandSign.None;taking=0;holding[0]=holding[1]=flat[0]=flat[1]=false;
        }

        // axis: in the model's own frame, x right and z forward. angle: degrees.
        void Turn(Transform bone,Vector3 axis,float angle)
            =>bone.rotation=Quaternion.AngleAxis(angle,transform.TransformDirection(axis))*bone.rotation;
        // Tips it forward, then to the left, then turns it to the right. angles: degrees about the model's own X, Z and Y.
        void Turn(Transform bone,Vector3 angles){Turn(bone,Vector3.right,angles.x);Turn(bone,Vector3.forward,angles.z);Turn(bone,Vector3.up,angles.y);}
        // Points bone so that its child tip lands on the line to target. Both in the model's own frame.
        void Aim(Transform bone,Transform tip,Vector3 target)
        {
            var now=tip.position-bone.position;
            var want=transform.TransformPoint(target)-bone.position;
            bone.rotation=Quaternion.FromToRotation(now,want)*bone.rotation;
        }
        // Returns where the limb ended, which is nearer than target when that is out of reach.
        // extra: how far past End the target is held, metres. give: how many times its length the limb may stretch.
        Vector3 Reach(Limb l,Vector3 target,Vector3 bend,float extra=0,float give=1)
        {
            float need=Mathf.Clamp(Vector3.Distance(Local(l.Upper),target)/(l.UpperLength+l.LowerLength+extra),1,give);
            l.Lower.localPosition*=need;l.End.localPosition*=need;
            var end=target.N();
            var joint=CrewLimb.Joint(Local(l.Upper).N(),ref end,l.UpperLength*need,l.LowerLength*need+extra,bend.N());
            Aim(l.Upper,l.Lower,joint.U());
            Aim(l.Lower,l.End,end.U());
            return end.U();
        }

        void Leg(int side)
        {
            float sign=side==0 ? -1:1;
            var boot=boots[side];                                // Its walk, swim and ladder steps are in its place and tilt.
            var rest=new Vector3(BootRest.x*sign,BootRest.y,BootRest.z);
            var tilt=boot.localRotation;
            var ankle=(boot.localPosition-rest)/(tall*size);     // From its resting place.
            var knee=new Vector3(sign*.25f,0,1);                 // The way the knee bends.
            if(going.Balance)
            {
                // It rolls over its toe or its heel, which stays put on the deck.
                var turn=boot.localEulerAngles;                  // X its toe down, Y turned to the right, degrees.
                float down=Mathf.DeltaAngle(0,turn.x)*(fins ? FinTilt:1);
                tilt=Quaternion.Euler(down,turn.y,0);
                knee=Quaternion.Euler(0,.75f*Mathf.DeltaAngle(0,turn.y),0)*knee; // Most of the way to where the boot points.
                ankle=CrewMotion.Ankle(ankle.N(),down,turn.y,fins).U();
            }
            Reach(legs[side],legs[side].Rest+ankle,knee);
            var foot=legs[side].End;
            // The shin tilted the foot. Put it back to the deck's angle, then add the boot's own.
            foot.rotation=transform.rotation*tilt*legs[side].Turn;
        }
        void Arm(int side)
        {
            float sign=side==0 ? -1:1;
            var limb=arms[side];
            var box=shoulders[side];
            Vector3 way,face;                                    // Along the fingers and out of the palm, in the model's own frame.
            float curl;
            bool open=false;                                     // The hand lies flat against something.
            if(drinking && side==1)
            {
                limb.Upper.position+=transform.TransformVector(new Vector3(.02f,0,.05f)); // The shoulder rolls forward, as below.
                Reach(limb,transform.InverseTransformPoint(canWrist),new Vector3(.75f,-.45f,-.6f),0,Stretch);
                way=transform.InverseTransformDirection(canWay);face=transform.InverseTransformDirection(canPalm);
                curl=grip[side]=.6f;                             // Fingers round the can, not a fist.
            }
            else if(stroke)
            {
                var hand=strokes[side];
                var wrist=transform.InverseTransformPoint(strokeEye+strokeBasis*hand.Wrist.U());
                Reach(limb,wrist,new Vector3(sign*.7f,-.3f,-.5f),0,Stretch);
                way=transform.InverseTransformDirection(strokeBasis*hand.Forward.U());
                face=-transform.InverseTransformDirection(strokeBasis*hand.Up.U());
                curl=hand.Curl;grip[side]=curl;
            }
            else if(playSign!=HandSign.None && side==1)
            {
                Reach(limb,Local(limb.Upper)+playReach*(limb.UpperLength+limb.LowerLength),new Vector3(.8f,-.5f,-.3f));
                way=playWay;face=playPalm;
                curl=grip[side]=playSign==HandSign.Paper ? 0:1;
            }
            else if(taking>0 && side==taker)
            {
                var hold=Vector3.Lerp(Local(limb.End),transform.InverseTransformPoint(taken),taking);
                way=((hold-Local(limb.Upper)).normalized+.8f*Vector3.down).normalized; // The fingers point down more than the arm does.
                face=Vector3.back;
                Reach(limb,hold-way*.09f,new Vector3(.7f*sign,-.3f,-.5f),0,Stretch); // .09: wrist to the middle of the palm.
                curl=grip[side]=taking;
            }
            else if(holding[side])
            {
                var pole=transform.InverseTransformDirection(thumbway[side]).normalized; // Along the bar.
                way=Vector3.ProjectOnPlane(transform.InverseTransformDirection(wrap[side]),pole).normalized;
                face=Vector3.Cross(way,pole)*sign;
                limb.Upper.position+=transform.TransformVector(new Vector3(sign*.02f,0,.05f)); // The shoulder rolls forward, as below.
                open=flat[side];
                // From the wrist to the middle of the closed fist: .115 along the hand and .062 out of the palm, metres. Measured on the glove.
                // To the middle of the open palm: .09 and .052.
                Reach(limb,transform.InverseTransformPoint(bar[side])-way*(open ? .09f:.115f)-face*(open ? .052f:.062f),new Vector3(sign*.75f,-.45f,-.6f),0,Stretch);
                curl=grip[side]=open ? 0:1;
            }
            else if(Waving && side==1)
            {
                var shoulder=Local(limb.Upper);
                float length=limb.UpperLength+limb.LowerLength;  // Of the whole arm, metres.
                float swing=Mathf.Sin(Time.time*7)*.14f*length;  // Metres the hand travels either way. Short arms swing less, or they reach the hair.
                Reach(limb,shoulder+new Vector3(.64f*length+swing,.58f*length,.18f*length),new Vector3(1,-.6f,0)); // Wide of the head, clear of long hair.
                way=new Vector3(swing*2,1,0).normalized;face=Vector3.forward;
                curl=grip[side]=0;                               // Open hand, palm to whoever is watching.
            }
            else
            {
                // The box sleeve ends in its glove. Raised past a walking swing, it is holding something.
                // Only a sleeve aimed at a grip is ever resized, so that counts as holding at any angle.
                float raised=box.localScale.y!=1 ? 1:Mathf.InverseLerp(26,52,Quaternion.Angle(box.localRotation,Quaternion.identity));
                grip[side]=Mathf.MoveTowards(grip[side],raised,Time.deltaTime*7);
                curl=grip[side];
                var glove=transform.InverseTransformPoint(box.TransformPoint(0,-Sleeve,0));
                // A resting arm hangs where this body's own shoulder and belly put it, and only takes the box's swing.
                var shoulder=Local(limb.Upper);
                var hang=Vector3.Lerp(limb.Rest,shoulder+Vector3.down*(limb.UpperLength+limb.LowerLength),.25f);
                var still=transform.InverseTransformPoint(box.parent.TransformPoint(box.localPosition+Vector3.down*Sleeve));
                var rest=hang+glove-still;
                // The arm goes along when the body leans against the deck.
                var pivot=Local(hips);
                rest=pivot+Quaternion.AngleAxis(.77f*lean.y,Vector3.forward)*Quaternion.AngleAxis(.77f*lean.x,Vector3.right)*(rest-pivot);
                float swing=going.Swing ? going.Weight*(1-raised):0; // How much of the walking swing shows.
                if(swing>0)
                {
                    var hand=CrewMotion.Arm(side==0 ? -1:1,going.Phase).U();hand.x*=sign;
                    rest=Vector3.Lerp(rest,shoulder+hand*(limb.UpperLength+limb.LowerLength),swing*Mathf.Lerp(.35f,1,Mathf.Abs(going.Ahead)));
                    curl=Mathf.Max(curl,.75f*swing);             // Loose fists.
                }
                rest.y=Mathf.Max(rest.y,.29f);                   // Clear of the deck in a crouch: a glove hangs .27 metre below the wrist.
                glove=Vector3.Lerp(rest,glove,raised);
                limb.Upper.position+=transform.TransformVector(new Vector3(sign*.02f,0,.05f)*raised); // The shoulder rolls forward to reach, so the arm clears the chest.
                const float Middle=.09f;                         // Wrist to the middle of the palm.
                Reach(limb,glove,new Vector3(sign*.75f,-.45f*raised,-.6f),Middle*raised,Stretch);
                way=(Local(limb.End)-Local(limb.Lower)).normalized;
                face=Vector3.Slerp(new Vector3(-sign,0,.1f),new Vector3(-sign*.45f,-.9f,0),raised);
            }
            face=Vector3.ProjectOnPlane(face,way).normalized;
            limb.End.rotation=transform.rotation*Quaternion.LookRotation(way,face)*
                Quaternion.Inverse(Quaternion.LookRotation(along[side],palm[side]))*limb.Turn;

            var hinge=Vector3.Cross(way,face);
            for(int f=0;f<4;f++)
            {
                bool blade=side==1 && playSign==HandSign.Scissors && f<2; // Index and middle finger stay out for scissors.
                // These gloves are modelled with the fingers spread. They come together in a grip, or the little finger hangs off a wheel like a thumb.
                var reach=Vector3.ProjectOnPlane(Local(fingers[side,f,1])-Local(fingers[side,f,0]),face); // Along this finger, flat with the palm.
                if(!blade)Turn(fingers[side,f,0],face,Vector3.SignedAngle(reach,way,face)*(open ? 1:curl));
                for(int j=0;j<3;j++)
                    Turn(fingers[side,f,j],hinge,blade ? 2:(open ? 7:Mathf.Lerp(14+3*f,66,curl))*(j==2 ? .7f:1)); // 7: more, and the fingertips go into the crate.
                if(blade)Turn(fingers[side,f,0],face,f==0 ? 12:-12); // Spread them.
            }
            var thumb=Vector3.Cross(Local(thumbs[side,1])-Local(thumbs[side,0]),face).normalized;
            Turn(thumbs[side,0],thumb,open ? -10:Mathf.Lerp(8,50,curl)); // -10: any less, and its tip comes out inside the tote.
        }

        void Expression()
        {
            float shut=0;                                        // 1 with the eyes closed.
            if(Time.time>blinkAt)
            {
                shut=1-Mathf.Abs(Time.time-blinkAt-.08f)/.08f;
                if(shut<0){shut=0;blinkAt=Time.time+2.3f+Mathf.Repeat(blinkAt*7.31f,3.4f);}
            }
            var turned=Quaternion.Inverse(transform.rotation)*head.rotation*Quaternion.Inverse(headTurn); // How far the head has turned from rest.
            Vector3 axis=turned*Vector3.right,ahead=turned*Vector3.forward;
            var up=Vector3.Cross(ahead,axis);
            var lift=transform.TransformVector(up);
            var back=-transform.TransformVector(ahead);
            Turn(jaw,axis,face.Jaw*.6f);                         // These mouths are modelled open already.
            // A beard comes to rest on the chest and long hair on the shoulders, not inside them.
            Turn(whiskers,axis,-Mathf.Max(0,shape.Beard+1.1f*nod+face.Jaw*.6f));
            Turn(mane,axis,Mathf.Clamp(shape.Mane-nod,0,40));
            for(int side=0;side<2;side++)
            {
                float sign=side==0 ? -1:1;
                Turn(brows[side],ahead,brim ? 0:sign*face.Tilt[side]);
                float rise=brim ? Mathf.Min(0,face.Brow[side]):face.Brow[side]; // Metres. The forehead slopes, so a brow slides back as it rises.
                brows[side].position+=lift*rise+back*(.7f*Mathf.Max(0,rise));
                lips[side].position+=lift*face.Lip[side]*.5f;
                Turn(eyes[side],up,-face.Gaze.x);
                Turn(eyes[side],axis,down-face.Gaze.y);
                // A shell waits behind each upper lid and swings down over the eye. 14 is where a calm lid rests.
                Turn(lids[side],axis,Mathf.Lerp(Mathf.Max(0,face.Lid[side]-14)*1.4f,132,shut));
                Turn(lids[side],up,sign*25*shut);                // And round the outside, where the eye shows from the side.
            }
        }

        // Water darkens the cloth and makes it shine.
        void Soak()
        {
            if(Mathf.Abs(wet-shownWet)<.01f)return;
            shownWet=wet;
            float dark=Mathf.Lerp(1,.56f,wet);
            foreach(var paint in paints)
            {
                var tint=Color.Lerp(tints[paint.Key],new Color(.78f,.9f,1),frozen ? .35f:0)*dark;tint.a=1;
                paint.Value.SetColor("_BaseColor",tint);
                paint.Value.SetFloat("_SmoothnessRemapMin",Mathf.Max(.62f*wet,frozen ? .4f:0));
            }
        }
    }
}
