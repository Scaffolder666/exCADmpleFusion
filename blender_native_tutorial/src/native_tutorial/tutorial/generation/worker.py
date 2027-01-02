"""External Python worker for local STEP analysis and optional AI draft.

Requires cadquery in EXCAM_STEP_PYTHON. No Blender API or user scene writes.
Only geometry summaries and the user-entered context are sent to the Gemini API when Upload is requested.
"""
import argparse
import json
import math
import os
from pathlib import Path
import urllib.request
import urllib.error

def analyze(source,out):
    """Read any supported upload (STEP, IGES, FreeCAD, Blender) into one summary."""
    from . import model_readers
    summary,points,triangles=model_readers.read_model(source,os.environ.get('EXCAM_BLENDER'))
    out.mkdir(parents=True,exist_ok=True)
    (out/'geometry.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    if not points:raise ValueError('No tessellated geometry')
    size=summary['bounds_mm']['size']
    span=max(max(size),.001)
    # Optional target geometry for comparison. Normalize the longest axis
    # to four Blender units; preserve original millimetres in the summary.
    if len(points)<=60000 and len(triangles)<=60000:
        center=[(lo+hi)/2 for lo,hi in zip(summary['bounds_mm']['min'],summary['bounds_mm']['max'])]
        factor=4/span
        mesh={'vertices':[[round((p[i]-center[i])*factor,6) for i in range(3)] for p in points],
              'faces':[list(t) for t in triangles],
              'scale_mm_per_unit':span/4}
        (out/'reference.json').write_text(json.dumps(mesh,separators=(',',':')),encoding='utf8')
        summary['normalized_reference']={'longest_axis_blender_units':4,'mm_per_blender_unit':span/4}
        (out/'geometry.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    def project(p):
        x,y,z=p
        return ((x-y)*.7071,(x+y)*.4082-z*.8165,(x+y+z)*.57735)
    projected=[project(p) for p in points]
    x0=min(p[0] for p in projected);x1=max(p[0] for p in projected)
    y0=min(p[1] for p in projected);y1=max(p[1] for p in projected)
    scale=min(210/max(.001,x1-x0),120/max(.001,y1-y0))
    cx=(x0+x1)/2;cy=(y0+y1)/2
    polys=[]
    for tri in triangles:
        a,b,c=(projected[i] for i in tri)
        u=[b[j]-a[j] for j in range(3)];v=[c[j]-a[j] for j in range(3)]
        normal=u[0]*v[1]-u[1]*v[0]
        color='#9eb5c4' if normal>0 else '#6e899d'
        coords=' '.join(f'{120+(p[0]-cx)*scale:.1f},{70+(p[1]-cy)*scale:.1f}' for p in (a,b,c))
        polys.append(((a[2]+b[2]+c[2])/3,f'<polygon points="{coords}" fill="{color}" stroke="#516b7d" stroke-width=".25"/>'))
    # Thumbnail quality bounded; do not generate giant SVG documents.
    polys.sort(key=lambda p:p[0])
    if len(polys)>12000:polys=polys[::math.ceil(len(polys)/12000)]
    svg='<svg xmlns="http://www.w3.org/2000/svg" width="240" height="140" viewBox="0 0 240 140"><rect width="240" height="140" fill="#e7edf1"/>'+''.join(p[1] for p in polys)+'</svg>'
    (out/'preview.svg').write_text(svg,encoding='utf8')
    return summary

TEACHING_RULES="""You are a fabrication-aware design instructor generating an executable interactive Blender tutorial from STEP geometry and optional design/fabrication context.
CORE GOAL: explain how fabrication considerations influence design choices. Do not provide a general product-design lecture or invent a designer's intent. Use supplied fabrication process, material, machine limits and intended use when available. If absent, explicitly identify any assumed process and distinguish plausible implications from verified manufacturing constraints. Never infer exact machine limits, cost, strength, tolerance, material, printability or historical design intent from shape alone.
AUDIENCE: learners are novices who do not know Blender, as young as 14; write so a 14-year-old understands: use the simplest words and say nothing twice; plain, direct words, a Blender word explained the first time it appears, no hedging or warnings. they build alongside the teacher in their own Blender. The player breaks every step into single UI actions (Edit Mode from the mode menu, the toolbar tool, the select mode, the selection, the drag, and the operation's own actions: Add ▸ Mesh ▸ Cylinder, then its Radius/Depth, Rotation and Location in the Adjust Last Operation panel; Face ▸ Intersect (Boolean), then its Operation; scale or move along one axis at a time; Duplicate). For all_faces on Blender's default cube, explain that every face is already selected (orange); do not ask the learner to repeat that selection. For each remaining action the teacher first shows it and explains in one line what and why, then it is the learner's turn and the player waits until they have done it (the player writes these lines from the step fields below; do not write them in speech); it shows each kind of action until the learner has done it right once, and after that only names it (user decision 2027-01-02): do not teach again what an earlier step taught, and do not describe in words what the player points at. So keep every step ONE operation with its own selection, never several operations in one step, give exact args (the player checks the learner's result against them, in Blender units), and give every step a short tool name. Speech still carries the design reasoning; the player names each tool. Every step's title is shown on the card (never as 'Step 2 of 8'), so write it as a plain action a novice understands (e.g. 'Raise the back support'), at most 7 words, no tool names or jargon.
SPOKEN STEP LINES (script review 2026-12-10; the player speaks them in the action holds, then shows the action): every step has "intro" (at most 20 words: the design reason first, said before the step is shown, e.g. 'The phone needs something to lean on, so we raise a back support.'; do not preview or name a tool introduced later), "tool_intro" (at most 20 words, at the FIRST use of each tool only: what the tool does in plain words, e.g. 'It pulls a face out and builds new sides behind it.'; omit later) and, when the step selects part of the model, "select_say" (at most 20 words: which part we pick and why, e.g. 'I click the back strip on top; that is where the support grows from.'). The player introduces the mode before the tool; keep the design intro about the reason, the tool intro about what it lets us do, and name the tool once when showing where to click. Teach a concept the first time it is needed and never again in full (Replay explains it again). TALK LIKE A PERSON: never list keys or typed values ('S, X, 1.65, Enter' is forbidden), never say 'Your turn' or step numbers. For a drag, describe the visible handle and direction, then tell the learner to match the teacher's outline; do not invent a rough ratio or magnitude. Explain a design choice as a brief observation about the visible shape and what it lets the part do, in natural conversational words. Avoid lecture-like definitions, abstract headings such as 'Goal' or 'Decision', and stacking the rationale, operation and result into one paragraph. Keep necessary mode, selection and operation instructions explicit in their own short action prompts. The default action card stays compact. Keep the step's 'why' as distinct design/fabrication context, not a transcript of the spoken action. Reveal it at the completed modeling turn, where it can be related to the resulting geometry; do not repeat it at intermediate mode, tool or selection holds. If that turn has an authored illustration, reveal the illustration with the rationale, with the image as the primary visual and the caption as supporting text. Omit the optional control if no extra context exists.
TOOLS (the player builds tool cards itself from step fields; do NOT write TOOL-phase beats about tools): every tool gets a compact card naming it at its first use (basic transforms only then); Extrude/Subdivide get a quiet hint; Bevel, Inset and Boolean are explained ONCE, at their first use, by speaking that step's tool_why and inviting the learner to try it. So every step's tool_why (at most 18 words) must say WHY this operation suits this design decision compared with an alternative (e.g. why a Boolean cutter instead of modeling faces, why a bevel instead of reshaping the profile) — never a definition of the tool.
TEXT BUDGET: learners watch and model at the same time, so keep every spoken step short; the decision title is shown in the timeline (keep decision titles to about 6 words).
TWO LENGTHS (the player picks one adaptively): every spoken beat has "speech", the DETAILED version (at most 30 words: the cause, its geometric consequence and the trade-off, in one or two short sentences), and "speech_short", the CONCISE version (at most 10 words: the same design point only, no new facts). The detailed one is spoken while the learner builds small turns or replays a turn; the concise one once they build whole decisions. Design beats are shown verbatim while spoken. Action-hold explanations stay off the default card; 'Tell me more' is reserved for distinct design/fabrication context, not a transcript of the action cue.
PROGRESSIVE DISCLOSURE: layer the information. (1) speech / speech_short: one essential, natural and conversational design point, shown while spoken; (2) "tip" (optional, CAD-specific tools only, at most 20 words: one accurate Blender technique) is shown only when the learner asks; "how" (exact values to reproduce the step, never spoken or shown as key lists) is a reference for the author; (3) additional step-specific design/fabrication reasoning belongs in "why" and is available at the completed modeling turn, not at every intermediate mode, tool or selection hold. If that turn has an authored illustration, reveal the illustration with the rationale, led by the image and supported by a short caption. It must add useful context rather than repeat an action cue. Extended reasoning is not a default card paragraph. Never pack tips, key sequences or full rationale into the default card.
TEACHER VOICE: write as an instructor designing the part live in Blender, speaking to a learner who models alongside ("we"). Follow the order a teacher uses: what we are making and what it must do; which fabrication condition or assumption shapes that; therefore which geometric decision we make; then we carry it out with a native operation. Function is stated only as the requirement a fabrication trade-off acts on, never as a separate design lecture.
Overview: 1–2 short sentences, at most 30 words, spoken right after the player's greeting ("Hi everyone! Today, let’s design a <title>."), so do not greet or repeat the title; talk like a person to a beginner. With base cube, say we start from Blender’s cube. Identify the purpose; state the fabrication context/assumption and the main fabrication-driven design goal(s). Do not list every operation.
DESIGNER VOICE: learners are designers. When the supplied context states design intent (how the object should look, feel or be used, e.g. "calm rounded forms", "holds a phone upright"), open each decision with that intent in everyday designer words, then the fabrication reason. Never invent intent the context does not state. Use plain words for fabrication effects ("corners lift off the bed", "needs support underneath", "the nozzle cannot draw a sharp inside corner") instead of engineering jargon ("thermal warping", "shrinkage stress", "tensile"). Decision titles name the design move in plain words (e.g. "Soft corners that print flat"), not a defect.
Chapter reasoning: open with the part's requirement (stated intent first, if any) in one clause, then the fabrication cause, geometric consequence and trade-off, labelled as an assumption where not supplied.
Say what really happens: turning a part with Rotate is "turn", never "spin" (Spin is another tool); a cylinder is solid (a "round bar", never a "tube"), the shape that cuts is the knife and is not itself cut out, rounding a few edges names how many ("Round these four edges."), never "all"; never say a file name such as Cube.001.
The player itself demonstrates Blender's mechanics in Blender's own look: entering Edit Mode from the mode menu, switching select mode with the Vertex/Edge/Face buttons, naming the select mode before every selection, selecting FIRST and then clicking the toolbar tool, how to use each tool with the mouse while its hand does it (Extrude: drag the yellow plus handle; Loop Cut: point at a side edge, click and slide; Bevel: once Segments in the tool's own bar, then drag the yellow handle; Inset: drag the yellow circle inward), dragging the Scale/Move handles one axis at a time (roughly: the learner's drag counts within about 15 %, so say roughly how far), with its hand on the real controls and, while the learner drags, a looping arrow showing which way, the modal header value and the Adjust Last Operation panel, and it frames the view at chapter starts. Before a part is moved into place, the player itself goes round the finished faces that part will rest on; do not describe that in words. A set of parts that comes again, only moved, is not made again: say that the same parts are needed once more and copy them together. It also shows WHERE each control is: a yellow frame on the real button in Blender's header or toolbar, or, when it cannot be sure of the learner's layout (another UI language, folded menus, add-ons, a narrow window), the whole header or toolbar plus the control's name. So never describe screen positions, colours or icon order in speech, caption, how or tip ('top-left', 'the yellow button', 'the third icon'); name controls only by Blender's English UI name, and keys only by Blender's default keymap. Do not narrate these mechanics; speech carries the design reasoning. Each beat's speech is shown verbatim in the on-screen card while it is spoken, so write it as readable on-screen text: one idea (speech at most 30 words, speech_short at most 10); caption is used only for silent beats.
SOURCE: geometry.source_format says where the model came from. geometry.features lists recognised holes (diameter), cylindrical bosses and fillets/rounds (radius) in mm. When geometry.history is present it is the REAL modeling order from the source (FreeCAD feature tree, or Blender modifier stacks): follow that order and those parameters as closely as the native whitelist allows, and say so; do not invent a different construction story. Without history, infer a plausible order and label it as inferred.
ILLUSTRATIONS: when a fabrication consequence is easier to see than to describe (e.g. an overhang that would need support, a too-thin wall, a tool radius left in a corner, build direction, part split vs one piece), you may add to ONE meaningful beat per decision "visual_prompt" (max 400 chars: a neutral technical illustration of that consequence, no text, no brand, no claim of measured results) and "image_caption" (max 160 chars, what to notice; mark assumptions). At most 4 per tutorial. They are rendered once now; during playback an available illustration is revealed with the step-specific rationale at the completed modeling turn, led by the image. Do not attach the same rationale to each intermediate action hold.
Organize chapters by manufacturing-related decisions (e.g., assembly/part consolidation, material use, accessibility, tool radius, stock dimensions, build direction, support/overhang, thickness/clearance, achievable detail). Choose only concerns supported by geometry and context. No generic comfort/aesthetics/function narration unless it creates a specific fabrication trade-off.
HUMAN MODELING LOGIC (user request 2026-12-19): write the way a person who models explains it, in the order a person thinks: start a part from a simple shape, size it, put it in place, shape its details, then copy, mirror or cut it. Every step that starts a part names the part and what it starts from ('Add the Runner (a cylinder)', 'Start the Piston from a cylinder'), never a nameless 'Add a cube'; every chapter, section or turn title says which part it works on, so the tree of sections and the notes read the same. Each step makes three things clear, so give its fields exactly: what is selected (vertex, edge, face or the whole object, and the mode), the command (its key or menu path and the value typed, with the same value and unit as the step's own text: spoken = shown), and the view that shows the change best (across a move or scale, along a rotation axis, straight at an inset face, from below for a face that points down). The player shows these as small pictures beside the step's big picture, so speech still never lists keys.
WHOLE FIRST, THEN DETAIL (user decision 2026-12-18, how a designer works, like an architect who settles structure and space before the grid and the interior): in a project of several parts, chapters are design stages across the whole model, not one part after another: Layout (block out the big volumes and where they sit), Main forms (shape the big parts), Repeats and cuts (copies, mirrors, arrays, Booleans), Components (the smaller parts), Details (bevels, smoothing); name a chapter by its stage and the group it works on, e.g. 'Layout · Engine block'. A part's own operations keep their order, and a copy, join or modifier stays after the operations of the part it reads.
Separate routine implementation operations from meaningful teaching moments. Every operation must be executable and visibly demonstrated with tool, selected geometry and parameters. The player synthesizes selection and drag gestures from native operation results; do NOT invent recorded mouse coordinates or arbitrary code. Most routine operations should run silently without spotlight, callout, camera jump or Next. Use at most 1–2 spoken teaching beats and at most one first-visit confirmation per chapter, only when a fabrication constraint materially changes a decision. Explain the cause, geometric consequence and relevant trade-off in natural concise sentences (one idea per beat: speech at most 30 words, speech_short at most 10; learners must follow it while watching). Show the relevant geometry before the operation, or the result after it. No repetition of tool names, shortcut instructions or the chapter rationale in speech unless necessary for understanding. Chapters without meaningful fabrication reasoning should not be invented; group their routine actions into adjacent real decisions.
"""

BUILD_RULES="""Return JSON only, format "excadmple.native-ops.v1", title, description, overview, base {"kind":"cube"} or {"kind":"plane"}, decisions array and steps array (at least 1, no upper limit: as many as the design needs, one operation each; complex parts often need 40–80 or more). Each decision has id, title (fabrication-driven goal), reasoning (concise fabrication-to-geometry explanation, with assumptions or checks, max 1800 characters), source "ai-inferred" or "context-supported", step_ids (ordered operation IDs), script (ordered teaching beats). Decisions must partition all steps exactly once in execution order. Each teaching beat has step_id, phase, target, title, caption (max 250 chars), speech (detailed, at most 30 words), speech_short (concise, at most 10 words), confirm (boolean). Legal phase/target pairs: TOOL/tool or overview, SELECT/geometry or overview, OPERATE/geometry, PARAMETER/result, WHY/result or overview. Only include meaningful design beats (normally SELECT/geometry before a change or WHY/result after it), ordered by step and phase, at most one per phase. Each decision needs at least one spoken fabrication explanation. Every step has unique id,title,tool (Blender's exact UI name, e.g. "Extrude Region", "Inset Faces", "Bevel", "Move"),shortcut (Blender's default key, or "" when there is none),mode "EDIT_MESH",select,operator,args,duration (2–120 seconds),intro,tool_why,how (max 200 chars), tool_intro (first use of each tool), select_say (when the step selects part of the model) and optional tip. teaching {"emphasis":"key" or "routine","focus":"detail" or "overview"}. Use short 2–5 second durations for routine steps. 
BUILDING THE SHAPE: reproduce the uploaded geometry and its recognised features as closely as possible; every feature in geometry.features (holes, bosses, fillets) and every history entry should appear, or be named in the description as simplified. Prefer: round holes / bosses = mesh.primitive_cylinder_add (select "keep" not needed for adding) then mesh.intersect_boolean {"operation":"DIFFERENCE"} (or UNION) with select "keep", because a just-added primitive stays selected and acts as the cutter; fillets/rounds/chamfers = mesh.bevel with offset and segments on the right edges; tapers/drafts = transform.resize on a selected face; revolved parts = mesh.spin; shells = mesh.solidify or inset+extrude; repeated features = repeat the steps. Use "keep" to act on exactly what the previous step left selected.
Shorthand operations (still supported):
mesh.extrude_region_move {"distance":number} (global Z);
mesh.bevel {"offset":positive number,"segments":integer 1–16};
mesh.inset {"thickness":positive number,"depth":number};
transform.translate {"value":[x,y,z]};
transform.rotate {"angle":radians,"orient_axis":"X" or "Y" or "Z"};
transform.resize {"value":[x,y,z]};
mesh.subdivide {"number_cuts":integer 1–4};
mesh.intersect_boolean {"cutter_center":[x,y,z],"cutter_size":[x,y,z],"operation":"DIFFERENCE" or "UNION" or "INTERSECT"} (closed cube operand; the player shows the cutter cube being added with Shift+A first, then the cut, so place and size it meaningfully).
Selectors: keep,top_face,bottom_face,front_face,back_face,left_face,right_face,all_faces,all_verts,all_edges,highest_edges. Cube and plane start at size 2. Use normalized target geometry with longest axis 4 Blender units; do not treat normalized dimensions as real manufacturing units. If plausible reconstruction is unsupported, return description explaining limitation and steps as an empty array. Never claim exact geometry correspondence or fabricate a manufacturing analysis."""

COMPUTED_RULES="""THE SHAPE IS ALREADY BUILT: the program computed every native operation exactly from the uploaded B-rep, in the order a Blender modeler works where it can (a floor plan scaled and extruded up, Bevel on the real edges, the wall made by Inset then Extrude down, ONE cutter copied with Shift+D and a single Boolean for repeated holes, slots or windows; a grid is copied a row at a time, and a row doubles by selecting every cutter so far and pressing Shift+D again); other shapes use stock block and cut/add envelopes. You do NOT write steps, operators, args or selections and must not change their order. You receive computed_groups: each group is one feature (its measured operations in mm, positions in the part's coordinates) with its step_ids. Interpret what each feature is (cavity, boss, rib, fillet, vent slot, countersunk hole...) from the measurements, geometry.features and context.
Return JSON only: {"title","description","overview","groups":{group id:{"title" (a noun phrase naming what the feature is, at most 6 words, e.g. 'Inner recess', 'Left gusset rib', 'M5 screw hole'; never a verb such as 'Carve the recess': the player writes 'Add a cube for the inner recess'),"tool_why" (at most 18 words, why this operation suits this feature compared with an alternative),"tip" (optional, at most 20 words, one accurate Blender technique)}},"decisions":[{"title","reasoning","source" ("ai-inferred" or "context-supported"),"groups":[group ids in the given order],"script":[beats]}]}.
Decisions take consecutive groups in the given order and together cover every group once; repeated features (several holes or slots) belong in one decision; explain why one cutter plus copies beats modeling each one. Prefer 3–6 decisions. Script beats use step_id from that decision's groups, normally the Boolean, Bevel or Inset step that makes the feature visible, with "phase" and "target" exactly as above (target is the word "geometry", "result", "overview" or "tool", never a group id; normally SELECT/geometry before a change or WHY/result after it), title, caption (max 250 chars), speech (detailed: one idea, at most 30 words), speech_short (concise: the same idea, at most 10 words), confirm (boolean), and optional visual_prompt/image_caption as described under ILLUSTRATIONS. Never claim measurements that are not in the data.
KEY GEOMETRY: key_geometry lists what the program measured on the part for its fabrication process (process_source "context" = named in the context, "assumed" = not named, 3D printing assumed). Each finding names its group and step_id. For every finding with flagged true, the decision holding that group must have a WHY/result beat on that step_id that states the measured value and its consequence in the learner's terms; if process_source is "assumed", say once that this assumes 3D printing. Findings with flagged false are context: mention one only where it explains a design choice. Use only the numbers given in key_geometry; never estimate other thicknesses, angles, weights or forces."""


def key_geometry_for(out,lesson,context,summary):
    """Measured fabrication-critical geometry, tied to build steps (2026-12-06). None when unavailable."""
    try:
        from . import key_geometry
        ref=json.loads((out/'reference.json').read_text(encoding='utf8'))
    except (ImportError,OSError,ValueError):
        return None
    b=summary['bounds_mm'];s=ref['scale_mm_per_unit']
    center=[(lo+hi)/2 for lo,hi in zip(b['min'],b['max'])]
    points=[[v[i]*s+center[i] for i in range(3)] for v in ref['vertices']]
    return key_geometry.analyze(points,ref['faces'],lesson,context,summary.get('volume_mm3'))


def explain_computed(summary,context,lesson,out,token):
    """AI writes chapters and explanations for program-computed steps."""
    from . import computed_lesson
    groups=computed_lesson.describe_groups(lesson)
    key=key_geometry_for(out,lesson,context,summary)
    content={'geometry':summary,'optional_context':context,'computed_groups':groups}
    if key:
        from . import key_geometry
        content['key_geometry']=key_geometry.prompt_findings(key)
    reply=_gemini_json(TEACHING_RULES+COMPUTED_RULES,content,token)
    merged=computed_lesson.merge(lesson,reply,key)
    (out/'draft.json').write_text(json.dumps(reply,ensure_ascii=False,indent=2),encoding='utf8')
    made,problems=render_illustrations(merged,out,token)
    for d in merged['decisions']:
        for beat in d['script']:
            beat.pop('visual_prompt',None)
            if 'image' not in beat:beat.pop('image_caption',None)
    (out/'candidate.json').write_text(json.dumps(merged,ensure_ascii=False,indent=2),encoding='utf8')
    note=f' {made} illustration(s) prepared.' if made else ''
    simplified=len(lesson.get('simplified',[]))
    if simplified:note+=f' {simplified} tiny region(s) simplified.'
    return {'status':'draft','message':f"{len(lesson['steps'])} steps computed from the model geometry; AI wrote the explanations."+note}


def _gemini_json(system,content,token):
    model=os.environ.get('EXCAM_GEMINI_MODEL','gemini-3.8-flash').strip()
    import re
    if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]+',model):raise ValueError('Invalid Gemini model identifier')
    endpoint='https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent'
    payload={'systemInstruction':{'parts':[{'text':system}]},
             'contents':[{'role':'user','parts':[{'text':json.dumps(content)}]}],
             'generationConfig':{'responseMimeType':'application/json','maxOutputTokens':32000}}
    headers={'Content-Type':'application/json','x-goog-api-key':token}
    problem=''
    for attempt in range(2):
        req=urllib.request.Request(endpoint,data=json.dumps(payload).encode(),headers=headers,method='POST')
        try:
            with urllib.request.urlopen(req,timeout=300) as res:response=json.load(res)
        except urllib.error.HTTPError as exc:
            raise RuntimeError('Gemini API request failed (HTTP '+str(exc.code)+'). Check key, quota and model access.') from None
        candidates=response.get('candidates',[])
        if not candidates:problem='Gemini returned no tutorial candidate';continue
        parts=candidates[0].get('content',{}).get('parts',[])
        try:
            reply=json.loads(''.join(p.get('text','') for p in parts if not p.get('thought')))
            if isinstance(reply,dict):return reply
            problem='Reply was not a JSON object'
        except ValueError as exc:
            problem='Incomplete reply ('+str(candidates[0].get('finishReason',''))+'): '+str(exc)[:120]
    raise ValueError(problem)


def ai_draft(summary,context,out):
    token=os.environ.get('GEMINI_API_KEY','').strip()
    if not token:raise ValueError('Gemini API key not configured.')
    model=os.environ.get('EXCAM_GEMINI_MODEL','gemini-3.8-flash').strip()
    import re
    if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]+',model):raise ValueError('Invalid Gemini model identifier')
    endpoint='https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent'
    system=TEACHING_RULES+BUILD_RULES
    system+=catalog_prompt()
    payload={'systemInstruction':{'parts':[{'text':system}]},
             'contents':[{'role':'user','parts':[{'text':json.dumps({'geometry':summary,'optional_context':context})}]}],
             'generationConfig':{'responseMimeType':'application/json','maxOutputTokens':32000}}
    headers={'Content-Type':'application/json','x-goog-api-key':token}
    draft=None;problem=''
    for attempt in range(2):
        # A reply cut off mid-JSON (length limit) is retried once, not fatal.
        req=urllib.request.Request(endpoint,data=json.dumps(payload).encode(),headers=headers,method='POST')
        try:
            with urllib.request.urlopen(req,timeout=300) as res:response=json.load(res)
        except urllib.error.HTTPError as exc:
            raise RuntimeError('Gemini API request failed (HTTP '+str(exc.code)+'). Check key, quota and model access.') from None
        candidates=response.get('candidates',[])
        if not candidates:problem='Gemini returned no tutorial candidate';continue
        parts=candidates[0].get('content',{}).get('parts',[])
        try:
            draft=json.loads(''.join(p.get('text','') for p in parts if not p.get('thought')));break
        except ValueError as exc:
            problem='Incomplete reply ('+str(candidates[0].get('finishReason',''))+'): '+str(exc)[:120]
    if draft is None:raise ValueError(problem)
    if not isinstance(draft,dict) or not isinstance(draft.get('steps'),list):
        raise ValueError('Model response did not contain a structured tutorial draft')
    normalize_draft(draft)
    (out/'draft.json').write_text(json.dumps(draft,ensure_ascii=False,indent=2),encoding='utf8')
    if not draft['steps']:
        return {'status':'draft','message':str(draft.get('description','Model cannot be reconstructed using supported tools.'))[:600]}
    made,problems=render_illustrations(draft,out,token)
    if draft['steps']:
        (out/'candidate.json').write_text(json.dumps(draft,ensure_ascii=False,indent=2),encoding='utf8')
    note=f' {made} illustration(s) prepared.' if made else ''
    if problems:note+=' Some illustrations were skipped.'
    return {'status':'draft','message':'AI draft saved. Geometry correspondence is not verified.'+note}

def catalog_prompt():
    """Blender's own verified tool catalog, as compact text for the planner."""
    path=Path(__file__).resolve().parents[1]/'tool_catalog.json'
    if not path.is_file():
        return ''
    catalog=json.loads(path.read_text(encoding='utf8'))
    lines=['','VERIFIED BLENDER TOOL CATALOG (Blender '+catalog.get('blender_version','')+'): any of these may be used as "operator" with "args" using ONLY the listed parameter names (omit a parameter to keep Blender\'s default). All run in Edit Mode on the current selection.']
    for name,tool in sorted(catalog['tools'].items()):
        params=[]
        # Sizes and choices first; true/false flags last (they rarely shape a part).
        for key,spec in sorted(tool['params'].items(),key=lambda kv:kv[1]['type']=='boolean'):
            kind=spec['type']
            if kind=='enum':desc='|'.join(spec.get('items',[])[:6])
            elif kind in ('float','int'):
                desc=kind+(f"[{spec['length']}]" if spec.get('length') else '')
                if spec.get('min',-1e6)>-1e6:desc+=f">={spec['min']:g}"
            else:desc=kind
            params.append(f'{key}:{desc}')
        lines.append(f"{name} ({tool['title']}): {tool['description'][:90]} | "+', '.join(params[:14]))
    return '\n'.join(lines)


def normalize_draft(draft):
    """Fill fields that have exactly one legal value, so a draft is not lost
    over an omission (validation still rejects anything substantive)."""
    draft.setdefault('format','excadmple.native-ops.v1')
    for step in draft.get('steps',[]):
        if isinstance(step,dict):step.setdefault('mode','EDIT_MESH')
    return draft


def _png_or_jpeg(data):
    return data[:8]==b'\x89PNG\r\n\x1a\n' or data[:3]==b'\xff\xd8\xff' or (data[:4]==b'RIFF' and data[8:12]==b'WEBP')


def render_illustrations(draft,out,token):
    """Render requested illustrations at generation time (never at playback).

    Failures are non-fatal: the beat simply has no picture. Images are labelled
    as AI-generated illustrations in the player."""
    import base64,re
    model=os.environ.get('EXCAM_GEMINI_IMAGE_MODEL','gemini-2.5-flash-image').strip()
    if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]+',model):return 0,['Invalid image model identifier']
    endpoint='https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent'
    made=0;problems=[]
    folder=out/'visuals'
    for d in draft.get('decisions',[]):
        for beat in d.get('script',[]) or []:
            prompt=str(beat.pop('visual_prompt','') or '').strip()[:400]
            if not prompt:continue
            if made>=4:continue
            style=('Clean neutral technical illustration for a fabrication design tutorial, light background, '
                   'simple shaded 3D or cross-section view, no text, no labels, no logos, no people. Show: ')
            payload={'contents':[{'role':'user','parts':[{'text':style+prompt}]}],
                     'generationConfig':{'responseModalities':['IMAGE']}}
            req=urllib.request.Request(endpoint,data=json.dumps(payload).encode(),
                                       headers={'Content-Type':'application/json','x-goog-api-key':token},method='POST')
            try:
                with urllib.request.urlopen(req,timeout=180) as res:response=json.load(res)
                parts=response.get('candidates',[{}])[0].get('content',{}).get('parts',[])
                blob=next((p['inlineData'] for p in parts if p.get('inlineData',{}).get('data')),None)
                data=base64.b64decode(blob['data']) if blob else b''
                if not data or not _png_or_jpeg(data) or len(data)>8_000_000:raise ValueError('no usable image returned')
                ext='png' if data[:4]==b'\x89PNG' else 'webp' if data[:4]==b'RIFF' else 'jpg'
                name=re.sub(r'[^A-Za-z0-9_-]','-',f"{d.get('id','d')}_{beat.get('step_id','s')}_{beat.get('phase','p')}")[:80]
                folder.mkdir(parents=True,exist_ok=True)
                (folder/(name+'.'+ext)).write_bytes(data)
                beat['image']='visuals/'+name+'.'+ext
                beat['image_source']='ai-generated'
                beat['image_caption']=str(beat.get('image_caption',''))[:200]
                made+=1
            except Exception as exc:
                beat.pop('image_caption',None)
                problems.append(str(exc)[:120])
    return made,problems


def compute_steps(source,out):
    """Exact build steps from a STEP B-rep, or None (then the AI plans the shape)."""
    if Path(source).suffix.lower() not in ('.step','.stp'):return None
    try:
        from . import decompose
        lesson,part,builder=decompose.decompose(str(source),Path(source).stem.replace('_',' ').title())
    except Exception as exc:
        (out/'computed_error.txt').write_text(repr(exc)[:2000],encoding='utf8')
        return None
    (out/'computed.json').write_text(json.dumps(lesson,indent=1),encoding='utf8')
    return lesson


def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--generate',action='store_true')
    args=p.parse_args(argv)
    out=args.directory
    try:
        summary=analyze(args.source,out)
        result={'status':'analyzed','message':'Model read ('+summary.get('source_format','')+').'}
        if args.generate:
            context=(out/'context.txt').read_text(encoding='utf8') if (out/'context.txt').exists() else ''
            lesson=compute_steps(args.source,out)
            if lesson:
                token=os.environ.get('GEMINI_API_KEY','').strip()
                if not token:raise ValueError('Gemini API key not configured.')
                result=explain_computed(summary,context,lesson,out,token)
            else:
                result=ai_draft(summary,context,out)
    except Exception as exc:
        result={'status':'error','message':str(exc)[:600]}
    (out/'result.json').write_text(json.dumps(result),encoding='utf8')

if __name__=='__main__':main()
