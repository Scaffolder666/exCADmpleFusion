// How each skill is taught, one card per skill (the same names as SKILLS in the service's modules.py). /api/wording gives the AI
// only the cards of the steps it is asked about, so a rule stands next to the step it is for.
// what: what the learner does with it; see: what they look at while doing it; not: what is easily said wrong; like: a good "do".
module.exports={
  start:{what:'puts a first simple shape where the part will be',see:'the place and the coloured shape to match',
    not:'Some drafts say where it is made: right where it goes, on a face and pushed in next, or on the floor beside the model and moved in next. Keep that place in "do" and "how". A cylinder is solid: write "round bar" (a thin one is a "disc"), never "tube" or "plate"',like:'Make a flat box on the floor.'},
  outline:{what:'goes round the shape from corner to corner, like a pencil on paper',see:'the next corner',
    not:'nothing is solid yet, so never say "make a box" or "pull a face"',like:'Draw around the side of the arm.'},
  pull:{what:'pulls a flat face out, so it gets thick',see:'the far edge of the coloured shape',not:'it does not move the part',like:'Pull the flat shape up until it is thick.'},
  inset:{what:'draws a smaller outline inside a face',see:'the even border that stays around it',not:'nothing gets deeper yet',like:'Draw a smaller ring inside the top.'},
  'turn round':{what:'sweeps half an outline once round a middle line, like clay on a wheel',see:'the middle line',not:'the part itself does not turn',like:'Sweep the half shape once around the middle line.'},
  round:{what:'takes the sharpness off edges',see:'the edges that are chosen',
    not:'a step with "edges" changes only that many: write "Round these four edges.", with the number as a word, never "all" or "every"',like:'Round these two edges.'},
  divide:{what:'adds lines to the shape, to have more places to grab',see:'the new line',not:'the shape looks the same afterwards',like:'Add a line around the middle of the arm.'},
  close:{what:'closes an outline, so it becomes a face',see:'the gap between the last corners',not:'it is not solid yet',like:'Fill the outline, so it becomes a face.'},
  sides:{what:'turns every face outward',see:'nothing changes to the eye',not:'do not promise that something will look different',like:'Turn all faces to the outside.'},
  cut:{what:'one shape takes its own form out of another',see:'the shape that cuts, and the hole it leaves',
    not:'write "cut", never "bevel" or "carve"; name the hole that is made, or say which shape cuts. That shape is the knife: it is not itself cut out or taken away',like:'Cut the slot with the small box.'},
  join:{what:'makes two shapes one',see:'the place where they touch',not:'nothing moves',like:'Make the arm and the ring one piece.'},
  intersect:{what:'keeps only what two shapes share',see:'the part where they overlap',not:'it does not cut a hole',like:'Keep only the middle, where both shapes meet.'},
  copy:{what:'makes one more of a finished shape',see:'where the copy goes',not:'do not teach again how the shape was made',like:'Make a second foot from the first one.'},
  repeat:{what:'makes the whole row, ring or other side at once',see:'how many there are and how far apart',not:'the copies follow the first one: never say they are drawn one by one',like:'Turn one pin into a neat row.'},
  thicken:{what:'gives a thin sheet some thickness',see:'the edge of the sheet',not:'it gets no longer or wider',like:'Give the thin plate some body.'},
  move:{what:'slides a part to its place',see:'the coloured shape it has to cover',not:'the size stays the same',like:'Slide the lid onto the box.'},
  rotate:{what:'turns a part to face another way',see:'the way the coloured shape faces',not:'write "turn" or "tip", never "spin"',like:'Tip it until it faces the front.'},
  scale:{what:'makes a part bigger or smaller, or longer one way',see:'the ends of the coloured shape',not:'the part stays where it is',like:'Stretch it until it reaches both ends.'},
  apply:{what:'makes a change stay for good',see:'nothing changes to the eye',not:'do not say that something new appears',like:'Keep the cut for good.'},
  given:{what:'shows a part that is there already',see:'where it sits',not:'the learner makes nothing here',like:'Look where the finished motor sits.'}};
