# The town

Your office as a town in a place you choose: an island in the sea, a cluster of islands, a city on
canals like Venice, a castle inside its walls, or a town in a forest. Every room is a building, every
department has its district of houses, the Brain is a fountain in the middle, and your agent's place
is the landmark: a lighthouse, a windmill, a bell tower, a castle keep or a watchtower.

![The town on an island at ten in the morning](screenshots/island-day.png)

It is the same office as the 3D look, with the same people at the same desks. While a room is quiet
its building is closed. When somebody in it works, walks out or talks, or somebody visits, the roof
lifts off and the walls drop so you can see the office inside. A few seconds after it goes quiet it
closes again.

![Research at work: its building is open, the others are closed](screenshots/island-handover.png)

![Inside Research while it works, the roof lifted and the walls down](screenshots/town-open.png)

## Where to find it

- **As your desktop:** Bento opens on the Town unless you chose another scene. Settings →
  Appearance → Scene changes it. A Zero opens on Aurora, and a small machine's own screen
  draws only the light scenes. After the update that made the Town the default, a browser
  that had chosen another scene is moved to the Town once, with a toast to keep the old one.
- **Tap what you see:** the Brain opens your memory, FILES opens the Files app, a name puts
  that agent in the prompt bar, and a room's card or its ground takes you inside it.
- **In the Office app:** ✎ Design → Look → "A town", then pick a Setting.
- **From a terminal:** `bento office setting canals` (or island, islands, castle, forest).

![A fresh browser opens on the Town](screenshots/town-default.png)

![After the update, a browser that had chosen Aurora is moved to the Town once, with Keep Aurora](screenshots/town-update-toast.png)

![Tapping THE BRAIN in the Town opens Profile on the Memory tab](screenshots/town-brain-opens-memory.png)

![The Town on a 390px phone, the default scene there too](screenshots/town-phone.png)

## Choose the place

| Setting | What you get |
|---|---|
| **Island** | One island in the sea, a railway round the coast, a lighthouse |
| **Islands** | Small white islands joined by footbridges, a ferry between them, a windmill |
| **Canal city** | A city on canals like Venice, stone bridges, gondolas, a bell tower |
| **Castle** | A town inside round walls and a moat, a gatehouse and drawbridge, the keep |
| **Forest** | Log cabins among pines by a river, a railway through the trees, a watchtower |

![The islands, joined by footbridges](screenshots/town-islands.png)

![The canal city in the afternoon](screenshots/town-canals.png)

![The castle town inside its walls and moat](screenshots/town-castle.png)

![The forest town by its river](screenshots/town-forest.png)

You can also say it in words. In the Office's Design, type "build a Venice like city" or "put us in a
castle" into Describe it, or ask your agent the same thing in chat. Either way it picks one of these
settings and the town is rebuilt. Your districts' houses and trees stay as you set them.

## What moves, and why

Nothing in the town moves for show.

- **Buildings open because something happens in them.** Work, a walk, a visit or a meeting opens a
  room's building. Looking into a room (tap its card, or the camera following the work) opens it too.
- **The carrier runs because work was handed over.** A train on the island, in the castle and in the
  forest, a ferry between the islands, a gondola on the canal. When one room hands work to another,
  it sets off from the first room's stop and goes to the other's. With nothing handed over it waits
  at your agent's stop.
- **Chimneys smoke because somebody is at work.** A district's houses smoke while one of its people is
  working, and stop when they stop. The engine steams while it carries work.
- **Windows light up at night.** So do the street lamps and your agent's landmark.
- **The water ripples, leaves move, gulls fly, the fountain plays and the windmill turns.** That's
  scenery, like the office pet. So is the weather.

## Time of day

The town is lit for the real time where you are. The clock in the bottom corner lets you drag it to
any hour, and **Now** takes it back to the real one. This is kept in your browser only, so it changes
nothing for anybody else and nothing your agents do.

![The island town at night, its windows and lighthouse lit](screenshots/island-night.png)

![The canal city at night, its windows lit](screenshots/town-canals-night.png)

## Weather

Beside the clock you can choose **Clear**, **Cloudy**, **Mist**, **Rain** or **Snow**. **Weather: auto**
changes a little from day to day and is never rain or snow by itself, so it can't be mistaken for a
forecast. Snow settles on the roofs and the ground, and rain darkens the paving. Your choice is kept
in this browser only.

![The castle town in falling snow, white on its roofs and walls](screenshots/town-snow.png)

![The canal city in the rain, its paving wet](screenshots/town-rain.png)

## Build it your way

In the Office, open ✎ Design. With the town look on you get:

- **Setting:** Island, Islands, Canal city, Castle or Forest.
- **Houses for each district.** Tap − or + to shrink or grow it, up to 12. Until you choose, a
  district has four houses and two more for each person in the department, so a bigger team is a
  bigger district.
- **Railway or boats on or off.**
- **Trees:** few, some or lots.

Houses are scenery. Who works where is still decided by the departments' people, which you set in
the same panel or in the Company panel.

![The town builder in the Office's Design panel](screenshots/island-builder.png)

Your agent can build it too ("make it a castle and plant lots of trees"), through the same settings.
Every change is a line in Permissions → Ledger, whoever made it.

## From a terminal

```
bento office setting                       # the settings, and which one is yours
bento office setting castle                # move the town (it turns the town look on)
bento office island                        # the districts and their houses
bento office island houses Sales 9         # grow a district (0 to 12)
bento office island train off              # no train or boats
bento office island trees lots             # few, some or lots
```

![bento office setting and bento office island in a terminal](screenshots/island-terminal.png)

A terminal shows the plan, not the picture.

## On a phone

The town fits a phone held upright, and every control is big enough for a finger: zoom, the whole
town, the clock, and the builder's − and + buttons.

![The islands on a phone held upright](screenshots/island-phone.png)

## What it costs

The land, houses, trees, walls and track are one mesh, the windows two more, the water one plane,
and each room's building three meshes so it can open. It draws from the Office's own loop: at most 30
frames a second while something moves, and none while it is covered or the tab is hidden. At rest
the water ripples at 12 frames a second on a real graphics card and 6 on software rendering, which
also gets no shadows.

Roofs, walls, stone, grass and water have their own surfaces, drawn by the graphics card. Measured with
software drawing they cost twice as much a frame, so a screen without a graphics card keeps the plain
ones and the plain sea, and costs what it did before (113 ms a frame against 112). It has no weather
to choose.
