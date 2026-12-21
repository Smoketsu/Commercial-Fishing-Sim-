# Commercial crab fishing 2.0 • Northbound integration trial

Base `main` at `63bb880b5e11888643a5a9491e27a3d86512ccf5`. Test on an isolated Unity 6 HDRP project. This change adds a practice viewer and a portable host model. **The Unity agent still needs to bind live crew, water and transport.** Nothing is registered in Sea Trial, company saves, inventory or economy. No merge is requested.

## Check the recorded landing first

1. Copy Assets/Minnow with metadata into the test project using the repository setup. Keep the Input System enabled. Let the editor compile.
2. Choose **Minnow → Trials → Northbound 2.0 continuous haul** and enter Play. This creates an unsaved proxy scene. The red block marks a held brake. An amber guide means it is pulling. The latch flag turns amber when ready and green when secured.
3. **R** restarts the recorded controls. **2** starts a local pair on one keyboard. Hold **Space** at 9.24 s, pull **F** at 12.02 s, ease F at 13.06 s and release Space at 14.58 s to lower. Tap **E** once both sides are down, around 18.10 s. Use the viewer clock. The trial supports one brake and release per approach. R or 2 resets a miss.
4. Repeat with no guide pull and then with the brake almost one second late. Record rail contact, support state and whether both players can identify the useful braking point without the clock.

The scene uses primitive shapes, a hull-relative observer and a scripted wave. It starts 16 s into the full pickup simulation. The pickup inputs up to handoff are automated. The 400 kg pot and moving bridle advance continuously in a transverse section. The original offline movie's rain, mesh drainage, posed crew, detailed vessel and sound are presentation references. They are not bundled as runtime assets.

## Bind Northbound

Use [the separate R6 handoff](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/4eec647f884e97684e077bd8e1f5cfcc857d3646/Docs/Northbound/R6/README.md). Use a separate worktree for the model, run its unpacker and import the full GLB into the disposable test project. Hide the six reference crew and any static hanging pot, line or block that duplicates the moving rig. Drag the vessel's unscaled, transom-centred transform into **Hull** on the trial component before Play. This bypasses the proxy deck. An assigned ship keeps its own motion.

R6 retains the R5 station coordinates. Unity local axes are starboard, up, forward in metres. The table centre is (3.10, 0.85, 20.00), brake control (1.54, 1.19, 18.31), fixed line block (5.00, 2.94, 19.50). The prototype guide lead is (1.00, 1.28, 18.91). The trolley rises to U 5.25. The solver collapses the 0.50 m fore-aft difference between block and table. Check reach and clearance on R6. The extended trolley and guide are trial fittings.

## Connect two peers

- Use matching projects and the existing server authority pattern in CrewPeer. The base uses Motor.Dt of 0.02 s, NGO 2.4.4 and Unity Transport 2.5.2. SeaTrial selects protocol 17 or 19 under MINNOW_COMMERCIAL. This branch leaves those versions and the packet layout alone. Negotiate a matching test build before adding any new messages.
- Instantiate one **CrabHaulHost** on the server with a fresh positive generation per run, replay false. Use **Claim** for Brake and Guide. Supply the sender from the transport. Derive eligibility on the server from station reach, permissions and current crew state. Never accept eligibility or sender identity from a client. A zero lease means rejected.
- Send held states with monotonic sequences and the returned lease to **Input**. Keep refreshing both stations, including neutral states. Guide owns the latch action. Deliver latch edges reliably, check the result, and pass zero pull to latch. Call **Leave** on disconnect or lost eligibility. Call **Advance** once per host tick, even while paused. It runs twenty 1 ms substeps. Missing heartbeats pause this fixture after 15 ticks. A departed owner needs a new lease, and both owners must refresh. Pausing freezes the entire trial clock. Replace this with a live load hold before running an independently moving sea.
- Read **Read()** on the host. Set **External** before scene startup on each viewer and supply **Present(pose)** from the adapter. External mode leaves cameras to Sea Trial. Send an initial full pose on join, then interpolate timestamped hull-local positions only within the same generation and pot ID. Use **NewerThan** for motion after initialization. Replicate lease, pause, latch and reset changes reliably and separately because pause can change at the same tick. Clients never simulate contacts or decide a latch. The pose is a presentation record, not a checkpoint or an NGO wire format.
- Replace the prescribed Tilt, Lift and Surface together with actual hull motion and server Ocean.Height samples at the cage corners. Preserve the deck/world conversion once. Avoid applying the wave twice. The proxy has no crew impact, catch transaction, rack, save migration or full 3D rope collision implementation.

## Portable evidence and requested live results

From Tools/CrabPots run `dotnet run -c Release` with .NET 8. It creates local Lead.csv, Voyage.csv and Checks.txt. Add three seconds to the landing clock to compare with the viewer. The default run checks the transfer and compares the replay with a two-sender host loop, including duplicate, stale and unauthorized input, a disconnect, expiry and takeover.

| Recorded controls | Rail peak at 1 kHz | Outcome |
| --- | ---: | --- |
| Coordinated | 0 N | Touchdown 16.010 s, latched 18.101 s, 35 mm inboard |
| No guide | 22,229 N | Rail strike followed by seating |
| Brake 0.95 s later | 27,419 N | Rail strike, unsecured at 20 s |

These are simulated game loads. The 2 kHz comparison reproduced all three outcomes. Quantizing the manual brake to a 50 Hz tick shifted the pot by at most 9.2 mm from replay in the tested host loop. Unity compilation and live multiplayer remain unverified.

Start with two peers, then repeat with four and six, first locally and then at 100 ms RTT with 2% loss. Swap the host and client station roles. Try simultaneous claims, delayed motion after a reset, loss of the guide during braking and a late join mid-swing. Check matching pot IDs, all eight corner positions at matched ticks, rail strikes, stable seating and exactly one latch. Report build SHA, vessel revision, host and remote video, corrections, peak error, test conditions and any blocked cases in Docs/Integration-Reply-2.0-crab-pots.md on the test branch.
