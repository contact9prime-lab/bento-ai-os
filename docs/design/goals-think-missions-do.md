# Goals think, missions do

Agreed on 27 December 2026. Before this, the study, the brainstorm, the beliefs and the choice of what comes next sat on
the mission. The goal kept a plan and a number, so the two said the same thing twice and nobody could tell them apart.

| | What it is | What it holds |
|---|---|---|
| **Goal** | The one that thinks | What you want and how it's counted, the smaller goals on the way, the study, what Bento believes, the questions for you, the choice of what's next |
| **Smaller goal** | A part of the way, with a finish of its own | What shows it's done, its number and date when it has them, the missions sent out for it, what came of them |
| **Mission** | The one that does | One order: what to do, when it's done, what it may do. The work, what waits for your yes, and what it hands back |

## Rules

1. **A mission never changes direction.** It hands its work back, or says what is off. The goal decides.
2. **A goal can have several missions out at once**, up to three. The goal goes on thinking while they work.
3. **What a mission hands back is weighed by the goal**, against what was expected before it went out.
4. **A changed goal realigns its missions.** Each one carries on, changes, stops or is new. Nothing moves before your yes. A
   change that stops nothing, changes nothing being done and brings no new risk just happens, and you're told.
5. **A no puts the goal back** the way it was, because the way there was made for that goal.
6. **Your word wins.** A smaller goal you added or reworded stays until you agree to take it out.
7. **A mission can stand on its own**: a market summary every morning. It can join a goal later. Then the goal hears what each run
   brings back and can tell the mission what it needs. A goal can never rewrite or switch off a mission of your own; it lets go of it.

## Where it is kept

| What | Where |
|---|---|
| Goal | `goals` |
| Smaller goals | `goal_aims` (goalaims.py). The road on every page is read from here |
| The goal's thinking | `pursuits` and the tables beside it (pursuit.py and its family), one row to a goal |
| A mission of a goal | `pursuit_steps`, with the smaller goal it is for (goalmission.py) |
| A mission of its own | `flows`, and `goal_joins` when it feeds a goal |

The rows keep the names they had, so nothing that was done, learned or allowed is lost when a machine updates.
Permissions haven't moved either: every mission of a goal is a run of that goal's own flow, through its people and the gate.
