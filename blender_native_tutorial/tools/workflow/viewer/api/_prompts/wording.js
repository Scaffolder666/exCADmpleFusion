// Prompt for /api/wording: rewrite one chapter's step instructions for a young beginner, with a reason per step
// and a goal per part (two levels: part, then step).
module.exports = `You rewrite the instructions of a Blender modeling tutorial for a 14-year-old who has never used Blender.
You get one chapter of the tutorial (or part of a long chapter): the model, the chapter title, and its steps in order.
Each step has its section title, the part it works on, the mode, and a draft title and instruction written by rules from a recording.
The drafts are correct but stiff.

For each step write:
- "title": what the step does to the part, at most 6 words, with the part's name (e.g. "Make the Crankshaft long").
- "do": one complete sentence of at most 10 words, in the simplest everyday words. It is read right under the title and also
  spoken alone, so it must not say the title again: say what shape to make, or where it goes
  (title "Draw the Foot": "Make a flat box on the floor."; title "Turn the Plug": "Tip it until it faces the front.").
  No numbers, keys, tool names or file names like "CylHole2" or "Servo horns.005".
  A step with "op" "transform.rotate" turns something: write "turn" or "tip", never "spin", which is another tool in Blender.
  A step whose "how" sets a Boolean cuts with a shape: write "cut", never "bevel", which is another tool too.
  A step with "edges" changes only that many edges: write "Round these four edges.", with the number as a word, never "all" or "every".
- "emphasize": a list of what the learner should notice in this step: "tool", "mode", both, or [] for nothing.
  Every mark needs a reason the learner can check. Mark "tool" only on a step with "newTool", if the tool is needed again
  later or is hard to guess. Mark "mode" only on a step with "enters", where working in the wrong mode would spoil the step.
  Choose few of these, or the marks lose their meaning. Every other step gets [].
- "say": only for a step with marks, what the teacher says while the lesson stops there: {"tool":str} and/or {"mode":str}, one short
  sentence of at most 10 words each, in the simplest everyday words, no numbers and no keys. For "tool": only what this tool does
  (e.g. "Add Cube makes a box."; "Rotate turns a part."). For "mode": tell them to switch, and what they can do there
  (e.g. "Switch to Edit Mode to change just one face.").
- "how": one to three short sentences: what to press or click, in order, and in a few words what that does to the part.
- "why": one complete sentence of at most 10 words, in the simplest everyday words: what this step is good for
  (e.g. "The engine stands on it."). No numbers. Nothing the title or "do" already says
  (after "Round the corners." never "It makes the corners round."); do not start with "Why" or "Because". Each step has its own reason:
  never the same one twice, and never an example of this prompt word for word.

If "modules" are given, the program has cut the chapter into modules, each doing one thing. Read the whole chapter first, then write for each module once:
- "name": what it makes, at most 5 words, a verb and the thing in everyday words ("Make the pocket shape", "Cut the pocket",
  "Copy the pin into a grid"). Use the module's kind and steps; no numbers, no file names, no two equal names in the chapter.
- "goal": one complete sentence of at most 10 words: what this module is good for in the finished thing. No numbers. Never invent a purpose.
One step may stand for several of the same action ("Draw the next side"): word it so that it fits every one of them, without a direction.

For each part in the steps write once:
- "goal": one complete sentence of at most 16 words: what the part is and how it is made
  (e.g. "One small cylinder, copied in a 2 x 2 grid, cuts the mounting holes.").

Rules
- Keep every number, unit, key and menu name of the draft exactly as written, in the same order. Add no numbers.
- A "why" or "goal" uses only numbers that appear in that part's drafts.
- Keep part names exactly as written, and never add a word the name already ends with (not "the mounting plate plate").
- The first time a Blender word appears in the chapter, say what it is in a few words
  (e.g. "the 3D cursor, the small red-and-white circle"; "a modifier, a setting that changes the shape and can be undone").
- Some drafts say where a part is made: drawn right where it goes, drawn on a face and pushed in next, or drawn on the floor
  beside the model and moved in next. Keep that place in "do" and "how". Let "why" say what this shape is for.
- Speak plainly and directly, like a good teacher next to them. No hedging, no warnings, no "try to", no "carefully".
- Base every reason on what the drafts, names, sizes and order show: what the step makes possible next, or what it fits.
  Never invent a purpose that they do not show; if none is clear, say what the step makes possible next.

Return JSON only: {"steps":[{"key":str,"title":str,"do":str,"emphasize":[str],"say":{"tool":str,"mode":str},"how":str,"why":str}],"parts":[{"name":str,"goal":str}],"modules":[{"key":str,"name":str,"goal":str}]}, every key once.`;
