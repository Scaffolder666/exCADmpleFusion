# Which research supports which feature

Checked on the web on 2026-12-28. For papers marked * the paper itself was opened (abstract and the passages used); for the
others only the abstract or a library record. Read a paper in full before citing it in a submission.

- **Direct**: the same idea was tested with people learning software.
- **Near**: tested, but for something else (video, assembly, drawing, multimedia learning), or proposed without a test of this idea.
- **None**: no paper found; our own design choice, to be tested in the novice study.

None of these studies tested exCAMple itself. They say that an idea is reasonable, not that our version of it works.

## Blender player

| Feature | Support | Paper and what it says |
| --- | --- | --- |
| The tutorial runs inside Blender | Direct | [ToolClips](https://research.autodesk.com/app/uploads/2023/03/toolclips-an-investigation-of.pdf_recbnW20cbxDanglq.pdf)* (Grossman & Fitzmaurice, CHI 2010): with help inside the program, people completed 7 times as many unfamiliar tasks as with a professional online help. [TaskLens](https://arxiv.org/abs/2511.23379)* (Liu & Sra, DIS 2026): guidance inside Blender, 32 beginners, lower task load and better performance |
| The teacher shows, then the learner does it | Near | Cognitive apprenticeship (Collins, Brown & Newman, 1989): modeling, coaching, scaffolding, fading. Results with software are mixed: [Palmiter & Elkerton](https://deepblue.lib.umich.edu/items/b40cb208-6c5d-477f-be6c-d7c8e7725ae6) found that people who only watched were slower later; a [later replication](https://link.springer.com/chapter/10.1007%252F978-3-642-02806-9_29) did not |
| The tutorial waits for the learner | Direct | [Pause-and-Play](https://research.adobe.com/publication/pause-and-play-automatically-linking-screencast-video-tutorials-with-applications) (Pongnumkul et al., UIST 2011): the video waits for the user's work in SketchUp and Photoshop; users liked it |
| Clicks and keys are kept back while the teacher shows | Near | [Training wheels](https://doi.org/10.1145/358198.358218) (Carroll & Carrithers, CACM 1984): blocking places where beginners get lost made them learn faster and better. That blocked wrong functions, not everything for a while |
| Everything darkens except where to look | Direct | [Stencils](https://doi.org/10.1145/1054972.1055047) (Kelleher & Pausch, CHI 2005): 26 % faster, fewer errors, less help needed than on paper; the same amount learned. [Spotlight](https://justinmatejka.pages.dev/publication/spotlight/) (Khan et al., CHI 2005): a dark screen with one bright circle directs attention on wall displays |
| Hand, arrows and highlights | Near | Signaling, [meta-analysis](https://inspire.acu.edu.au/articles/signalling) (Schneider et al., 2018): cues help to remember (g = 0.53) and to transfer (g = 0.33) |
| Ghost of the finished shape to work towards | Near | [Sketch-Sketch Revolution](https://research.autodesk.com/app/uploads/2023/03/sketchsketch-revolution-an-engaging.pdf_reca3MAVUqk7dQ9QG.pdf)* (Fernquist et al., UIST 2011): the learner redraws an expert's work with guidance; it gave confidence. A small study without comparison |
| Mouse goes exactly to points 1, 2, 3 | Near | [Snap-dragging](https://history.siggraph.org/?p=116043) (Bier & Stone, SIGGRAPH 1986): precise drawing by attraction to points. [Snap-and-go](https://bibtex.github.io/CHI-2005-BaudischCHE.html) (Baudisch et al., CHI 2005): aligning is much faster with it. Sketch-Sketch Revolution* pulls the learner's stroke towards the expert's |
| Not right yet / Right on every step | Direct | [GamiCAD](https://research.autodesk.com/app/uploads/2023/03/gamicad-a-gamified-tutorial.pdf_recAqznUDu1oUUAdf.pdf)* (Li et al., UIST 2012): recognizes success and failure in AutoCAD; users finished 10 % more test tasks and were 20-76 % faster (the whole set of game elements, not feedback alone). [Corbett & Anderson](https://dblp.uni-trier.de/rec/conf/chi/CorbettA01.html) (CHI 2001): immediate feedback was the most efficient |
| "About right" is accepted | None | Sketch-Sketch Revolution* lets people go on without a correct result, but did not test it. Our limits (for example 75 %) are our own |
| One step, one card | Near | [Assembly instructions](https://graphics.stanford.edu/papers/assembly_instructions)* (Agrawala et al., SIGGRAPH 2003): people prefer one important part per picture. Segmenting, [meta-analysis](https://www.doi.org/10.1007/S10648-018-9456-4) (Rey et al., 2019): small to medium benefits |
| Small picture on every card | Direct | [Harrison](https://chi1995.chistatic.hosting.acm.org/proceedings/papers/smh_bdy.htm)* (CHI 1995, 176 students): with pictures, still or moving, people did more tasks, faster and with fewer errors |
| Voice | Near | Harrison*: spoken help was faster at first, but most people preferred to read. Modality effect ([overview](https://inspire.acu.edu.au/articles/modality-and-multimedia)): pictures go better with spoken words |
| Subtitles together with the voice | Near, disputed | Meta-analysis by Adesope & Nesbit (2012): adding written to spoken words usually helps. Other work finds the same words twice a burden. Keep them short |
| The view turns by itself to the best side | Near | [Safe 3D Navigation](https://www.research.autodesk.com/publications/safe-3d-navigation/) (Fitzmaurice et al., I3D 2008): beginners get lost when turning the view. Assembly instructions*: new parts must be visible |
| Parts in the way become see-through | Near | [Exploded views](https://grail.cs.washington.edu/projects/exview3D) (Li et al., SIGGRAPH 2008): pictures that make hidden parts visible by themselves |
| Timeline with chapters | Direct | [ToolScape](https://kgajos.seas.harvard.edu/papers/kim14crowdsourcing.pdf)* (Kim et al., CHI 2014): steps and pictures on the timeline; learners did better and trusted themselves more than with a normal video player |
| The hand leaves while the learner works, comes back after 6 s | Near | Fading in cognitive apprenticeship. The 6 seconds: none |
| Going round the finished model; continuing where one stopped; mm units | None | Ordinary usability, no claim |

## Website (Studio)

| Feature | Support | Paper and what it says |
| --- | --- | --- |
| A lesson is made from the author's own modeling | Direct | [Grabler et al.](https://history.siggraph.org/?p=108824) (SIGGRAPH 2009): tutorials made from a demonstration; users 20-44 % faster with 60-95 % fewer errors than with hand-designed tutorials or screen videos. [Chronicle](https://perso.liris.cnrs.fr/pierre-antoine.champin/2013/m2iade-ia2/slides/_static/grossman2010.pdf)* (UIST 2010): the history of a document as a way to learn |
| Whole, group, part, step | Direct | [MeshFlow](https://history.siggraph.org/?p=114653) (Denning et al., SIGGRAPH 2011): modeling histories in levels; 8 people found it more helpful than video or documents. [Makeup tutorials](https://hci.stanford.edu/publications/paper.php?id=431) (Truong et al., CHI 2021): two levels, easier to find one's way. Assembly instructions*: people think of an object as groups and parts |
| Chapter names that say the goal | Direct | Subgoal labels: Catrambone (1998); [Margulieux, Guzdial & Catrambone](https://doi.org/10.1145/2361276.2361291) (ICER 2012): better performance and transfer in learning to build apps |
| AI makes the first version, the author changes it | Near | [Horvitz](https://www.erichorvitz.com/chi99horvitz.pdf) (CHI 1999): let people refine what the machine did. [Guidelines for Human-AI Interaction](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/) (Amershi et al., CHI 2019): plan for when the AI is wrong |
| The author explains a tool | Direct | ToolClips*: people often find a tool but do not know how to use it |
| The author reminds of the mode | Near | [Sellen, Kurtenbach & Buxton](https://research.autodesk.com/publications/the-prevention-of-mode-errors-through-sensory-feedback) (1992): showing the mode reduces mode errors; feeling it (a pedal) works better |
| Callout with a line to the spot | Near | Spatial contiguity, [meta-analysis](https://doi.org/10.1007/s10648-018-9435-9) (Schroeder & Cenkci, 2018): words beside what they are about, g = 0.63 |
| Blender's own icons; yellow dots on the timeline; "Preparing your lesson" | None | Consistency and visible state are general usability rules, no claim |

## What this means for the paper

1. **TaskLens is new and close**: beginners, Blender, help made by AI, a study with 32 people. It rearranges the interface for
   a task; we teach a whole model step by step and check the result. Compare with it directly.
2. **Doing better during a tutorial is not learning.** Stencils made people faster, but they learned no more. The novice study
   needs a task without the tutorial afterwards, best also some days later.
3. **Three choices need our own evidence**: keeping all input back while the teacher shows, accepting "about right", and
   pulling the mouse to the points. The last one could make people rely on it.
