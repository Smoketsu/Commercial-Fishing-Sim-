# Test menu

Lets a host try all of the company game quickly. It is in every build, including ones shared with friends, until it is switched off as described below.

## Use it

1. In the main menu choose **Practice → More**, fill in your name and a company name, then choose **Start or resume a test company**. Friends choose **Join a friend's test company** there. The ordinary **Join a crew** page cannot join a test company, or the other way round.
2. At the pier, click the yellow **TEST COMPANY** strip at the very bottom. Click it again to close the tools. Depart from the desk as usual. One player is enough.
3. At sea, press **F1**, then click the yellow strip.

| Where | What the host can do |
| --- | --- |
| Pier | Add company or wallet money. Own any boat gear for free, or take it away. Give everyone all personal gear and full training. Go to any day of contracts 1 to 8. Day 1 of a later contract opens its three offers. |
| Sea | Skip ahead to 15, 10, 5 or 2 minutes, or 10 seconds left. Choose calm, swell or storm, and the sky. Start a moving storm, a squall or two leaks. Send [sea junk](Sea-Junk.md) ahead of the boat. Put all its finds on the roof at once. Call [sharks](Sharks.md) to the net. Call the [kraken](Kraken.md) to the Blue Heron. Let the [pelicans](Pelicans.md) come at the next sale. Fill the ice chest and free pads with fresh mackerel, on Tin Minnow only. Run the boat aground on the first beach ahead. |

- Gear marked **books only** belongs to the company and appears in its accounts, but the boat has nothing to show or use for it yet. The LineKit, the Net and the Heron are really in the game. Only one of the two kits fits Tin Minnow's rail at a time. If the company owns both, signing a contract fits the one that catches its fish, and the captain can change it at the desk between days. After a reload in the middle of a trip the desk shows the kit that will be fitted, and the captain can change it before replaying the day. Without a pick, a mackerel contract keeps the newest kit. Neither fits the Heron, so owning her takes them off.
- Time only goes forward, because fish aboard remember when they were landed. Go to the same day again for a full 21 minutes.
- Going to a day replaces the earlier days with stand-ins that each sold a full chest. Money, gear and crew carry over.
- A lone tester gets the sales target for two players.

## What keeps real companies safe

- Test saves have their own folder, `Payday-Test`, and their own file mark. Neither kind of company opens or replaces the other's file, even if one is copied into the wrong folder.
- Only the host's own game can make these changes. No message exists that lets a guest ask for one.
- Every player in a test company sees a yellow **TEST COMPANY** strip across the screen. It is at the bottom at the desk, and at the top everywhere else.
- Prices are the same in both. A test company has its shop open from the first day. An ordinary company opens it after contract one.

## Remove it for a serious playthrough

In Unity, open **Project Settings → Player → Scripting Define Symbols**, add `MINNOW_NO_TEST_MENU`, and build again. Remove the word to bring the menu back.

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `MINNOW_NO_TEST_MENU` | Unity scripting define, off by default | Leaves the menu out of a build. |
| `TestProtocol` = 694 | `SeaTrial.cs` | Network version of test companies. Raise it whenever network data or the company report changes layout. |
| `testRequest` | `SeaTrial.Payday.cs` | True only while the test buttons are connecting. Picks the test folder and protocol. |
| `Company.Testing` | `Payday.cs` | The company is a test. Saved and sent to guests. Set only when it is created. |
| `Company.Start` | `Payday.cs` | Dollars the company began with, 200 in ordinary play. Added test money goes here so every later day still adds up. |
| `Company.Crewed`, `Company.Seats` | `Payday.cs` | Whether enough players are aboard to depart, and the crew size used for the target. |
| `Payday.TestContracts` | `TestCompany.cs` | Last contract the menu can go to, 8, the first with every region. The menu makes one button for each (`contracts` in `SeaTrial.TestMenu.cs`). |
| `Payday.TestCashLimit` | `TestCompany.cs` | Most money the menu gives, 1,000,000 dollars. |
| `CFYT` | `PortCodec.Commercial.cs` | First four bytes of a test save. |
| `RealFit` | `SeaTrial.Payday.cs` | Gear that is really in the game. The menu reads it through `TestMenu.Aboard`. Add an item when its model and controls join the company game. |

The rules are checked by the five `TestCompany` scenarios in `Tools/Checks`, and the scene by `TestMenuSmoke` in Play Mode.
