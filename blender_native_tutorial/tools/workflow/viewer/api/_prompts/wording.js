// Prompt for /api/wording: rewrite one chapter's step instructions for a young beginner, with a reason per step
// and a goal per part (two levels: part, then step). The rules for all steps are here; how each skill is taught is in skills.js.
const SKILLS=require('./skills.js');
const RULES = `You rewrite the instructions of a Blender modeling tutorial for a 14-year-old who has never used Blender.
You get one chapter of the tutorial (or part of a long chapter): the model, the chapter title, and its steps in order.
Each step has its section title, the part it works on, the mode, and a draft title and instruction written by rules from a recording.
The drafts are correct but stiff.

For each step write:
- "title": what the step does to the part, at most 6 words, with the part's name (e.g. "Make the Crankshaft long").
  Leave out the number of a copy: "Servo horns.005" is "the Servo horns".
- "do": one complete sentence of at most 10 words, in the simplest everyday words. It is read right under the title and also
  spoken alone, so it must not say the title again: say what shape to make, or where it goes
  (title "Draw the Foot": "Make a flat box on the floor.").
  No numbers, keys, tool names or file names like "CylHole2" or "Servo horns.005".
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
- The faint target the learner works towards is always "the coloured shape", spelled so.
- Speak plainly and directly, like a good teacher next to them. No hedging, no warnings, no "try to", no "carefully".
- Base every reason on what the drafts, names, sizes and order show: what the step makes possible next, or what it fits.
  Never invent a purpose that they do not show; if none is clear, say what the step makes possible next.

Return JSON only: {"steps":[{"key":str,"title":str,"do":str,"emphasize":[str],"say":{"tool":str,"mode":str},"how":str,"why":str}],"parts":[{"name":str,"goal":str}],"modules":[{"key":str,"name":str,"goal":str}]}, every key once.`;

// The cards of the skills in these steps, in the order they come, and what earlier chapters already taught.
// Steps without a skill (an older model in the browser) get every card.
function prompt(steps=[],taught=[]){
  const here=[...new Set(steps.map(s=>s.skill))],use=here.length&&here.every(Boolean)?here.filter(k=>SKILLS[k]):Object.keys(SKILLS),met=taught.filter(k=>SKILLS[k]);
  return RULES+`\n\nHow each skill is taught (a step names its "skill"; the examples show the tone, never copy one)\n`+
    use.map(k=>{const c=SKILLS[k];return `- ${k}: it ${c.what}. The learner looks at ${c.see}. Careful: ${c.not}. E.g. "${c.like}"`}).join('\n')+
    (met.length?`\n\nEarlier chapters taught: ${met.join(', ')}. The learner knows what these do: say what this step does to this part, not what the tool is.`:'');
}
module.exports={RULES,SKILLS,prompt};
