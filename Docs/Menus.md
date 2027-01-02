# Menus

How the menus look and work, and what each value in their code means. The first screen of the game has its own page, [Main menu](Main-Menu.md).

**Status:** every page has been opened and photographed in the Unity Editor at 1920 by 1080. The smooth edges of the tilted cards are newer and have not been seen in Unity, and no page has been seen in a release build.

## The rule for words

A menu shows names, numbers, warnings and buttons. A sentence is there only when it tells the player something they need at that moment. No line explains the line above it.

## The desk

It opens in port. The bar at the top has the tabs, **Walk the quay (Esc)**, the money and the button to leave.

| Tab | What it shows |
| --- | --- |
| Trip | Each job is a postcard of its place on a wooden table. The picked one is large. The line under it names the fish, the sales needed and the days. Its stamp is the real chart without depth numbers, with the dock and a ring around the ground where that fish gathers. A dashed line joins them when the boat can go straight there. Red labels warn of weather, sharks and missing gear. Click a small card to pick it. The captain can [pay for new offers](Contracts.md#pay-for-new-offers) with the button under the large card, which shows the price |
| Shop | A page with the [better gear for every boat](Upgrades.md), then one poster for each item, over the whole screen. The arrows at the sides turn the page. **<** on the first poster opens the page with better gear. The poster has the fish it brings in with their prices, and the price of the item. **Buy** asks once more before it spends money |
| Crew | A card with a photo of each player, their wallet and their rank |
| Training | Skills, boots, coat and reel, paid from your own wallet. Once you own one, its place sells the [better one](Upgrades.md) |
| Pay | The receipt of a day, and an envelope for each player. The captain writes the wages and both sign |

## The menu during a trip

**Esc** or **F1** opens it. The game keeps running behind it.

| Board | What it opens |
| --- | --- |
| Resume | Closes the menu |
| Keys | The keys for the boat and the gear you have now. **Change keys** opens the full list |
| Voice | Microphone, the level it needs, and the volume of each crewmate |
| Settings | View, motion, screen and sound |
| Practice | Drills and test controls. Only without a company |
| Leave game | Press twice. A host ends the game for everyone |

The host also sees the join code at the bottom left. Closing the menu saves the settings.

## Where the code is

| File | Job |
| --- | --- |
| `Core/MenuWords.cs` | Words that depend on the boat, gear or job, and what each item catches. Rules only, so they are tested without Unity |
| `Core/JobChart.cs` | Paints the chart of a job, depth numbers included, and picks its ground from the real schools. `digits`: the strokes of 0 to 9. `Write` draws one number, so the menu has only one picture to show each frame |
| `Runtime/PaperLook.cs` | The paper look of the desk: colors, letters, sheets, stamps, buttons |
| `Runtime/MenuLook.cs` | The navy look of the menu at sea, the settings and the small windows: panels, boards, switches, sliders |
| `Runtime/SeaTrial.Desk.cs` | The bar, the crew tab, and what the tabs share |
| `Runtime/SeaTrial.Jobs.cs`, `.Shop.cs`, `.Outfit.cs`, `.Wages.cs` | The trip, shop, training and pay tabs |
| `Runtime/SeaTrial.Mugshots.cs` | Photographs each player's crew member for their card |
| `Runtime/SeaTrial.Pause.cs` | The menu during a trip |
| `Runtime/SeaTrial.MainMenu.cs` | The panel beside the buoy and the list to change keys |
| `Runtime/CrewCreator.cs` | The window to dress your crew member |

## Values you may want to change

| Value | Meaning | Now |
| --- | --- | --- |
| `PageWide`, `PageHigh` in `SeaTrial.Desk.cs` | Size all pages are laid out for. The page grows with the screen, and a wider screen shows more around it | 1600 by 900 |
| `TopBar` in `SeaTrial.Desk.cs` | Height of the bar with the tabs, page units | 66 |
| `SaleSeconds` in `SeaTrial.Desk.cs` | How long H is held to sell | 0.85 s |
| `Lettering` in `MenuLook.cs` | The color to give words. A built game shows them darker than the Unity Editor does, and this evens it out. Use it for every new style with its own color | |
| `Snap` in `MenuLook.cs` | Moves an edge to a whole screen pixel, so no line shows where two pictures meet | |
| `Whole` in `PaperLook.cs` | Puts all four edges of a box on whole pixels, for every plain box and frame at the desk. Turned boxes stay as they are | |
| `Dot`, `Fade` in `PaperLook.cs` | The size of one screen pixel in page units, and the four strips that wide that hide the steps along the edges of turned boxes and pictures | 1 pixel |
| `top` in `PauseMenu` | Top of the page in the menu during a trip. Lower while there are warnings, so they stay readable above it | 40 |
| `Bar`, `bar` in `SeaTrial.TestMenu.cs` | Height of the yellow strip that opens the test tools, and where it is. At the desk it is at the bottom, so it never covers the tabs | 14 |
| `desk`, `ready` in `SeaTrial.TestMenu.cs` | Whether the desk is on screen, and whether a click on the strip opens the tools now | |
| `ClickGap` in `SeaTrial.Desk.cs` | After a press on the big button, a small postcard, **Buy** or a leave button, how long the next press on one of them is ignored. A double click must never sign, buy, leave or pick two jobs | 0.5 s |
| `beside` in `MainButton` | The note of the big button lies at its left instead of above it, so it never covers a postcard that can be pressed | on while picking a job |
| `finalAt` in `SeaTrial.Desk.cs` | When one of those buttons last took a press | |
| `leaveAsked` in `SeaTrial.Desk.cs` | When a leave button was pressed once. A second press within 4 s leaves | |
| `CardWide`, `CardHigh`, `SmallCard` in `SeaTrial.Jobs.cs` | Size of a postcard in page units, and how much smaller the ones that are not picked are | 1020 by 728, 0.46 |
| `StampWide`, `StampHigh` in `SeaTrial.Jobs.cs` | The page the chart on a stamp is drawn for. The stamp shows it at about a third of that | 360 by 452 |
| `SlipSide` in `SeaTrial.Jobs.cs` | How much of the chart behind the crew, training and pay tabs is covered at the right, page units | 440 |
| `seaChart`, `stampChart` in `SeaTrial.Jobs.cs` | The chart behind those tabs, and the one on the stamp. Both are drawn away from the main thread | |
| `AdWide`, `AdHigh` in `SeaTrial.Shop.cs` | Size of a poster in page units. It is larger than the page, so every screen shape is covered | 2240 by 1136 |
| `Upgrades` in `SeaTrial.Shop.cs` | The item that stands for the page with better gear in the list of pages | `Winch2` |
| `PaintOf` in `SeaTrial.Shop.cs` | Colors and letters of the price boxes on each poster | |
| Colors in `PaperLook` and `MenuLook` | Each has a comment that says where it is used | |
| `columns`, `line`, `title`, `gap` in `KeysPage` | Columns of the key list, height of one key and of a heading, and the space between groups, page units | 3, 34, 46, 18 |
| `pausePage` in `SeaTrial.Pause.cs` | The open page of the menu during a trip | Keys |

## The pictures

The posters are `MenuAd-<item>.jpg` in `Assets/Minnow/Runtime/Resources`, 3360 by 1704. `<item>` is the name in the `Installation` list. An item without one shows its name on plain paper. The fish are `MenuFish-<fish>.png`, named as in `MarketFish`, 400 by 200. The pollock is its painted model from `Marine/Art` seen from the side, and the Jonah crab is a drawing. Prices are never painted into a picture. The game writes them, so they cannot go out of date. With three fish on a poster, the box with their prices is drawn smaller, so it never touches the price of the item.

The postcards are `MenuCard-<place>.jpg`, 1536 by 960, and `<place>` is the name in the `RegionId` list. A place without one shows its name on plain paper. The lower right has to stay calm water, because the fish and the stamp lie on it. OpenAI's gpt-image-2.6-sunburst painted them on 23 December 2026 from pictures of the game's own harbors, and Noio Bay's on 2 January 2027. `MenuTable.jpg` is the table and `MenuStamp.png` the blank stamp.

The letters are Alfa Slab One, Barlow Condensed, Kalam, Lilita One and Nunito, all under the SIL Open Font License. Each license is beside its font.

## Tests

- **Without Unity:** `dotnet run -c Release --project Tools/Checks -- only Menu` checks the key list and what the posters say an item catches. `only Job` checks that the grounds on the chart hold the fish.
- **In Unity, Play Mode:** `MenuImages` opens every page and saves a picture of each to `Menus` in the program's temporary folder. A person has to look at them.
