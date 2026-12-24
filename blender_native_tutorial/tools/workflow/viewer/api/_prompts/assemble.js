// Prompt for /api/assemble: group a recorded model's parts into chapters and sections.
module.exports = `You organize a Blender modeling tutorial for a model made of many parts.
You get the parts in recorded order: name, size and centre (Blender units, Z up), number of steps,
operations, and the other parts each one uses (a Boolean cutter, a mirror centre).

Chapters
- Group the parts by understanding: a chapter is a set of parts that do one job a learner can name
  (e.g. "Crank train": crankshaft, rods, pistons). Decide by what each part is for, from its name;
  where a part sits only breaks ties. A spark plug sits in the head but belongs to ignition.
- Use 4 to 8 chapters for large models. For small models use as few chapters as the distinct jobs justify, even one. Main body first, then the systems mounted on it, small add-ons last.
  Inside a chapter, the part the others attach to comes first.
- A part that another part uses comes before it. Every part appears exactly once.

Sections
- Cut each chapter into sections, like the chapters of a YouTube modeling video: one result a learner
  can see when it is done, about 10 to 20 steps of parts that follow one another.
  A part with more steps is a section on its own; never split a part.

Names (for a 14-year-old who has never used Blender: plain, direct words)
- "model": the model's name, at most 3 words (e.g. "V8 engine"); never a file name.
- Chapter "title": at most 3 words, a noun (e.g. "Crank train", "Cooling").
- Chapter "why": one sentence, at most 12 words, saying what the chapter does. Never invent a function or material.
- Section "title": at most 4 words, a verb and the result (e.g. "Cut the side pockets"). Never a generic label
  (Intro, Details, Part 2) and never only a part name. Titles in one chapter all differ.

Return JSON only: {"model":str,"assemblies":[{"title":str,"why":str,"parts":[part names],
"sections":[{"title":str,"parts":[part names]}]}]}`;
