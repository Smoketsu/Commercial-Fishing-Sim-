# Blue Heron B3 | Unity test handoff
> For B3.1 use [the six-player retest](BlueHeron-B31.md). Regenerate the scene and rebuild all six players before testing.

Branch `feature/1.4-blue-heron` builds a separate 18.5 m practice vessel. It has its own host, movement bounds, cargo inventory and test scene. No company save, purchases, quota, progression, or Sea Trial build list changes.

## Run in Unity

1. Use the repository installation steps with Unity 6000.0.58f1 and HDRP 17.0. Copy the complete branch version of Assets/Minnow into the test project, including the Art bundle, Core, Editor, Runtime and Tests subfolders. Keep the dependency pins in Tools/dependencies.json.
2. Run **Minnow → Blue Heron → Generate and open B3**. The generator saves Assets/MinnowGenerated/BlueHeron.unity and a dedicated player prefab, material, ocean settings and sky profile. It uses the existing HDRP water settings helper. Regenerating replaces that generated scene. Edit the source files for lasting changes.
3. Run the four HeronTests in Edit Mode. Enter Play Mode, choose a host exercise and use the [controls and routes](../Tools/Heron/Play.txt). In Unity, Esc leaves the session and the host alone controls weather. Exiting the host ends the trip.
4. For a second instance use **Minnow → Blue Heron → Build Windows practice**. Launch Build/BlueHeron/BlueHeron.exe and join the host's LAN IPv4 address on UDP 7784. Use 127.0.0.1 on one machine. Test only on a trusted LAN. The practice server has no account authentication or Steam lobby.
5. For batch builds use `-executeMethod Minnow.Editor.HeronBuilder.BuildWindows` on a Windows build worker in the Unity project. The offline player in Tools/Heron has a separate build process and cannot join a Unity session.

## Acceptance checks for the Unity agent

| Exercise | Expected |
| --- | --- |
| Fishing trip | Start at helm. Release wheel and reach stern. Set for 4 s, haul for 10 s, sort and process four 25 kg lots. Transfer two down the lift. The third stays in your hands until you return it or feed it. Stow below and use both exits. |
| Balanced and Port heavy | Identical storm timing and 1,200 kg of catch. Six closed racks keep all 48 boxes. Moving the weight to port produces a small static port list. |
| Missed latch | At about 10 s P3 swings open. At rest in the starting position six crates slip out, the bottom pair stay, and the crank takes a hit. A player in the path can change the result. Secure P3 early for the control case. Check brace, pickup, restack and crank repair. |
| Chute jam | Lock from deck. Set brake below. Interrupt and resume winding. Empty and inspect the chute, close it and reset. Return to release the deck lock. Try cycling auxiliary power by the diesel. |
| Two to six crew | Run helm and deck as a pair. Add winch, processing, transfer and engineer roles. Test crossing on stairs, an occupied ladder landing, two players using the last box, a mid-haul power interruption and a disconnect while carrying. Join during a spill and check positions and 1,200 kg on both peers. Reject a seventh seat. |

Record Editor errors, GPU and quality preset, camera clipping, first-person light levels in the hold, controls at 30/60/120 fps, packet loss and actual player count. Include exterior, wheelhouse, engine passage and P3 captures. Verify the original Sea Trial still generates and loads.

## Implementation and limits

- HeronWatch owns the 50 Hz game state. Movement uses the project Command, Buttons and Motor.Wish conventions. Positions are metres from the transom, with X starboard, Y up and Z forward. Station prompts depend on proximity. The host checks action, sequence and current reach. Snapshots carry the complete crew, machinery and cargo state at 25 Hz. No client movement prediction yet.
- HeronBundle reads the approved B3 geometry from BlueHeron.bytes. Gzip wraps a B3M1 stream of named triangle groups. Each group contains a byte-length ASCII name, float3 origin, int32 vertex count and 18-byte vertices (float3 position, signed normalized byte3 normal, sRGB byte3 colour). A zero name length ends the stream. The runtime reuses meshes for crates, gates and crew. Hull graphics and movement constraints are separate.
- This is a blockout. The ring and catch are a timed practice set. The two processing steps, diesel switch and chute are local stand-ins for full 1.1, 1.2 and 1.3 systems. Heavy seas use deterministic motion with cargo mass and heel, independent of the rendered water spectrum. Loose crates use bounded aisle physics. No open-water swimming, live fishing grounds, articulated crew animation or economy integration. The transparent windows and hatch transitions are simplified.
- Use `dotnet run --project Tools/Heron -- --test` for the four shared scenarios plus the geometry check. Run `dotnet run --project Tools/Checks` for the original regression suite. Editor compilation, HDRP visuals, Windows launch and multi-instance networking require separate verification.
- For solo play run `dotnet run --project Tools/Heron`. This .NET 8 process serves bundled Three.js and the model on loopback only. Close the process to stop. The Windows standalone command is `dotnet publish Tools/Heron -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -p:EnableCompressionInSingleFile=true -p:DebugType=None`. Include Play.txt, the Three.js MIT license from Player/LICENSE and .NET runtime notices when distributing.
