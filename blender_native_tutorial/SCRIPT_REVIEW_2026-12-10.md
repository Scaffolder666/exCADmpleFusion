# Phone Stand script review with the user (2026-12-10)

Decisions from the step-by-step review (user answers, verbatim intent). The structural follow-up is recorded at the end; the detailed script/content pass remains outstanding.

## Rules that apply everywhere
- Talk like a person; never read key lists ("S, X, 1.65, Enter"). Shortcuts are not important; teach with the mouse (menus, toolbar, handles).
- Do not say "Your turn"; do not show "Step 1 of 8". Show the section's own name.
- Reason first, then the action ("so it won't tip over, it needs a wide, low base, like this" + show the result).
- Before using a mode or tool, say what it is for (e.g. what Edit Mode lets you do).
- One UI action at a time: the teacher's hand moves to the control and does it while speaking, then waits until the learner has done it, then the next action (e.g. wait for the learner to click Scale before showing the drag).
- The first time a concept appears, teach it (vertex / edge / face select).
- Focus the camera on what is being talked about (zoom to the cube at the start).
- If the learner has not acted for about 10 s, the teacher repeats the gesture with a short reminder.
- Select first, then pick the tool.
- Dragging: drag approximately; the teacher says roughly how far and why ("I dragged it to about … because the phone stand needs …"); no typed exact numbers.

## Section 1 (base), agreed order
1. Greeting: "Hi everyone! Today, let’s design a phone stand together. We’ll start from Blender’s cube and turn it into a stand you can 3D print: a wide base, a back that leans, a little lip to hold the phone, and a gap for the cable."
2. "Let’s start from the cube." Camera zooms to the cube.
3. Reason: "So the stand won’t tip over, it needs a wide, low base, like this." Show the teacher's see-through result.
4. "We’ll use the Scale tool to make it wide."
5. Explain Edit Mode (what it lets you do); hand clicks the mode menu, then Edit Mode; wait for the learner.
6. "Up here you choose what a click picks: a point, an edge, or a whole face. We want to change whole faces, so I click Face." Wait.
7. Select ▸ All (everything turns orange). Wait.
8. Hand clicks Scale in the toolbar. Wait for the learner's click.
9. Drag the red handle wider; say about how far and why. Wait.
10. Green handle: deeper. Wait.
11. Blue handle: flatter. Wait.

## Section 2 (Loop Cut)
1. Reason, specific: the back strip will stand up into the wall that supports the back of the phone; the front stays flat for the phone to rest on. "…like this" + see-through result, back strip highlighted.
2. "Loop Cut draws a line all the way around the shape and splits it."
3. Hand clicks Loop Cut in the toolbar. Wait.
4. One wait for: "When I point at a side edge, a yellow line shows where the cut will go. I click, slide it back about two-thirds of the way, and click again, because the back wall should be thin."
5. "Now the back strip is separate, so we can lift it up without moving the front."

## Section 3 (back wall), select first
1. "To hold your phone up, we need a wall at the back. We pull the back strip straight up, like this."
2. Hand clicks the back strip: "I click the back strip, so only it moves." Wait.
3. "Extrude pulls a face out and keeps it attached to the rest." Hand clicks Extrude Region. Wait.
4. Drag the yellow + handle up: "I pull it up to about twice the length of the base, tall enough for the phone to lean on." Wait.
5. "The wall grows from the base, so it stays one solid piece. That’s good for printing."

## Section 4 (lean), select first
1. "A phone standing straight up is hard to look at. If the wall leans back a little, the screen faces you, like this."
2. Hand clicks the top of the wall: "I only pick the top of the wall. The bottom stays put, so the wall tilts." Wait.
3. "The Move tool slides whatever is selected." Hand clicks Move. Wait.
4. Drag the green arrow back: "Just a little back, about 8 degrees, a comfortable angle to watch." Wait.
5. Keep the full print note: "About 8 degrees. If you print it, check in your slicer that the lean prints cleanly."

## Section 5 (bevel)
1. "The top edge of the wall is sharp where your hand and phone touch it. Let’s round it, like this."
2. "This time we need edges, so I click Edge." Wait.
3. "I click one edge, then hold Shift and click the others." Wait.
4. "Bevel turns a sharp edge into a rounded one." Hand clicks Bevel. Wait.
5. "I drag just a little, so the edge rounds slightly." Wait.
6. Adjust panel, Segments 4: "More segments make it smoother." Wait.
7. "A very small rounding might not show up in the print, so don’t make it too tiny."

## Section 6 (lip outline)
1. "To stop the phone sliding off, we add a small lip at the front. First we mark where it goes, like this."
2. "Back to faces." Hand clicks Face. Wait.
3. "I click the front face, where the phone rests." Wait.
4. "Inset draws a smaller face inside a face, with an even border." Hand clicks Inset. Wait.
5. "I drag inward a little. This inner face will become the lip." Wait.
6. "Leave enough room for your phone and its case."

## Section 7 (lip)
1. "Now we raise that inner face into a lip that holds the phone, like this."
2. Click the small face (if still selected: "it’s still selected", skip). Wait.
3. Hand clicks Extrude Region. Wait.
4. "I pull it up a little, enough to hold the phone but not so high it covers the buttons." Wait.
5. "Make sure the lip doesn’t cover your phone’s buttons or the charging plug."

## Section 8 (cable gap)
1. "Your charging cable needs a way in. We cut a gap through the front, like this."
2. "We cut it with a box, like a cookie cutter." Hand: Add menu, then Cube. Wait.
3. "The new box is selected on its own." Hand clicks Scale. Wait.
4-6. Red, green, blue handles one at a time: "narrow, about as wide as the cable plug" / "shorter front to back" / "taller, so it cuts all the way through". Wait after each.
7. Hand clicks Move. Wait.
8-9. Green arrow forward, blue arrow up: "I slide the box to the front edge, then lift it so it sits in the lip and base." Wait after each.
10. "A Boolean combines two shapes. Difference means: take the selected shape away from the rest. Only the box is selected, so the box is the cutter and the stand is what gets cut."
11. Hand: Face menu, then Intersect (Boolean); point at Difference in the Adjust panel: "Here it says Difference, which is what we want." Wait.

## Ending
"And we’re done! Before printing, measure your cable plug and check the gap fits." Camera turns around the finished stand; one sentence recapping the tools used: Scale, Loop Cut, Extrude, Move, Bevel, Inset, Boolean.

## Structural follow-up (2026-12-11)

The first code organization pass now groups tutorial logic by the shared sequence: orientation, design goals, target selection, modeling action, and verification/recovery. Presenter modules return view models and share semantic visual primitives. The previous `engine.py`, `op_actions.py`, and `turn_check.py` APIs remain available as compatibility entry points. The agreed detailed Phone Stand script is still a content task; this structural change does not claim that every agreed line or opening geometry label is already present. See `NATIVE_TUTORIAL_MODULES.md` for ownership and the next extraction stages.

## Visual phase and rationale follow-up (2026-12-11)
- Distinguish teacher demonstration from learner action through cursor, target spotlight/arrow, and phase colour. Do not label these states with “Watch” or “Your turn” text.
- Keep `why` as a useful optional layer, but show it at the completed modeling turn where it relates to the resulting geometry, not on every mode/tool/selection pause.
- When an authored illustration exists for that step, reveal it with `why`, with the image as the primary explanation and its caption as supporting text.
- Numeric modeling targets belong with the operation display, not inside the rationale paragraph.
