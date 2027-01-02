# Two deckhands at the receiving hatch

**Unity integration request** — Work only on `feature/loose-fish-deck-pushers` in an isolated Unity 6 HDRP checkout. Use a real host and guest. Leave main, the 1.1 rig, 1.2 practice and company saves alone. Record the tested SHA before committing results.

## Get aboard

1. Import Assets/Minnow with metadata in the shared FishingTrial project. Wait for a clean compile. Generate Sea Trial as usual, then select **Minnow → Deck spill → Generate two-player deck**. Generate twice to check repeatability. Open `Assets/MinnowGenerated/DeckSpill/DeckSpill.unity`. Check for one SpillDeck, one NetworkManager, one active camera, and no SeaTrial controller. The generator saves a copy before replacing anything.
2. Run Play Mode test `DeckSpillSmoke.HostSpillAndReset`. It needs the generated scene. Record skipped tests separately. Run **Minnow → Deck spill → Build Windows pair**. Use the same `Build/DeckSpill/Spill.exe` on both PCs. This is a standalone practice scene, UDP 7816, NGO protocol 2816, two seats, trusted LAN.
3. P1 chooses **Host deck**. P2 enters the host's IPv4 and selects **Join by IPv4**. The host has amber, the guest blue. Confirm each can see the other turn, walk, lift and lower independently. A third join should fail. If using two processes on one PC, unfocused windows intentionally release their controls. Record any scripted inputs and label those runs separately.
4. Turn on **F9** on the host for half-second log samples tagged `[Spill]`. Start recording both first-person views before opening the net. A guest shows the host tick of the last accepted snapshot. Use the run and tick to align captures.

| Input | Action |
| --- | --- |
| Mouse, WASD | Face and walk. The blade follows the body with a turn-rate limit. |
| Hold left mouse and walk | Lower the blade. Start behind the fish, move along the deck and steer inward. Release to lift before backing up. |
| F3 | Toggle the local overhead view. Movement remains relative to the deckhand. |
| Space on host | Start the selected release once. No fish arrive until this press. |
| H on host | Toggle the hatch when no fish are mid-drop. The orange cover blocks receipt. |
| F8 / left Shift+F8 on host | Fresh trawl run with 96 slots / missed brail with four. Resets both players and raises both blades. |
| Esc | Local menu. The host keeps simulating while a menu is open. |

## Run the pair

- **First take.** Both stand beside the grounded net. Press Space once. Let the spill run for two seconds. Take one side each, lower both blades outside the pile and walk forward together. Angle toward the striped lip. Lift, step around the strays, then sweep back across the opening. Verify both contact counters increase. They count solver contacts, not unique fish or player credit.
- **Repeat in F3.** Try a solo sweep, opposing pushes, a pass along each corner, a blade held up while crossing the pile and two blades meeting the same fish. Check that a miss stays loose. Check for tunnelling, fish jitter, clipped tools and camera obstruction. Keep the same run visible on both screens. Report controls that feel too slow or too slippery.
- **Block and recover.** F8, H, Space twice. Push onto the orange cover. Expect zero received and zero falling. Reopen, sweep in the remainder and try closing during a fall. Already falling fish must finish exactly once. At all times waiting + loose + falling + received must equal 96, or four after Shift+F8. Confirm the four-fish mode uses the same blades.
- **Network.** Disconnect blue under load, continue on amber, then rejoin. Check that the old blade has gone and the incoming player receives the ongoing pile. Test reset during a push, input loss over 240 ms, 100 ms RTT and 2% packet loss. No ghost pushes or packet from the old run should restore fish. Check for a link warning after 450 ms without a picture. Verify that both views agree on settled counts at the same host tick.
- **Regression.** Launch the original Sea Trial net practice and the original processing deck separately. Check their existing winch, hopper and tray flow. This drill must never award stock or revenue.

## Return to this branch

Write `Docs/Integration-Reply-Deck-Spill.md` with the tested SHA, Unity version, Editor vs standalone, human vs scripted seats and machine count, pass/fail/skip by case, Console errors, input delay, peak host physics time, frame times and allocation observations at full spill. Include a short host log and totals. Supply synchronized first-person footage for amber and blue plus an overhead replay from Unity. Show the first spill, both blades working at once, a second pass, and the final tally. Provide playable links if recordings are stored externally. Identify blockers explicitly. Do not merge.

## Implementation boundaries

- [SpillBed](../Assets/Minnow/Core/SpillBed.cs) accepts tagged loose fish from either origin in deck-local metres. Call TrySpill only for lots already owned by the source. Its last argument, `heap`, lets fish lie on each other. Only the Blue Heron's nets use it. On refusal retain custody and reconcile the lot and offset before retry. A slot stays allocated after receipt until the set ends. The demo uses one lot per run. Future production adapters need durable IDs and a transactional receiver before feeding processing or crediting inventory.
- [SpillTrial](../Assets/Minnow/Core/LooseFish/SpillTrial.cs) supplies the release, deck tilt, free walking, crew separation, control expiry and reset state. The roll is prescribed. Net compression and scoop placement are visual fixtures. Two contact lobes per fish resolve planar collisions and rotation at 100 Hz. A center inside the open rectangle commits the fish to an 18-tick drop. There is no vertical stacking, live hauling, rig deformation solver or collision between tools. The model deliberately caps one practice run at 96 fish.
- [SpillPeer](../Assets/Minnow/Runtime/SpillPeer.cs) uses the owning player's inputs only. The host advances at 50 Hz. [SpillFrame](../Assets/Minnow/Core/LooseFish/SpillFrame.cs) sends a complete picture every third tick, up to 722 payload bytes before transport overhead. Guests smooth presentation. Only the host decides receipts.
- Run `dotnet run -c Release --project Tools/DeckSpill` from the repository root. The standalone check uses repeatable inputs, no Unity scene or live sockets. On the development runner a single scripted pass received 16/96 without blades, 43/96 with amber and 49/96 with both, plus 4/4 in the scoop test. The 3,000-tick stress case ended with 10 received and 86 loose. The test checks closure, ownership, identity, malformed and delayed frames, expiry, reset and rejoin. These counts depend on release timing and the sweep. They are not targets for players.
