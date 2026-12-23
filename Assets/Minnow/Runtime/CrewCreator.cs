using UnityEngine;

namespace Minnow
{
    /// <summary>
    /// The character creation screen on the main menu. Every row swaps one part, and the crew member changes in front of the player.
    /// The look is kept on this computer. SeaTrial sends it to everyone else aboard.
    /// The crew member stands at this object, facing its forward, so it also works on a moving deck in the game's own light.
    /// </summary>
    [DefaultExecutionOrder(10001)]                               // After whatever else moves the camera, and after the figure.
    public sealed class CrewCreator : MonoBehaviour
    {
        public CrewCloset closet;
        public Camera eye;                                       // The menu's camera. Moved while the screen is open, then put back.
        public bool Open {get;private set;}
        public CrewFigure Figure {get;private set;}              // The crew member on show.
        public int[] Worn=>worn;

        static readonly string[] Close={"skin","eyes","nose","mouth","beard","hair","dye","hat"}; // Slots worth a closer look.
        Transform stand;                                         // Plays the part of the box crew member that a figure follows.
        int[] worn;
        bool near;                                               // The camera is at the face.
        float turn;                                              // Which way they face, degrees.
        Vector3 aim;                                             // Where the camera looks.
        float back=4.4f;                                         // How far away it is, metres.
        bool greeting;                                           // The crew member stays and waves while the screen is closed.
        Vector3 eyeAt;Quaternion eyeTurn;float eyeView;          // Where the camera was on its parent before the screen opened, as the boat may move, and its field of view in degrees.

        public void Show()
        {
            if(Open)return;
            eyeAt=eye.transform.localPosition;eyeTurn=eye.transform.localRotation;eyeView=eye.fieldOfView;
            Open=true;near=false;turn=0;
            Arrive();
        }
        /// <summary>Stands the saved crew member here, waving, without opening the screen. They stay after it closes too, until Leave.</summary>
        public void Greet(){greeting=true;if(!Open)Arrive();}
        /// <summary>Puts the crew member away, and closes the screen without saving.</summary>
        public void Leave(){greeting=false;if(Open)Shut();else if(stand)stand.gameObject.SetActive(false);}
        // Brings out the crew member in the saved look.
        void Arrive()
        {
            if(!stand)stand=Stand(transform);
            stand.localRotation=Quaternion.identity;
            stand.gameObject.SetActive(true);
            worn=closet.Clothes.Worn(CrewWardrobe.Mine,0);
            Dress();
        }
        void Shut()
        {
            Open=false;
            eye.transform.SetLocalPositionAndRotation(eyeAt,eyeTurn);eye.fieldOfView=eyeView;
            if(greeting)Arrive();else stand.gameObject.SetActive(false); // Nobody moves behind a menu that did not ask for it.
        }
        /// <summary>
        /// A stand-in for the box crew member that a figure follows: boots and shoulders where a standing one has them.
        /// BoatBuilder sets the same places.
        /// </summary>
        public static Transform Stand(Transform parent)
        {
            var stand=new GameObject("Stand").transform;stand.SetParent(parent,false);
            void Spot(string name,Vector3 at){var spot=new GameObject(name).transform;spot.SetParent(stand,false);spot.localPosition=at;}
            foreach(int side in new[]{-1,1})
            {
                Spot("Boot",new Vector3(.125f*side,.135f,.035f));
                Spot(side<0 ? "Left shoulder":"Right shoulder",new Vector3(.295f*side,1.28f,0));
            }
            return stand;
        }
        void Dress()
        {
            if(Figure)Figure.Remove();
            Figure=CrewFigure.Dress(stand,closet,(int[])worn.Clone());
            Figure.Waving=!Open;
        }
        /// <summary>Puts on another item. slot: which row. step: how many items along, either way.</summary>
        public void Change(int slot,int step)
        {
            int count=closet.Clothes.Slots[slot].Items.Length;
            worn[slot]=(worn[slot]+step+count)%count;
            near=System.Array.IndexOf(Close,closet.Clothes.Slots[slot].Key)>=0;
            Dress();
        }
        public void Shuffle()
        {
            for(int i=0;i<worn.Length;i++)worn[i]=Random.Range(0,closet.Clothes.Slots[i].Items.Length);
            near=false;Dress();
        }
        public void Keep()
        {
            CrewWardrobe.Mine=CrewLook.Pack(worn);
            Shut();
        }

        void LateUpdate()
        {
            if(!Open)return;
            stand.localRotation=Quaternion.Euler(0,turn,0);
            float face=closet.Clothes.Shapes[worn[closet.Clothes.Find("body")]].Face.y*Figure.transform.localScale.y; // Height of the face, metres.
            float ease=1-Mathf.Exp(-Time.deltaTime*7);
            aim=Vector3.Lerp(aim,near ? new Vector3(.20f,face+.03f,0):new Vector3(.62f,.98f,0),ease); // The rows cover the left, so they stand to the right.
            back=Mathf.Lerp(back,near ? 1.75f:4.6f,ease);
            eye.fieldOfView=30;
            eye.transform.position=transform.TransformPoint(aim+new Vector3(0,.12f*back*.3f,back));
            eye.transform.LookAt(transform.TransformPoint(aim),transform.up);
        }

        static string Name(string item)=>char.ToUpper(item[0])+item.Substring(1);
        void OnGUI()
        {
            if(!Open)return;
            float s=Mathf.Max(1,Screen.height/720f);             // Bigger text on bigger screens, as on the menu.
            GUI.matrix=Matrix4x4.Scale(new Vector3(s,s,1));
            float w=Screen.width/s,h=Screen.height/s;
            var look=Event.current;
            if(look.type==EventType.MouseDrag && look.mousePosition.x>460)turn-=look.delta.x*.6f;
            GUI.color=new Color(.04f,.09f,.12f,.82f);
            GUI.DrawTexture(new Rect(0,0,440,h),Texture2D.whiteTexture);
            GUI.color=Color.white;
            var head=new GUIStyle(GUI.skin.label){fontSize=26,fontStyle=FontStyle.Bold};
            var label=new GUIStyle(GUI.skin.label){fontSize=16,alignment=TextAnchor.MiddleLeft};
            var value=new GUIStyle(label){alignment=TextAnchor.MiddleCenter,fontStyle=FontStyle.Bold};
            var button=new GUIStyle(GUI.skin.button){fontSize=17};
            GUI.Label(new Rect(28,22,400,40),"YOUR CREW MEMBER",head);
            var slots=closet.Clothes.Slots;
            float row=Mathf.Min(48,(h-190)/slots.Length),y=80;   // Height of a row, and where the next one goes.
            for(int i=0;i<slots.Length;i++,y+=row)
            {
                GUI.Label(new Rect(28,y,120,row-8),slots[i].Title,label);
                if(GUI.Button(new Rect(150,y,40,row-8),"<",button))Change(i,-1);
                GUI.Label(new Rect(192,y,178,row-8),Name(slots[i].Items[worn[i]]),value);
                if(GUI.Button(new Rect(372,y,40,row-8),">",button))Change(i,1);
            }
            if(GUI.Button(new Rect(28,h-88,186,38),"Surprise me",button))Shuffle();
            if(GUI.Button(new Rect(226,h-88,186,38),"Save",button))Keep();
            if(GUI.Button(new Rect(28,h-44,186,28),near ? "Show all of them":"Show the face"))near=!near;
            if(GUI.Button(new Rect(226,h-44,186,28),"Cancel"))Shut();
            if(!near)GUI.Label(new Rect(460,h-40,w-480,24),"Drag to turn them round.",new GUIStyle(label){alignment=TextAnchor.MiddleCenter,fontSize=13}); // Close up it would cover the chin.
        }
    }
}
