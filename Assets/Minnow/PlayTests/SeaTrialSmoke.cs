using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    public sealed class SeaTrialSmoke
    {
        // Someone who changes clothes in the middle of a diagonal stride, with both boots left of their middle, keeps two working legs.
        [UnityTest]
        public IEnumerator NewClothesInStride()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var view=SeaTrial.Active.view;
            Assert.That(view.Figure(1),Is.Not.Null,"Generate Sea Trial again");
            var sailor=view.sailors[1];
            var feet=new System.Collections.Generic.List<Transform>(); // The box crew member's boots, left then right.
            foreach(Transform child in sailor)if(child.name=="Boot")feet.Add(child);
            Assert.That(feet.Count==2 && feet[0].localPosition.x<0 && feet[1].localPosition.x>0,Is.True,"the left boot comes first");
            feet[0].localPosition=new Vector3(-.076f,.135f,.2f);feet[1].localPosition=new Vector3(-.027f,.135f,-.2f);
            view.Wear(1,CrewLook.Pack(new int[10]));
            var copy=view.Spare(1,0);copy.gameObject.SetActive(true);
            var field=typeof(CrewFigure).GetField("boots",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance);
            foreach(var figure in new[]{view.Figure(1),copy.GetComponentInChildren<CrewFigure>(true)})
            {
                var worn=(Transform[])field.GetValue(figure);    // The boots that figure follows.
                Assert.That(worn[0] && worn[1] && worn[0].localPosition.x<worn[1].localPosition.x,Is.True,"both boots, left then right");
            }
            Assert.That(copy.Find("Boot").localPosition.x,Is.EqualTo(-.125f).Within(.001f),"a copy stands still");
            yield return null;                                   // An exception while they are drawn fails the test.
            Object.Destroy(copy.gameObject);
        }
        // Render copied observations synchronously without sending input to the host.
        static void InspectCast(SeaTrial trial)
        {
            var sample=trial.Latest;
            var v=trial.view;
            var fish=v.fish;
            var gear=fish.rods[0];
            sample.Fishing.A=new Rod{Owner=sample.A.Id,Phase=RodPhase.Waiting,
                Point=new System.Numerics.Vector3(-12,0,-2),Timer=100,Source=0};
            void Draw()=>fish.Draw(sample,sample.A,v,trial.ocean,trial.eyes,false);
            Draw();
            Assert.That(fish.hands.gameObject.activeSelf,Is.True);
            Assert.That(gear.bob.gameObject.activeSelf && gear.foam.gameObject.activeSelf,Is.True);
            Assert.That(Vector3.Distance(gear.grip.position,fish.right.position),Is.LessThan(.001f));
            Assert.That(Vector3.Distance(gear.crank.TransformPoint(RodMotion.Handle.U()),fish.left.position),Is.LessThan(.001f));
            Assert.That(gear.fish.gameObject.activeSelf && gear.strip.gameObject.activeSelf,Is.True);
            Assert.That(gear.jig.gameObject.activeSelf,Is.False);
            Assert.That(Vector3.Distance(gear.strip.position,gear.leader.GetPosition(1)),Is.LessThan(.001f));
            sample.Fishing.A.Source=-1;
            Draw();
            Assert.That(gear.fish.gameObject.activeSelf,Is.False);
            sample.Fishing.A.Source=0;
            sample.Fishing.A.Bait=1;
            sample.Fishing.A.Phase=RodPhase.Dip;
            sample.Fishing.A.Timer=(ushort)(sample.Fishing.A.BiteTicks-15);
            Draw();
            Assert.That(gear.jig.gameObject.activeSelf && !gear.strip.gameObject.activeSelf,Is.True);
            Assert.That(Vector3.Distance(gear.jig.position,gear.fish.position),Is.LessThan(.001f));
            sample.Fishing.A.Phase=RodPhase.Fighting;
            sample.Fishing.A.Fish=20;
            sample.Fishing.A.Tension=.73f;
            Draw();
            Assert.That(gear.fish.gameObject.activeSelf && !gear.bob.gameObject.activeSelf,Is.True);
            Assert.That(gear.leader.gameObject.activeSelf || gear.jig.gameObject.activeSelf ||
                gear.strip.gameObject.activeSelf,Is.False);
            Vector3 mouth=gear.trace.GetPosition(LineArc.Steps);
            Assert.That(Vector3.Distance(gear.fish.position,mouth),Is.LessThan(.001f));
            sample.Fishing.A.Owner=0;
            Draw();
            Assert.That(fish.hands.gameObject.activeSelf,Is.False);
            Assert.That(gear.trace.gameObject.activeSelf,Is.True);
            sample.Fishing.A=new Rod{Phase=RodPhase.Loose,Fish=20,Point=Deck.Casting(0)};
            Draw();
            Assert.That(gear.fish.gameObject.activeSelf && !gear.trace.gameObject.activeSelf,Is.True);
            var centre=gear.fish.TransformPoint(Vector3.back*.19f);
            float whole=gear.fish.localScale.x;                                    // Length of the drawn fish against a usual mackerel's.
            var lies=Deck.Casting(0).U()+Vector3.up*(.049f*(whole-1));             // Where its middle lies, deck metres. A thicker fish lies higher, see FishView.DrawCatch.
            Assert.That(Vector3.Distance(centre,v.hull.TransformPoint(lies)),Is.LessThan(.001f),"a loose fish lies on the deck");
            sample.Fishing.A.Phase=RodPhase.Held;
            sample.Fishing.A.Owner=sample.A.Id;
            Draw();
            Assert.That(fish.hands.gameObject.activeSelf,Is.True);
            Assert.That(Vector3.Distance(fish.right.position,gear.fish.position),Is.LessThan(.15f));
            sample.Fishing.A=new Rod{Phase=RodPhase.Thrown,Fish=20,Point=new System.Numerics.Vector3(6,3,-5)};
            sample.A.Hands=HandPose.Ready;
            sample.A.Gloves=1;
            Draw();
            Assert.That(fish.openPalms[0].gameObject.activeSelf && fish.cuffs[1].gameObject.activeSelf,Is.True);
            Assert.That(fish.right.gameObject.activeSelf,Is.False);
            centre=gear.fish.TransformPoint(Vector3.back*.19f);
            Assert.That(Vector3.Distance(centre,sample.Fishing.A.Point.U()),Is.LessThan(.001f));
            sample.A.Hands=HandPose.Idle;
            sample.A.Gloves=0;
            sample.Fishing.A=default;
            sample.Fishing.Hold.Count=1;
            sample.Ice=1;
            Draw();
            Assert.That(fish.crate.gameObject.activeSelf && fish.batch[0].gameObject.activeSelf,Is.True);
            Assert.That(fish.hands.gameObject.activeSelf || gear.fish.gameObject.activeSelf,Is.False);
            for(byte count=1;count<=4;count++)
            {
                sample.Fishing.Hold.Count=count;
                Draw();
                for(int i=0;i<4;i++) Assert.That(fish.batch[i].gameObject.activeSelf,Is.EqualTo(i<count));
            }
            sample.Fishing.Hold.Stage=Pack.Iced;
            Draw();
            Assert.That(fish.ice.gameObject.activeSelf,Is.True);
            sample.Fishing.Hold.Stage=Pack.Closed;
            sample.Fishing.Hold.Carrier=sample.A.Id;
            Draw();
            Assert.That(fish.contents.gameObject.activeSelf && !fish.batch[0].gameObject.activeSelf,Is.True);
            sample.Fishing.Hold.Carrier=0;
            Draw();
            Assert.That(Vector3.Distance(fish.crate.position,v.hull.TransformPoint(IceStation.Tray.U())),Is.LessThan(.001f));
            sample.Fishing.Hold.Count=0;
            sample.Fishing.Hold.Slots=6;
            Draw();
            for(int i=0;i<6;i++)
            {
                Assert.That(fish.lids[i].gameObject.activeSelf,Is.True);
                Assert.That(Vector3.Distance(fish.lids[i].position,v.hull.TransformPoint(Deck.Pad(i).U())),Is.LessThan(.001f));
            }
            var properties=new MaterialPropertyBlock();
            v.panel.GetPropertyBlock(properties);
            var screen=properties.GetTexture(Shader.PropertyToID("_BaseColorMap"));
            Assert.That(screen,Is.Not.Null);
            Assert.That(screen.width,Is.EqualTo(HelmFace.Width));
            Assert.That(properties.GetTexture(Shader.PropertyToID("_EmissiveColorMap")),Is.SameAs(screen));
            fish.Hide();
            fish.Draw(trial.Latest,trial.Latest.A,v,trial.ocean,trial.eyes,false);
            Assert.That(gear.fish.gameObject.activeSelf || gear.trace.gameObject.activeSelf,Is.False);
        }

        // A crew order points at the same place whether or not the fish on the player's rod is pulling the view.
        static void InspectOrderAim(SeaTrial trial)
        {
            const System.Reflection.BindingFlags hidden=System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic;
            System.Reflection.FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,hidden);
            var self=trial.Latest.A;
            object Call(string name,params object[] input)=>typeof(SeaTrial).GetMethod(name,hidden).Invoke(trial,input);
            var eye=trial.eyes.transform;
            var gear=trial.view.fish.rods[0];
            // Everything this changes, put back at the end.
            var names=new[]{"latest","display","focusFish","focusEpoch","fightCamera","pulled","aimOrigin","aimForward","menu","wheel"};
            var saved=System.Array.ConvertAll(names,name=>Field(name).GetValue(trial));
            var playing=gear.playback;
            var place=eye.position;
            var turned=eye.rotation;
            float lens=trial.eyes.fieldOfView;                  // Degrees.
            var rod=new Rod{Owner=self.Id,Phase=RodPhase.Fighting,Fish=1,Tension=.4f};
            RailPlayback calm=default,hard=default;             // The player's rod with no pull, and in a hard jerk.
            for(ushort tick=1;tick<=235 && hard.Tug<.4f;tick++)
            {
                rod.Timer=tick;
                hard.Sample(rod,0,tick,.02f,true,false);
            }
            Assert.That(hard.Tug,Is.GreaterThanOrEqualTo(.4f),"the fish never pulled");
            int swayed=0;                                       // Headings at which the pull would have changed the order.
            try
            {
                Field("focusFish").SetValue(trial,true);
                Field("menu").SetValue(trial,false);Field("wheel").SetValue(trial,false); // Either stops the pull.
                var sample=trial.Latest;
                sample.Panel.Navigator=0;                       // A navigator with a marked school always points at the school.
                Field("latest").SetValue(trial,sample);
                for(int heading=0;heading<360;heading+=2)       // Degrees.
                {
                    var look=Quaternion.Euler(10,heading,0);    // Where the player looks.
                    rod.Point=(place+look*new Vector3(4,-1,6)).N(); // The fish is ahead and to the right.
                    sample.Fishing.A=rod;
                    Field("display").SetValue(trial,sample);
                    // One frame of the camera. Gives whom the order points at.
                    object Aim(RailPlayback playback)
                    {
                        gear.playback=playback;
                        Field("fightCamera").SetValue(trial,default(FightFraming)); // Both frames start alike.
                        eye.SetPositionAndRotation(place,look);
                        Call("FrameFishing",self);Call("EyeMotion",self,true);
                        return Call("AimAt",self);
                    }
                    var steady=Aim(calm);
                    var before=eye.rotation;
                    Assert.That(Aim(hard),Is.EqualTo(steady),"a pull changed the order at heading "+heading);
                    // How far the saved aim is from the middle of the calm view. Both are 1 m long.
                    float Off()=>Vector3.Distance((Vector3)Field("aimForward").GetValue(trial),before*Vector3.forward);
                    Assert.That(Off(),Is.LessThan(.001f),"the aim is not the calm view at heading "+heading);
                    eye.position+=Vector3.up*.1f;               // As if walking had moved the eye.
                    Call("EyeMotion",self,false);               // A frame after a reset, before the camera is placed again.
                    Assert.That(Off(),Is.LessThan(.001f),"a reset let the pull into the aim");
                    Assert.That(Vector3.Distance((Vector3)Field("aimOrigin").GetValue(trial),place),Is.LessThan(.001f),"a reset moved where the aim starts");
                    Assert.That(Quaternion.Angle(before,eye.rotation),Is.GreaterThan(1),"the view did not follow the pull");
                    Field("aimForward").SetValue(trial,eye.forward);
                    if(!Equals(Call("AimAt",self),steady))swayed++;
                }
            }
            finally
            {
                for(int i=0;i<names.Length;i++)Field(names[i]).SetValue(trial,saved[i]);
                gear.playback=playing;
                eye.SetPositionAndRotation(place,turned);
                trial.eyes.fieldOfView=lens;
            }
            Assert.That(swayed,Is.Positive,"no heading came near enough to a second target to prove anything");
        }

        static void InspectHelmLight(ShipView v)
        {
            float saved=v.helmDimmer;
            bool deck=v.workLight.enabled;
            try
            {
                v.helmDimmer=1;
                v.SetHelmLight(11500,12.6f);
                var mount=v.hull.Find("Tin Minnow helm downlight");
                Assert.That(mount,Is.Not.Null);
                var lamp=mount.GetComponent<Light>();
                float storm=lamp.intensity;
                Assert.That(lamp.enabled && storm>0,Is.True);
                Assert.That(lamp.type,Is.EqualTo(LightType.Spot));
                Assert.That(mount.localPosition.z+lamp.range,Is.LessThan(4.38f));
                var delta=v.wheel.position-mount.position;
                Assert.That(delta.magnitude,Is.LessThan(lamp.range));
                Assert.That(Vector3.Angle(mount.forward,delta),Is.LessThan(lamp.spotAngle*.5f));
                v.SetHelmLight(11500,11.6f);
                Assert.That(lamp.intensity,Is.EqualTo(storm*.5f).Within(.1f));
                v.SetHelmLight(1650,12.6f);
                Assert.That(lamp.intensity,Is.GreaterThan(storm));
                v.helmDimmer=0;
                v.SetHelmLight(1650,12.6f);
                Assert.That(lamp.enabled,Is.False);
                v.helmDimmer=1;
                v.SetHelmLight(11500,12.6f);
                Assert.That(lamp.enabled,Is.True);
                v.SetHelmLight(30000,12.6f);
                Assert.That(lamp.enabled,Is.False);
                Assert.That(v.workLight.enabled,Is.EqualTo(deck));
            }
            finally
            {
                v.helmDimmer=saved;
                v.LightHelm(null);
            }
        }

        [UnityTest]
        public IEnumerator SpawnFloatRecoverAndRestart()
        {
            const string path="Assets/MinnowGenerated/SeaTrial.unity";
            Assert.That(SceneUtility.GetBuildIndexByScenePath(path),Is.GreaterThanOrEqualTo(0),
                "Use Minnow > 1 Generate and open Sea Trial first.");
            yield return SceneManager.LoadSceneAsync(path);
            var trial=SeaTrial.Active;
            Assert.That(trial,Is.Not.Null);
            var v=trial.view;
            InspectHelmLight(v);
            Assert.That(v.fish,Is.Not.Null,"Regenerate Sea Trial for First Fish.");
            Assert.That(v.fish.rods.Length,Is.EqualTo(6));
            Assert.That(v.fish.groups.Length,Is.EqualTo(3));
            for(int i=0;i<3;i++)
            {
                var group=v.fish.groups[i];
                Assert.That(group.members.Length,Is.EqualTo(new Shoal().Count(i)));
                Assert.That(group.leaders.Length,Is.EqualTo(FeedingMotion.Leaders));
                foreach(var bird in group.leaders)
                {
                    Assert.That(bird.left.parent,Is.EqualTo(bird.gull));
                    Assert.That(bird.right.parent,Is.EqualTo(bird.gull));
                }
                foreach(var swimmer in group.members)
                {
                    Assert.That(swimmer.body.parent,Is.EqualTo(v.fish.schools[i]));
                    Assert.That(swimmer.fin.parent,Is.EqualTo(swimmer.rear));
                    Assert.That(swimmer.body.GetComponent<MeshFilter>().sharedMesh,
                        Is.EqualTo(v.fish.groups[0].members[0].body.GetComponent<MeshFilter>().sharedMesh));
                }
            }
            foreach(var rod in v.fish.rods)
            {
                Assert.That(rod.grip,Is.Not.Null);
                Assert.That(rod.blank.Length,Is.EqualTo(RodMotion.Sections));
                Transform parent=rod.grip;
                foreach(var joint in rod.blank)
                {
                    Assert.That(joint.parent,Is.EqualTo(parent));
                    Assert.That(joint.GetComponent<MeshFilter>().sharedMesh.subMeshCount,Is.EqualTo(1));
                    parent=joint;
                }
                Assert.That(rod.grip.GetComponent<MeshFilter>().sharedMesh,
                    Is.EqualTo(v.fish.rods[0].grip.GetComponent<MeshFilter>().sharedMesh));
                var gear=rod.bob.GetComponent<MeshRenderer>().sharedMaterial; // The float still wears the shared colours.
                Assert.That(gear.GetTexture("_BaseColorMap").width,Is.EqualTo(256));
                Assert.That(gear.GetTexture("_MaskMap").width,Is.EqualTo(256));
                Assert.That(Vector3.Distance(rod.crank.localPosition,RodMotion.Axle.U()),Is.LessThan(.001f));
                Assert.That(Vector3.Distance(rod.spool.localPosition,RodMotion.Drum.U()),Is.LessThan(.001f));
                for(int k=0;k<rod.blank.Length;k++)
                    Assert.That(Vector3.Distance(rod.blank[k].localPosition,Vector3.forward*(k==0?RodMotion.Fore:RodMotion.Section)),Is.LessThan(.001f),"rod length "+k);
                Assert.That(rod.crank.parent,Is.EqualTo(rod.grip));
                Assert.That(rod.spool.parent,Is.EqualTo(rod.grip));
                Assert.That(rod.rear.parent,Is.EqualTo(rod.fish));
                Assert.That(rod.fork.parent,Is.EqualTo(rod.rear));
                Assert.That(rod.leader.positionCount,Is.EqualTo(2));
                Assert.That(rod.leader,Is.Not.EqualTo(rod.trace));
                Assert.That(rod.trace.positionCount,Is.EqualTo(LineArc.Steps+1));
                Assert.That(rod.trace.useWorldSpace,Is.True);
                Assert.That(rod.wash,Is.Not.Null);
                Assert.That(rod.wake,Is.Not.Null);
                Assert.That(rod.foam,Is.Not.Null);
                Assert.That(rod.spray,Is.Not.Null);
                Assert.That(rod.bob,Is.Not.Null);
                Assert.That(rod.fish,Is.Not.Null);
            }
            Assert.That(v.fish.left.parent,Is.EqualTo(v.fish.hands));
            Assert.That(v.fish.right.parent,Is.EqualTo(v.fish.hands));
            Assert.That(v.fish.GetComponentsInChildren<Collider>(true),Is.Empty);
            Assert.That(v.lettering,Is.Not.Null);
            Assert.That(v.panel,Is.Not.Null);
            Assert.That(v.panel.sharedMaterial.HasProperty("_EmissiveColorMap"),Is.True);
            foreach(var fitting in new[]{v.tote,v.ring,v.hatch,v.iceLid,v.wheel,v.lever,
                v.panel.transform})
            {
                Assert.That(fitting,Is.Not.Null,"Regenerate Sea Trial for 0.5.");
                // The life ring's mesh is on a child, because a detailed model is placed inside it.
                Mesh mesh=fitting.GetComponentInChildren<MeshFilter>().sharedMesh;
                Assert.That(mesh.vertexCount,Is.GreaterThan(0));
                Assert.That(fitting.GetComponentInChildren<MeshRenderer>().sharedMaterials.Length,Is.EqualTo(mesh.subMeshCount));
            }
            foreach(string model in new[]{"MinnowMast","MinnowWindlass"})
                Assert.That(v.hull.Find(model),Is.Not.Null,"Regenerate Sea Trial for "+model+".");
            foreach(string group in new[]{"Welded hull","Working deck","Pilothouse","Bridge fittings"})
            {
                Transform part=v.hull.Find(group);
                Assert.That(part,Is.Not.Null,group);
                var mesh=part.GetComponent<MeshFilter>().sharedMesh;
                Assert.That(mesh.uv.Length,Is.EqualTo(mesh.vertexCount),group);
                Assert.That(mesh.tangents.Length,Is.EqualTo(mesh.vertexCount),group);
                int textured=0;
                foreach(var finish in part.GetComponent<MeshRenderer>().sharedMaterials)
                {
                    if(!finish.GetTexture("_BaseColorMap") || finish.GetTexture("_BaseColorMap").name=="Livery") continue; // lettering atlas is flat by design
                    Assert.That(finish.GetTexture("_MaskMap"),Is.Not.Null,group);
                    Assert.That(finish.GetTexture("_NormalMap"),Is.Not.Null,group);
                    textured++;
                }
                Assert.That(textured,Is.GreaterThan(0),group);
            }
            var hull=v.hull.Find("Welded hull").GetComponent<MeshRenderer>();
            var rubber=System.Array.Find(hull.sharedMaterials,m=>m &&
                m.GetTexture("_BaseColorMap") is Texture map && map.name=="Wear-Buoy-Colour");
            Assert.That(rubber,Is.Not.Null,"Regenerate Sea Trial for the exterior pass.");
            Assert.That(rubber.GetTexture("_BaseColorMap").width,Is.EqualTo(1024));
            Assert.That(rubber.GetTexture("_BaseColorMap").height,Is.EqualTo(512));
            Texture crewAtlas=null;
            foreach(string group in new[]{"Bridge keepsakes","Deck stowage"})
            {
                var part=v.hull.Find(group);
                Assert.That(part,Is.Not.Null,"Regenerate the scene for the crew fittings.");
                var materials=part.GetComponent<MeshRenderer>().sharedMaterials;
                var print=System.Array.Find(materials,m=>m && m.GetTexture("_BaseColorMap") is Texture t && t.name=="Marks");
                Assert.That(print,Is.Not.Null,group);
                var image=print.GetTexture("_BaseColorMap");
                Assert.That(image,Is.Not.Null,group);
                Assert.That(image.width,Is.EqualTo(1024));
                Assert.That(image.height,Is.EqualTo(1024));
                if(crewAtlas) Assert.That(image,Is.EqualTo(crewAtlas),group);
                crewAtlas=image;
            }
            foreach(string prop in new[]{"Coffee mug","Coffee","Vacuum flask"})
                Assert.That(v.hull.Find(prop),Is.Not.Null,"Regenerate Sea Trial for the loose "+prop+".");
            Assert.That(Vector3.Distance(v.hatch.localPosition,Deck.Hatch.U()),Is.LessThan(.001f));
            Assert.That(v.hull.GetComponentsInChildren<Collider>(true),Is.Empty,
                "The presentation hull must not push crew or affect buoyancy.");
            Assert.That(trial.vessel.GetComponents<BoxCollider>().Length,Is.EqualTo(1+Deck.Blocks.Length));
            Assert.That((int)trial.net.NetworkConfig.ProtocolVersion,Is.EqualTo(SeaTrial.Protocol));
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(4);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That(trial.Latest.A.Id,Is.EqualTo(1UL));
            Assert.That(trial.Latest.Fishing.Hold.Clock,Is.Positive);
            Assert.That(v.fish.gameObject.activeInHierarchy,Is.True);
            Assert.That(v.fish.schools[0].gameObject.activeInHierarchy,Is.True);
            Assert.That(v.fish.schools[2].gameObject.activeInHierarchy,Is.False);
            Assert.That(v.fish.hands.gameObject.activeSelf,Is.False);
            InspectCast(trial);
            InspectOrderAim(trial);
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Deck));
            Assert.That(trial.Latest.Box.Mode,Is.EqualTo(ToteMode.Deck));
            Assert.That(trial.Latest.Box.Owner,Is.EqualTo(0UL));
            var relative=trial.view.hull.InverseTransformPoint(trial.view.tote.position);
            Assert.That(Vector3.Distance(relative,trial.Latest.Box.Point.U()),Is.LessThan(.05f));
            trial.HandleTote(1,ToteAction.Take,trial.Latest.Box.Revision);
            yield return new WaitForSecondsRealtime(.1f);
            Assert.That(trial.Latest.Box.Owner,Is.EqualTo(0UL),"Port spawn must be outside pickup range");
            int samples=trial.ocean.Samples, misses=trial.ocean.Misses;
            yield return new WaitForSecondsRealtime(1);
            int queries=trial.ocean.Samples-samples;
            Assert.That(queries,Is.GreaterThan(0));
            Assert.That(trial.ocean.Misses-misses,Is.LessThan(queries*.05f),"HDRP water projection failures");
            Assert.That(trial.vessel.body.position.y,Is.InRange(-.5f,2f));
            Assert.That(trial.Practice(true),Is.True);
            yield return new WaitForFixedUpdate();
            yield return new WaitForFixedUpdate();
            var state=trial.Latest;
            Assert.That(state.B.Id,Is.EqualTo(SeaTrial.PracticeId));
            Assert.That(state.B.Mode,Is.EqualTo(Mode.Stagger));
            var peer=trial.net.LocalClient.PlayerObject.GetComponent<CrewPeer>();
            peer.CrewRpc(CrewAction.Grab,state.B.Id,state.A.Revision,state.B.Revision,42);
            yield return new WaitForFixedUpdate();
            Assert.That(trial.Latest.B.Mode,Is.EqualTo(Mode.Held));
            Assert.That(trial.Latest.A.Rescue,Is.EqualTo((byte)1));
            peer.CrewRpc(CrewAction.Release,0,0,0,42);
            yield return new WaitForFixedUpdate();
            Assert.That(trial.Latest.B.Mode,Is.EqualTo(Mode.Deck));
            Assert.That(trial.Latest.B.Protected,Is.GreaterThan(0));
            int priorEntries=trial.WaterEntries;
            trial.Use(1,ActionKey.Overboard);
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Swim));
            var hands=trial.transform.Find("Local movement sleeves");
            Assert.That(hands,Is.Not.Null);
            Assert.That(hands.GetComponent<MeshRenderer>().enabled,Is.True,"Swimmer has no visible sleeves");
            var oilskins=hands.GetComponent<MeshFilter>().sharedMesh;
            Assert.That(oilskins.vertexCount,Is.GreaterThan(0));
            Assert.That(oilskins.subMeshCount,Is.EqualTo(5));
            Assert.That(v.fish.hands.gameObject.activeSelf,Is.False,"Fishing and swimming hands overlap");
            Assert.That(trial.WaterEntries,Is.EqualTo(priorEntries+1),"Exactly one water entry");
            trial.Accept(trial.Latest);
            Assert.That(trial.WaterEntries,Is.EqualTo(priorEntries+1),"Duplicate snapshot");
            trial.Use(1,ActionKey.Respawn);
            yield return new WaitForSecondsRealtime(.25f);
            Assert.That(trial.Latest.A.Mode,Is.EqualTo(Mode.Deck));
            Assert.That(trial.ActiveMovementEffects,Is.Zero,"Respawn clears spray");
            trial.net.Shutdown();
            yield return new WaitForSecondsRealtime(1);
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(1);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That(trial.Latest.A.Id,Is.EqualTo(1UL));
            Assert.That(trial.Latest.Pilot,Is.Zero);
            Assert.That(trial.WaterEntries,Is.Zero,"New session retains no water events");
            Assert.That(hands.GetComponent<MeshFilter>().sharedMesh,Is.EqualTo(oilskins),"Restart recreated the rig");

            // Exercise the host water queries after the preset transition settles.
            float previousSun=trial.ocean.sun.intensity;
            for(int preset=1;preset<=2;preset++)
            {
                trial.ocean.Set(preset,1,preset);
                yield return new WaitForSecondsRealtime(2);
                Assert.That(trial.Latest.Sea,Is.EqualTo(preset));
                Assert.That(trial.Latest.Weather,Is.EqualTo(preset));
                Assert.That(trial.ocean.sun.intensity,Is.GreaterThan(0f).And.LessThan(previousSun));
                previousSun=trial.ocean.sun.intensity;
                samples=trial.ocean.Samples;
                misses=trial.ocean.Misses;
                yield return new WaitForSecondsRealtime(1);
                queries=trial.ocean.Samples-samples;
                Assert.That(queries,Is.GreaterThan(0));
                Assert.That(trial.ocean.Misses-misses,Is.LessThan(queries*.05f),$"Water preset {preset}");
            }
            trial.ocean.Set(0,1,0);
        }

        [UnityTest]
        public IEnumerator BankTravelsWithHostClock()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.Drill(false,true),Is.True);
            yield return new WaitForSecondsRealtime(.5f);
            var bank=trial.ocean.bank;
            Assert.That(bank && bank.shader && bank.shader.isSupported,Is.True);
            var surface=bank.GetComponent<MeshRenderer>();
            Assert.That(surface && surface.enabled,Is.True);
            var a=trial.Latest;
            Assert.That(a.Risk.Spatial && !a.Risk.Spent,Is.True);
            float x=bank.transform.position.x;
            yield return new WaitForSecondsRealtime(1);
            Assert.That(bank.transform.position.x,Is.LessThan(x));
            Assert.That(trial.Latest.Risk.Water.Holes,Is.Zero);
            Assert.That(trial.Drill(false),Is.True);
            yield return new WaitForSecondsRealtime(.3f);
            Assert.That(surface.enabled,Is.False);
            Assert.That(trial.Latest.Risk.Alert,Is.True);
        }

        [UnityTest]
        public IEnumerator SquallAndFloodDrills()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.Latest.Risk.Enabled,Is.Zero);
            Assert.That(trial.Drill(false),Is.True);
            yield return new WaitForSecondsRealtime(.4f);
            Assert.That(trial.Latest.Risk.Alert,Is.True);
            Assert.That(trial.Latest.Weather,Is.EqualTo(1));
            float mass=trial.vessel.body.mass;
            Assert.That(trial.Drill(true),Is.True);
            yield return new WaitForSecondsRealtime(.6f);
            Assert.That(trial.Latest.Risk.Water.Holes,Is.EqualTo(3));
            Assert.That(trial.Latest.Risk.Water.Total,Is.Positive);
            Assert.That(trial.vessel.body.mass,Is.GreaterThan(mass));
            foreach(var seam in trial.view.seams) Assert.That(seam.gameObject.activeInHierarchy,Is.True);
        }

        [UnityTest]
        public IEnumerator PracticeRecovery()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.ReturnDrill(ReturnKind.Sinking),Is.True);
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(trial.Latest.RecoveryClock.Kind,Is.EqualTo(ReturnKind.Sinking));
            Assert.That(trial.vessel.body.isKinematic,Is.True);
            Assert.That(trial.tug.gameObject.activeInHierarchy,Is.False);
            Assert.That(trial.Drill(true),Is.False);
            Assert.That(trial.ReturnDrill(ReturnKind.Late),Is.False);
            trial.SkipRecovery();
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(trial.Latest.RecoveryClock.Active,Is.False);
            Assert.That(trial.vessel.body.isKinematic,Is.False);
            Assert.That(trial.ReturnDrill(ReturnKind.Wipe),Is.True);
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(trial.tug.gameObject.activeInHierarchy,Is.True);
            Assert.That(trial.hawser.Length,Is.EqualTo(16));
            Assert.That(trial.tug.GetComponentInChildren<Collider>(),Is.Null);
            trial.SkipRecovery();
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(trial.tug.gameObject.activeInHierarchy,Is.False);
            // Running out of time has its own ending, with no tug and somebody at the wheel.
            Assert.That(trial.ReturnDrill(ReturnKind.Late),Is.True);
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(trial.Latest.RecoveryClock.Kind,Is.EqualTo(ReturnKind.Late));
            Assert.That(trial.tug.gameObject.activeInHierarchy,Is.False);
            Assert.That(trial.hawser[0].gameObject.activeInHierarchy,Is.False);
            Assert.That(trial.view.sailors[0].gameObject.activeInHierarchy,Is.True);
            trial.SkipRecovery();
            yield return new WaitForSecondsRealtime(.5f);
            Assert.That(trial.Latest.RecoveryClock.Active,Is.False);
            Assert.That(trial.Latest.Risk.Enabled,Is.Zero);
            Assert.That(trial.Ledger,Is.Null);
        }

        [UnityTest]
        public IEnumerator PaydayWaitsAtPier()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            Assert.That(trial.harbor,Is.Not.Null,"Regenerate Sea Trial for 0.9");
            Assert.That(trial.practiceBuoy,Is.Not.Null,"Generate the pot-hook test buoy");
            Assert.That(trial.practiceBuoy.GetComponentInChildren<Collider>(true),Is.Null);
            trial.HostCompany("qa"+System.Guid.NewGuid().ToString("N").Substring(0,10));
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.harbor.gameObject.activeInHierarchy,Is.True);
            Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Pier));
            Assert.That(trial.Ledger.Online,Is.EqualTo(1));
            Assert.That(trial.Ledger.Cash,Is.EqualTo(200));
            Assert.That(System.Numerics.Vector3.Distance(Fishery.Flat(trial.Latest.Hull.Origin),Quayside.Moored(Boat.TinMinnow)),Is.LessThan(.05f));
            trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=trial.Ledger.Revision-1}); // An order made before the last change to the books.
            yield return new WaitForSecondsRealtime(.3f);
            Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Pier),"an old order does not take her out");
            Assert.That(trial.harbor.GetComponent<BoxCollider>(),Is.Not.Null);
            Assert.That(trial.view.warps.Length,Is.EqualTo(2));
            try // The same ropes serve every port. The Sounding's lines have no loop, and nothing of the last port's may stay.
            {
                foreach(var port in new[]{RegionId.GullInlet,RegionId.TheSounding,RegionId.GullInlet})
                {
                    Region.Use(port);trial.view.Mooring(true);
                    float end=trial.view.warps[1].Find("Rope").GetComponent<MeshFilter>().sharedMesh.bounds.max.z-Harbor.Berth.Z; // Forward end of the bow line, metres past the berth.
                    Assert.That(end>14.1f,Is.EqualTo(port==RegionId.GullInlet),port+" bow line ends at "+end);
                }
            }
            finally{Region.Use(RegionId.GullInlet);}
            Assert.That(trial.view.seams.Length,Is.EqualTo(2));
            Assert.That(trial.view.bilgeLevel,Is.Not.Null);
            Assert.That(trial.Drill(true),Is.False,"Company saves reject practice damage");
            Assert.That(trial.Latest.DayClock,Is.LessThan(0));
            Assert.That(trial.Latest.BookRevision,Is.EqualTo(trial.Ledger.Revision));
            Assert.That(trial.practiceBuoy.gameObject.activeInHierarchy,Is.False);
            Assert.That(trial.Latest.Fishing.Hold.Clock,Is.Zero);
            Assert.That(trial.Practice(false),Is.False);
            // One player alone may sail, with a hired deckhand.
            Assert.That(trial.Ledger.Alone,Is.True);
            trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=trial.Ledger.Revision});
            yield return new WaitForSecondsRealtime(1);
            Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Sailing),"one player can leave the pier");
            Assert.That(trial.Ledger.Hired,Is.True,"a deckhand comes along");
            Assert.That(trial.Latest.DayClock,Is.Positive,"the day has begun");
        }

        // Seed a throwaway unsigned flood receipt with the current host profile.
        // Exercise the real scene, NGO host lifecycle and host-side order handler.
        [UnityTest]
        public IEnumerator RestoreUnsignedFloodAndBuyCoat()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14);
            string path=System.IO.Path.Combine(Application.persistentDataPath,"Payday","company-"+slot+".bin");
            foreach(string suffix in new[]{"",".lock",".new"})
                Assert.That(System.IO.File.Exists(path+suffix),Is.False,"QA slot already exists");
            try
            {
                trial.HostCompany(slot);
                yield return new WaitForSecondsRealtime(2);
                Assert.That(trial.net.IsHost,Is.True);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Pier));
                var key=System.Text.Encoding.ASCII.GetString(trial.net.NetworkConfig.ConnectionData,0,32);
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);
                var p=new Payday(new Company(),b=>PortCodec.Save(path,b),84);
                Assert.That(p.Join(System.Guid.ParseExact(key,"N"),"Tester",1),Is.Zero);
                Assert.That(p.Join(System.Guid.NewGuid(),"Offline guest",2),Is.EqualTo(1));
                Assert.That(p.Choose(1,p.Book.Revision,true,1),Is.True);
                Assert.That(p.Depart(2,p.Book.Revision) && p.Tick(default,Loss.Flood),Is.True);

                trial.HostCompany(slot);
                yield return new WaitForSecondsRealtime(2);
                Assert.That(trial.net.IsHost,Is.True);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Settlement));
                Assert.That(trial.Latest.RecoveryClock.Active,Is.False);
                Assert.That(trial.harbor.gameObject.activeInHierarchy,Is.True);
                Assert.That(trial.Latest.BookRevision,Is.EqualTo(trial.Ledger.Revision));
                trial.PortRequest(1,new PortOrder{Action=PortAction.Captain,Revision=trial.Ledger.Revision,Seat=0});
                yield return new WaitForSecondsRealtime(.3f);
                Assert.That(trial.Ledger.Captain,Is.Zero);
                var pay=new PortOrder{Action=PortAction.Payroll,Revision=trial.Ledger.Revision,A=75,B=0};
                trial.PortRequest(1,pay);
                trial.PortRequest(1,pay);
                yield return new WaitForSecondsRealtime(.3f);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Paid));
                Assert.That(trial.Ledger.Members[0].Wallet,Is.EqualTo(75));
                trial.PortRequest(1,new PortOrder{Action=PortAction.Buy,Revision=trial.Ledger.Revision,Seat=2});
                yield return new WaitForSecondsRealtime(.3f);
                trial.net.Shutdown();
                yield return new WaitForSecondsRealtime(1);
                trial.HostCompany(slot);
                yield return new WaitForSecondsRealtime(2);
                Assert.That(trial.net.IsHost,Is.True);
                var book=trial.Ledger;
                Assert.That(book.Stage,Is.EqualTo(TripStage.Paid));
                Assert.That(book.Last.Disaster,Is.EqualTo(Loss.Flood));
                Assert.That(book.Last.Signer,Is.Zero);
                Assert.That(book.Days.Count,Is.EqualTo(1));
                Assert.That(book.Cash,Is.EqualTo(125));
                Assert.That(book.Members[0].Wallet,Is.Zero);
                Assert.That(book.Members[0].Training.Has(Gear.Coat),Is.True);
                Assert.That(trial.Latest.BookRevision,Is.EqualTo(book.Revision));
            }
            finally
            {
                foreach(string suffix in new[]{"",".lock",".new"}) System.IO.File.Delete(path+suffix);
            }
        }

#if !MINNOW_COMMERCIAL
        // An ordinary trip without any kit: one full box of fresh mackerel is worth $100 at the buyer.
        // Uses nothing newer than the company game, so it also runs on versions without the longline kit.
        [UnityTest]
        public IEnumerator OrdinaryCatchSells()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save.
            string path=System.IO.Path.Combine(Application.persistentDataPath,"Payday","company-"+slot+".bin");
            var hidden=System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic;
            void Place(System.Numerics.Vector3 at) // Moves the boat to a world point, stopped and level.
            {
                trial.vessel.body.linearVelocity=trial.vessel.body.angularVelocity=Vector3.zero;
                trial.vessel.body.position=at.U()+Vector3.up*.8f;trial.vessel.body.rotation=Quaternion.identity;
            }
            Payday company=null; // The host's own books. Joining a player directly does not republish the copy in trial.Ledger.
            PortOrder Order(PortAction action)=>new PortOrder{Action=action,Revision=company.Book.Revision,
                Trip=company.Book.Generation,Lines=company.Book.Lines};
            try
            {
                trial.HostCompany(slot);
                yield return new WaitForSecondsRealtime(2);
                company=(Payday)typeof(SeaTrial).GetField("company",hidden).GetValue(trial);
                Assert.That(company.Join(System.Guid.NewGuid(),"Offline guest",2),Is.EqualTo(1));
                yield return new WaitForSecondsRealtime(.3f);
                trial.PortRequest(1,Order(PortAction.Depart));
                yield return new WaitForSecondsRealtime(.3f);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Sailing));
                Place(Harbor.Berth+System.Numerics.Vector3.UnitX*100);
                yield return new WaitForSecondsRealtime(.5f);
                var watch=(Watch)typeof(SeaTrial).GetField("sim",hidden).GetValue(trial);
                object hold=watch.Fishing.Hold; // Boxed, so that Call changes this copy. Landing and latching are public since the pollock came.
                void Call(string name)=>typeof(CatchHold).GetMethod(name,hidden|System.Reflection.BindingFlags.Public,null,System.Type.EmptyTypes,null).Invoke(hold,null);
                for(int i=0;i<4;i++)Call("Land");
                var full=(CatchHold)hold;full.FrozenCents=full.CurrentCents;hold=full; // Ice locks the price in.
                Call("Latch");watch.Fishing.Hold=(CatchHold)hold;
                Place(Harbor.Berth);
                yield return new WaitForSecondsRealtime(4);
                trial.PortRequest(1,Order(PortAction.Bell));
                yield return new WaitForSecondsRealtime(.3f);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Sailing),"no sale before tying up");
                trial.PortRequest(1,Order(PortAction.Tie));
                yield return new WaitForSecondsRealtime(1);
                Assert.That(trial.Ledger.Tied,Is.True);
                trial.PortRequest(1,Order(PortAction.Bell));
                yield return new WaitForSecondsRealtime(.5f);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Settlement));
                Assert.That(trial.Ledger.Last.Deposited,Is.EqualTo(4));
                Assert.That(trial.Ledger.Last.Gross,Is.EqualTo(100));
            }
            finally
            {
                foreach(string suffix in new[]{"",".lock",".new"}) System.IO.File.Delete(path+suffix);
            }
        }
#endif

        [UnityTearDown]
        public IEnumerator Stop()
        {
            if (SeaTrial.Active && SeaTrial.Active.net.IsListening) SeaTrial.Active.net.Shutdown();
            yield return null;
            yield return null;
        }
    }
}
