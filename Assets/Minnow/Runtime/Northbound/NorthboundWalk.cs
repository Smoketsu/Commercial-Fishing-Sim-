using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow.Northbound
{
    // One player walking the 34 m Northbound. Single-player practice: no saves, no network.
    //
    // Two copies of the ship exist. "Collision" never moves and is what the player walks on.
    // "Ship" is what the player sees, and it heaves and rolls. The camera is placed on the
    // moving copy at the same deck position, so the deck stays solid in any sea.
    [RequireComponent(typeof(CharacterController))]
    public sealed class NorthboundWalk : MonoBehaviour
    {
        public Transform Ship;    // visible ship, moved by the swell
        public Camera Eyes;       // first-person camera
        public Ocean Sea;         // HDRP water and weather, as used by Blue Heron
        public GameObject Cover;  // sheet in front of the camera that stops the sea being drawn below deck

        public const float Reach=1.2f;          // metres from a post at which E works; WalkCheck.py uses the same
        public const float Waterline=1.06f;     // main deck height above still water, metres
        const float Walk=3.35f,Run=5.6f;        // metres per second, the same speeds as Tin Minnow
        const float Climb=1.5f;                 // ladder speed, metres per second
        const float Gravity=9.81f;              // metres per second squared
        const float Stuck=5;                    // seconds without reaching a tour point before it is reported
        const float Ease=.5f;                   // seconds the ship takes to follow the water, so ripples do not shake it

        public NorthboundLayout Layout {get;private set;}
        public NorthboundLayout.Post Post {get;private set;}   // post the player is standing, or null
        public bool Climbing=>ladder!=null;
        public bool Touring {get;private set;}
        public int Leg {get;private set;}                      // tour leg in progress
        public string Fault {get;private set;}="";             // why the last tour stopped early
        public Vector3 Feet=>transform.position;               // position on the ship, layout axes

        CharacterController body;
        NorthboundLayout.Ladder ladder;  // ladder being climbed
        bool descending;                 // true when climbing from the top down
        int rung;                        // next point on the ladder path
        float fall;                      // vertical speed, metres per second, up is positive
        bool grounded;                   // standing on something last frame
        bool onStair;                    // touching a hidden stair slope during the last move
        float yaw,pitch;                 // view, degrees
        float legTime;                   // seconds spent on the current tour leg
        float noticeUntil;               // game time at which the notice disappears
        int swell;                       // 0 calm, 1 moderate, 2 rough
        float heave,trim,roll;           // ship's rise in metres, bow down and starboard up in degrees
        bool help=true;                  // key list on screen
        bool crewShown=true;             // static crew figures visible
        string notice="";                // short message shown instead of the prompt

        void Awake()
        {
            Layout=NorthboundLayout.Load();
            body=GetComponent<CharacterController>();
            var size=Layout.body;
            body.radius=size.radius;body.height=size.height;body.center=Vector3.up*size.height/2;
            body.stepOffset=size.step;body.slopeLimit=size.slope;
            body.skinWidth=.02f;body.minMoveDistance=0;
            Place(NorthboundLayout.V(Layout.spawn));
            Look(180,0);
        }
        void OnDisable()=>Hold(false);

        static void Hold(bool mouse)
        {
            Cursor.lockState=mouse?CursorLockMode.Locked:CursorLockMode.None;
            Cursor.visible=!mouse;
        }
        // The controller overrides transform changes while enabled, so switch it off around a jump.
        void Place(Vector3 point)
        {
            body.enabled=false;transform.position=point;body.enabled=true;fall=0;
        }
        public void Look(float yaw,float pitch){this.yaw=yaw;this.pitch=pitch;}
        void Say(string text){notice=text;noticeUntil=Time.time+4;}

        // Closest post on this deck within reach, or null.
        public NorthboundLayout.Post NearPost()
        {
            NorthboundLayout.Post best=null;
            float limit=Reach;            // distance to beat
            foreach(var post in Layout.posts){
                float gap=Flat(Feet,NorthboundLayout.V(post.eye));
                if(Mathf.Abs(Feet.y-post.floor)<.5f&&gap<limit){best=post;limit=gap;}
            }
            return best;
        }
        // Ladder with an end within reach, or null. down is true at the top end.
        public NorthboundLayout.Ladder NearLadder(out bool down)
        {
            foreach(var item in Layout.ladders)
                foreach(bool top in new[]{false,true}){
                    var end=item.Point(top?item.Count-1:0);
                    if(Mathf.Abs(Feet.y-end.y)<.6f&&Flat(Feet,end)<.9f){down=top;return item;}
                }
            down=false;return null;
        }
        static float Flat(Vector3 a,Vector3 b)=>new Vector2(a.x-b.x,a.z-b.z).magnitude;

        // The E key: leave a post, or use the nearest ladder or post.
        public void Use()
        {
            if(Climbing)return;
            if(Post!=null){Stand(null);return;}
            var near=NearLadder(out bool down);
            var post=NearPost();
            if(near!=null){
                ladder=near;descending=down;rung=0;body.enabled=false;
            }else if(post!=null)Stand(post);
        }
        public void Take(NorthboundLayout.Post post)=>Stand(post);   // used by the Play Mode test
        void Stand(NorthboundLayout.Post next)
        {
            Post=next;
            if(next!=null)Look(next.yaw,next.pitch);
            ShowCrew();
        }
        // The six figures are fixed models. Hide the one whose post the player has.
        void ShowCrew()
        {
            foreach(Transform part in Ship)
                if(part.name.StartsWith("Crew - "))
                    part.gameObject.SetActive(crewShown&&(Post==null||Post.figure!=part.name));
        }

        public void StartTour()
        {
            if(Climbing)return;
            Stand(null);
            Place(NorthboundLayout.V(Layout.spawn));
            Touring=true;Leg=0;legTime=0;Fault="";
        }
        // Returns the direction to walk for the current tour leg and moves on when it is reached.
        Vector3 Guide()
        {
            if(Climbing)return Vector3.zero;
            var leg=Layout.tour[Leg];
            var goal=NorthboundLayout.V(leg.at);
            legTime+=Time.deltaTime;
            if(Flat(Feet,goal)<.12f&&Mathf.Abs(Feet.y-goal.y)<.35f){
                legTime=0;
                if(++Leg==Layout.tour.Length){Touring=false;Say("Tour complete");}
                return Vector3.zero;
            }
            // Longest leg is 24 m, so allow walking time on top of the stuck limit.
            var from=NorthboundLayout.V(Leg==0?Layout.spawn:Layout.tour[Leg-1].at);
            if(legTime>Stuck+Vector3.Distance(from,goal)/Walk*2){
                Touring=false;Fault=$"Tour leg {Leg} stopped at {Feet}, going to {goal}";
                Debug.LogError(Fault);Say("Tour stopped. See the log.");
                return Vector3.zero;
            }
            if(leg.ladder){
                if(NearLadder(out _)!=null){Use();return Vector3.zero;}
            }
            var way=goal-Feet;way.y=0;
            Look(Mathf.MoveTowardsAngle(yaw,Mathf.Atan2(way.x,way.z)*Mathf.Rad2Deg,240*Time.deltaTime),6);
            // Slow down over the last few centimetres so a fast frame cannot overshoot the point.
            return Vector3.ClampMagnitude(way/(Walk*Mathf.Max(Time.deltaTime,.001f)),1);
        }

        void Update()
        {
            var keys=Keyboard.current;
            if(keys!=null)Controls(keys);
            if(Climbing){StepLadder();return;}
            if(Touring){var way=Guide();if(!Climbing)Move(way,Walk);}   // Guide may have just started a ladder
            else if(Post==null&&keys!=null){
                float Axis(bool plus,bool minus)=>(plus?1:0)-(minus?1:0);
                var wish=Motor.Wish(new Command{Yaw=yaw,
                    X=Axis(keys.dKey.isPressed,keys.aKey.isPressed),Z=Axis(keys.wKey.isPressed,keys.sKey.isPressed)});
                Move(new Vector3(wish.X,0,wish.Z),keys.leftShiftKey.isPressed?Run:Walk);
            }else if(Post==null)Move(Vector3.zero,0);
            // Past the side or below the keel the player has left the ship.
            if(Feet.y<-4||(Feet.y<-1&&(Feet.z<0||Mathf.Abs(Feet.x)>4.5f))){
                Place(NorthboundLayout.V(Layout.spawn));Say("You went overboard. Back on the working deck.");
            }
        }
        void Controls(Keyboard keys)
        {
            var mouse=Mouse.current;
            if(mouse!=null){
                if(mouse.leftButton.wasPressedThisFrame)Hold(true);
                if(Cursor.lockState==CursorLockMode.Locked&&!Touring){
                    var turn=mouse.delta.ReadValue()*.12f;  // degrees per mouse count, as on Blue Heron
                    Look((yaw+turn.x)%360,Mathf.Clamp(pitch-turn.y,-79,79));
                }
            }
            if(keys.escapeKey.wasPressedThisFrame)Hold(false);
            if(keys.hKey.wasPressedThisFrame)help=!help;
            if(keys.tKey.wasPressedThisFrame)swell=(swell+1)%3;
            if(keys.cKey.wasPressedThisFrame){crewShown=!crewShown;ShowCrew();}
            if(keys.kKey.wasPressedThisFrame){if(Touring)Touring=false;else StartTour();}
            if(keys.eKey.wasPressedThisFrame&&!Touring)Use();
        }
        void Move(Vector3 wish,float speed)
        {
            if(body.isGrounded)
                // Press down harder than the steepest stair falls away, so the player walks down it instead of hopping.
                fall=-(wish.magnitude*speed*1.4f+1);
            else{
                if(grounded)fall=0;      // just stepped off an edge: drop from rest
                fall-=Gravity*Time.deltaTime;
            }
            grounded=body.isGrounded;
            // Unity lifts a walking player by the step height before moving them sideways. Under the low
            // engine stair opening that lift jams the head on the deck edge, and a smooth slope needs none.
            body.stepOffset=onStair?0:Layout.body.step;
            onStair=false;
            body.Move((wish*speed+Vector3.up*fall)*Time.deltaTime);
        }
        // Only the hidden stair slopes are tilted; every other collider stands level.
        void OnControllerColliderHit(ControllerColliderHit hit)=>onStair|=hit.transform.up.y<.9f;

        void StepLadder()
        {
            int last=ladder.Count-1;
            var next=ladder.Point(descending?last-rung:rung);
            var point=Vector3.MoveTowards(transform.position,next,Climb*Time.deltaTime);
            transform.position=point;
            if(point!=next)return;
            if(++rung<=last)return;
            ladder=null;Place(point);
        }

        void LateUpdate()
        {
            Sea.Set(swell,1,swell);
            Ride();
            Ship.SetPositionAndRotation(Vector3.up*(Waterline+heave),Quaternion.Euler(trim,0,roll));
            // Pivot amidships instead of at the transom.
            var middle=new Vector3(0,0,17);
            Ship.position+=middle-Ship.rotation*middle;

            var eye=Post!=null?NorthboundLayout.V(Post.eye):Feet+Vector3.up*Layout.body.eye;
            Eyes.transform.SetPositionAndRotation(Ship.TransformPoint(eye),Ship.rotation*Quaternion.Euler(pitch,yaw,0));
            // The sea surface passes through the lower deck, so hide it once the eyes are below the main deck.
            // The water itself keeps running, because the ship rides on it.
            Cover.SetActive(eye.y<0);
        }
        // Lays the ship on the water around it. Otherwise it dips while a crest passes and the sea shows in the cabins.
        void Ride()
        {
            float bow=0,stern=0,right=0,left=0;                  // summed water heights, metres
            foreach(float z in new[]{6f,17f,28f})                // metres forward of the transom
                foreach(float x in new[]{-4f,4f}){               // just inside each side
                    float height=Sea.DisplayHeight(new System.Numerics.Vector3(x,0,z));
                    if(z>17)bow+=height;else if(z<17)stern+=height;
                    if(x>0)right+=height;else left+=height;
                }
            float follow=1-Mathf.Exp(-Time.deltaTime/Ease);      // share of the gap closed this frame
            heave=Mathf.Lerp(heave,(right+left)/6,follow);
            trim=Mathf.Lerp(trim,Mathf.Atan((stern-bow)/2/22)*Mathf.Rad2Deg,follow);   // 22 m between end samples
            roll=Mathf.Lerp(roll,Mathf.Atan((right-left)/3/8)*Mathf.Rad2Deg,follow);   // 8 m between the sides
        }

        void OnGUI()
        {
            float scale=Mathf.Min(Screen.width/990f,Screen.height/550f);   // same layout at any window size
            GUI.matrix=Matrix4x4.Scale(new Vector3(scale,scale,1));
            float width=Screen.width/scale,height=Screen.height/scale;
            string sea=new[]{"calm","moderate","rough"}[swell];
            GUI.Box(new Rect(18,15,430,26),$"NORTHBOUND   /   walkable trial, one player   /   {sea} sea");
            if(help)GUI.Box(new Rect(18,48,430,62),
                "WASD walk     Shift run     Mouse look     E ladder or crew post\n"+
                "T sea state     C static crew figures     K guided tour\nH hide this     Click to capture mouse     Esc release");
            string prompt="";
            if(Climbing)prompt=ladder.name;
            else if(Touring)prompt=$"Guided tour {Leg+1}/{Layout.tour.Length}     K stop";
            else if(Post!=null)prompt=Post.name+": "+Post.duty+"\nPractice post, controls not connected yet     E leave";
            else if(NearLadder(out bool down) is NorthboundLayout.Ladder near)prompt="E   "+near.name+(down?" down":" up");
            else if(NearPost() is NorthboundLayout.Post post)prompt="E   Take post: "+post.name;
            if(Time.time<noticeUntil)prompt=notice;
            if(prompt!="")GUI.Box(new Rect((width-520)/2,height-68,520,44),prompt);
        }
    }
}
