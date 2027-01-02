# Related Work

Draft chapter, 2026-12-28. Numbers in brackets point to the references at the end. Notes for us, not for the paper, are in the last section.

exCAMple turns a 3D model, together with the record of how it was built, into a lesson that a novice carries out inside Blender. We build on eight lines of work: why complex software is hard to learn, what kind of knowledge people gain from following steps, how support moves from demonstration to independent work, how instructions should look, how tutorials work inside an application, how a 3D interface can guide the hand and the eye, how tutorials can be generated, and how people share and reuse each other's work. We end with where exCAMple fits and what this work does not show.

## 1. Learning complex software

Learnability has many definitions and measures [[1]](#r1). For 3D software the difficulty is well documented. First-time users of Fusion 360 differed in how they looked for help, and many had trouble recognizing which help was relevant [[2]](#r2). Casual makers at 3D printing centers depended on the staff at almost every stage [[3]](#r3). More generally, people avoid manuals because they are hard to search and explain too little, and just as often ask a colleague or try things on their own [[5]](#r5). They mostly explore when they have a task, and they still often need support [[4]](#r4). Exploration also has a cost: older adults in one study took longer and repeated the same failed selections [[7]](#r7).

Knowing the commands is not enough either. Even experienced users often miss efficient strategies, because neither the task nor the tool suggests them [[6]](#r6), and CAD teaching has made a similar case for teaching expertise and not only commands [[10]](#r10). Such strategies can be taught. In a controlled study, freshmen learned efficient, general strategies in limited time without losing command knowledge; some strategies came from learning the commands alone, and others needed more practice than the course gave [[117]](#r117). A later CAD course went one step further, from learning CAD to using CAD in order to learn [[118]](#r118).

Help comes in several forms. Web tutorials serve people with an immediate goal, people who want to grow their skills, and novices who want to watch how an expert works [[8]](#r8). Other tools make trial and error safer [[9]](#r9). Assistants based on large language models can give step-by-step answers, but many users followed the answers word for word even when they were wrong [[11]](#r11).

**What we take from this.** Our lessons are built around one real model, run inside Blender, and show a way of working and not only a list of commands. AI helps to prepare a lesson, but a program checks the proposed steps before a learner sees them.

## 2. Procedural and conceptual knowledge

Learning a skill is often described as moving from knowing facts about it to being able to do it through practice [[12]](#r12). Knowing how and knowing why support each other: in mathematics, each one helps the other grow [[13]](#r13), [[14]](#r14). For devices, the role of a mental model of how the device works has been studied directly [[15]](#r15). Novices also tend to sort problems by how they look on the surface, while experts sort them by principle [[18]](#r18). A study of aquariums found something similar for complex systems: novices described mostly the parts they could see, while experts connected structure, behavior and function [[119]](#r119). Different kinds of knowledge need different kinds of instruction [[17]](#r17).

One way to understand a complex product is to take it apart. Product dissection is used for this in engineering courses, but real products are costly. In one study, virtual and physical dissection did not differ in what students learned, although physical dissection raised their confidence with electromechanical work more [[120]](#r120). Making something is not always better than being given it: building a device before studying it helped younger children on a later test, but not older ones [[122]](#r122).

This creates a real tension for step-by-step tutorials. A review of procedural instructions found a trade-off: specific steps help people perform well at first, while more general instructions, which ask for some problem solving, help learning and transfer [[16]](#r16). In the same way, good performance during practice is not a reliable sign of long-term learning [[19]](#r19).

**What we take from this.** exCAMple mainly teaches procedure. It adds a small amount of conceptual support: a sentence that gives the reason for a step, short explanations of tools, and chapters named after their goal. We do not claim that this produces conceptual understanding. Very detailed steps may even work against transfer, so learning has to be measured separately, on a new task without the tutorial.

## 3. From demonstration to independent work

Solving problems without guidance can use up the mental capacity that learning needs [[23]](#r23). Studying worked examples can take less time and lead to faster solutions on similar problems [[24]](#r24), and there are established principles for designing such examples [[25]](#r25). Labels that group steps by their purpose help learners form subgoals and solve new problems [[20]](#r20). They also helped novices who were learning to build mobile apps [[21]](#r21). Learners themselves can write such labels for how-to videos, at a quality close to the author's [[22]](#r22).

Support should also change over time. The idea of scaffolding comes from studies of tutoring [[28]](#r28). Cognitive apprenticeship places skills in real tasks and moves from modeling and coaching to independent work [[29]](#r29). Steps can be handed over to the learner one at a time [[26]](#r26), and support that helps novices may become a burden for people who know more [[27]](#r27). Taking worked-out steps away little by little helped with similar problems, but not reliably with quite different ones; adding questions about the principle behind each step helped with both [[112]](#r112). How much help to give, and when to hold it back, is an open problem that has been called the assistance dilemma [[113]](#r113). Practice is not a guarantee, however. A study of videos for software training did not find a clear benefit from adding practice [[30]](#r30). Pauses have a similar limit: a video that stopped by itself after each step improved how well students carried out a procedure, but not how much they recalled [[121]](#r121).

**What we take from this.** In each step of exCAMple the teacher demonstrates first and the learner then does the same step. Steps are grouped into chapters by purpose. We only cover the first part of this theory: the amount of support does not yet decrease as the learner improves.

## 4. Presenting instructions

Several findings speak for combining pictures, short demonstrations and words. In online help, instructions with pictures, still or moving, led to more completed tasks in less time and with fewer errors than text alone [[32]](#r32). A formative study for MixT favored a mix of text, images and short videos over static or video tutorials [[31]](#r31). Watching alone may be weaker: in one early study, people who learned from animated demonstrations were slower later on [[33]](#r33). Animation in general is not always better than still pictures [[40]](#r40). Guidelines for recorded demonstrations ask for short, task-focused clips with a visual and a spoken cue for each step [[34]](#r34).

Research on multimedia learning gives more detailed advice. It lists ways to reduce cognitive load [[35]](#r35) and supports cutting material into segments [[36]](#r36), pointing at what matters [[37]](#r37), and placing words next to what they describe [[38]](#r38). Combining spoken and written words is more delicate. It helped learners with little prior knowledge, but mainly when there were no pictures, and a few key terms worked better than the full text [[39]](#r39).

Structure matters for longer material. Shorter videos hold attention better [[41]](#r41). ToolScape put steps and pictures of intermediate results on the video timeline, and learners performed better and felt more confident [[43]](#r43). Other systems divide a video into two levels of steps [[44]](#r44) or into chapters with summaries [[45]](#r45), let people use the video as if it were the software [[47]](#r47), or warn learners when they miss a step [[46]](#r46). How-to videos also hold much more than instructions, such as reasons, tips and descriptions [[42]](#r42).

**What we take from this.** Each step has one card with a picture and a short text, a spoken sentence, and a pointer to the place it is about. The timeline shows the chapters and how long each one is.

## 5. Interactive tutorials inside the application

Early work already limited what a novice could do. Blocking common error states in a word processor led to faster and better learning [[48]](#r48). Stencils let users click only the right control: they finished 26% faster with fewer errors, but learned about as much as with a paper tutorial [[49]](#r49). A later version showed the stencils only when a child asked for them. Those children completed 47% more transfer tasks than children who always saw the stencils, and did equally well in the tutorial itself [[111]](#r111). ToolClips placed short videos inside the application and users completed seven times as many unfamiliar tasks as with standard online help [[50]](#r50). Pause-and-Play waits until the user has caught up with the video [[51]](#r51). DocWizards walks users through a procedure recorded from an expert [[56]](#r56), and Ambient Help keeps relevant help visible without lowering productivity [[57]](#r57). Darkening everything except one region is an effective way to direct attention, especially on large displays [[58]](#r58).

Feedback is the other main ingredient. In a programming tutor, immediate feedback gave the most efficient learning, although test results were similar across the tutored groups [[59]](#r59). GamiCAD recognizes success and failure in AutoCAD in real time, and its game version led to faster work and more completed tasks than a plain one [[53]](#r53). Other games teach through competition [[54]](#r54) or puzzles [[55]](#r55).

Two systems are especially close to ours. Sketch-Sketch Revolution generates a tutorial from an artist's recorded history and helps the user redraw the result [[52]](#r52). It works on 2D drawing. TaskLens uses AI to build simplified Blender interfaces for a task, and 32 beginners had a lower task load, performed better and learned more domain concepts while working [[60]](#r60). AQuA answers questions about Fusion 360 tutorial videos [[61]](#r61).

**What we take from this.** exCAMple waits for the learner, checks the result of each step, and holds back the learner's input only while the teacher demonstrates. TaskLens changes the interface for a task. We leave Blender's interface as it is and teach the construction of a whole model.

## 6. Guiding the hand and the eye in 3D

**Two gaps.** Norman describes two gaps between a person and a system: working out how to do what one wants (the gulf of execution), and working out from what the system shows whether it was done (the gulf of evaluation) [[109]](#r109), [[110]](#r110). Most software tutorials work on the first gap, by showing where to click. In 3D modeling the second is easy to fall into as well, because a step can succeed without a visible change. A copy lies exactly on top of its original, and after a cut the cutting piece still covers the hole.

**Acting.** Direct manipulation lets people act on visible objects and see the result [[71]](#r71). Snap-dragging showed that snapping makes precise drawing possible without grids or constraints [[62]](#r62), and Snap-and-Go made alignment much faster [[63]](#r63). Help with drawing does not have to take the work away from the user: with PortraitSketch, novices made better drawings and still felt involved [[64]](#r64).

**Seeing.** Moving the view is a known problem for beginners in 3D [[65]](#r65), and an indicator such as ViewCube shows from which side one is looking [[66]](#r66). There are many methods for automatic cameras [[67]](#r67) and for objects that hide each other [[68]](#r68). Animating a change of view helps people remember where things are [[69]](#r69).

**Knowing what to do next.** Feedback about the current mode reduces mode errors, and feedback one can feel works better than feedback one only sees [[70]](#r70). Guides shown at the place of action, while the user moves, helped people learn gestures better than video [[72]](#r72) or help menus [[73]](#r73). YouMove teaches body movements by slowly taking the guidance away, and doubled learning and short-term retention compared with video [[74]](#r74).

**The teacher's hand.** In a classroom, a teacher points, circles and draws while speaking, and these movements carry information of their own. Third graders remembered and generalized a mathematics lesson better when speech and gesture came at the same time than when one followed the other [[101]](#r101). In video lectures, a set of meta-analyses finds that instructors who gesture help learning, more so with some kinds of gesture, pointing among them [[102]](#r102). Watching diagrams being drawn by a visible hand led to better transfer than seeing them already drawn; when the hand was not shown, the advantage was gone [[103]](#r103). Closest to our case, no difference was found between a cursor moving over otherwise static slides and a drawing hand, and both groups did better than a control group [[104]](#r104). That control group watched an unrelated video, so the study does not show that slides with a cursor are better than the same slides without one. What teachers draw on projected slides is mostly not writing: in two coded lectures, about three quarters of the times a teacher took up the pen were marks of attention, such as arrows, circles, underlines, brackets and tracings, used together with speech as hand gestures are [[108]](#r108). A cursor also reveals what a lecturer finds important: its path and pauses were used to pick out the main content of recorded lectures [[105]](#r105).

A cursor on its own is not enough. Showing the teacher's mouse cursor in a lecture had no significant effect on what 124 novices learned [[106]](#r106), and stand-ins for a lecturer's pointing and gaze did not improve learning either [[107]](#r107). One possible reading, which these studies did not test, is that a cursor helps when its movement means something and fits the words.

**What we take from this.** The teacher's hand in exCAMple is meant to use a small set of movements, each with one meaning: circling a part (this one), following an edge (it cuts here), a line from one part to another (these belong together), a line under a number (type this), pulling (this way), pausing and clicking (press this), and stepping aside (your turn). Each comes with one short sentence. A circle or line stays for a moment and then fades, because a mark that stays is hard to understand once the words are gone [[108]](#r108). No learner has tried it yet.

During a drawing step, exCAMple marks the points to click and turns on snapping. The view moves smoothly to a side from which the place can be seen, parts in the way become transparent, and mode changes are pointed out. Most of these papers studied other tasks, so they make our choices reasonable but do not test them.

## 7. Generating and editing tutorials

**From recordings.** Grabler et al. generated photo editing tutorials from a demonstration. Users were 20–44% faster and made 60–95% fewer errors than with hand-designed tutorials or screen recordings [[75]](#r75). Chronicle keeps the whole history of a document so that others can see how each part was made [[77]](#r77). MeshFlow groups the construction of a 3D mesh into levels, and was found more helpful than video or documents for understanding it [[78]](#r78). It is the closest work to ours on 3D histories, but its history is for viewing, not for doing. History in Motion lets a designer pick a part of a CAD model and animates the features that made it [[115]](#r115). Its authors describe it as a first step to learning from existing models, and leave user studies to future work. Treellis shows the part structure of a 3D model made with AI, so that people can edit it [[116]](#r116). It supports making models together with AI, not teaching. Workflow graphs combine how several people carried out the same 3D design task in Tinkercad, and show where their ways meet and part [[114]](#r114).

**From the final result.** TutorialPlan starts from a finished 2D CAD drawing and plans the steps to reproduce it as text and images [[76]](#r76). Assembly instructions have been planned from the geometry of the parts, deciding the order and the pictures together [[79]](#r79). Instructions based on how people think about assembly cut assembly time by 35% and errors by 50% [[80]](#r80). Cutaway [[81]](#r81) and exploded views [[82]](#r82) can be generated to reveal hidden parts.

**With a person in control.** Work on mixed-initiative interfaces combines automation with direct control by the user [[83]](#r83), and design guidelines for AI also plan for the cases where the system is wrong [[84]](#r84). In a comparison of two copilots, the one that guided the user scored higher on control, usefulness and learnability than the one that did everything, although full automation saved time on simple tasks [[85]](#r85).

**What we take from this.** exCAMple starts from the recorded construction of a model. AI groups the parts, chooses among possible ways to make each one and words the steps. The author can then change the lesson. The result is something to do, not only something to read or watch.

## 8. Community and reuse

People share both tutorials and designs. In a large survey, makers valued open sharing, learning and creativity over profit and status [[93]](#r93). People who learn crafts online often have to try a technique before they can judge what they found [[92]](#r92). But writing good tutorials is hard. A close study of ten DIY projects found that accurate information, clear tools and skills, and the order of steps all need more care [[94]](#r94). Many Photoshop tutorials did not help users avoid common errors [[88]](#r88). On Instructables, authors and readers use project documentation in different ways [[95]](#r95).

A community can improve help after it is published. Learners did better when they could choose among several demonstrations of the same step [[86]](#r86). Comments can be tied to the part of a tutorial they are about [[87]](#r87), users can collect and share their own notes on top of an application [[89]](#r89), and earlier questions can be found by pointing at the interface [[91]](#r91). DiscoverySpace offers novices actions taken from the Photoshop community [[90]](#r90).

Shared 3D models are widely reused, but not easily. Work on Thingiverse has described how designs are remixed [[96]](#r96) and what stops people from using, changing and printing them, and it calls for more explanation from designers [[99]](#r99). Models are easier to change when they carry the designer's intent [[100]](#r100). Remixing can also be a way to learn: in Scratch, people who remixed more used a wider range of commands [[97]](#r97). There is a trade-off, however, since works that invite many remixes tend to lead to less original ones [[98]](#r98).

**What we take from this.** A shared model shows the result but rarely how it was made. exCAMple can turn a recorded model into a lesson, and the lesson file can be passed on. This is a first step towards community reuse, not a full answer. We do not have a place to publish lessons, and learners cannot comment on them or add their own demonstrations. We leave this to future work.

## 9. Where exCAMple fits

Existing systems either generate tutorials that people read or watch, or guide people through mostly short tasks inside an application. exCAMple connects the two: it turns the recorded construction of a 3D model into a lesson that novices carry out in Blender itself, one checked step at a time, and that its author can still edit.

| | Starts from | What the learner gets | What we do differently |
| --- | --- | --- | --- |
| Grabler et al. [[75]](#r75), MixT [[31]](#r31) | Recorded demonstration | Tutorial to read or watch | The learner does each step and it is checked |
| TutorialPlan [[76]](#r76) | Finished 2D drawing | Text and images | 3D, from the recorded construction, done in the software |
| MeshFlow [[78]](#r78) | 3D mesh history | Levels of the history to look at | The history becomes a lesson to carry out |
| History in Motion [[115]](#r115) | CAD feature history | Animation of how a chosen part was made | Adds reasons, emphasis, pauses and the learner's own turn |
| Sketch-Sketch Revolution [[52]](#r52) | Artist's 2D history | Guided drawing | 3D models with many parts |
| Stencils [[49]](#r49), Pause-and-Play [[51]](#r51), GamiCAD [[53]](#r53) | Tutorials or videos made beforehand | Guidance or pacing for a task | The lesson is generated from a model, then edited |
| TaskLens [[60]](#r60) | Task description | Simplified Blender interface | A whole model, step by step, in the normal interface |

A history says what was done. A lesson also has to say why, what matters, when to stop, where to look and when it is the learner's turn. Our aim is that learners come to see how a complex object can be broken down into pieces they can make, with Blender as the means. Whether they can do this on a model they have not seen is a question for our study.

## 10. What this work does not show

Five limits follow from the literature.

1. **Procedure more than concepts.** exCAMple teaches how a model is built. Its explanations are short, and we have not shown that learners gain conceptual understanding.
2. **Detailed steps may help now and not later.** Specific instructions improve first performance but not always learning [[16]](#r16), [[19]](#r19), and Stencils users were faster without learning more [[49]](#r49). A study must therefore include a task without the tutorial, preferably also some days later.
3. **The record matters.** Our best lessons need a recorded or exported history. From a bare final shape the steps have to be inferred, and they are less reliable.
4. **Community reuse is only partly supported.** Lessons can be made from recorded models and passed on as files, but there is no shared library and no comments.
5. **Earlier findings do not validate our system.** They come from other software, other tasks and other learners. They make our design choices reasonable. Three of these choices have little direct support and need evidence of their own: holding back all input during the demonstration, accepting a shape that is about right, and snapping the mouse to the marked points, which learners could come to rely on.

## References

<a id="r1"></a>[1] Grossman et al., CHI (2009). [A survey of software learnability: metrics, methodologies and guidelines](https://doi.org/10.1145/1518701.1518803).

<a id="r2"></a>[2] Kiani et al., CHI (2019). [Beyond "One-Size-Fits-All": Understanding the Diversity in How Software Newcomers Discover and Make Use of Help Resources](https://doi.org/10.1145/3290605.3300570).

<a id="r3"></a>[3] Hudson et al., CHI (2016). [Understanding Newcomers to 3D Printing: Motivations, Workflows, and Barriers of Casual Makers](https://doi.org/10.1145/2858036.2858266).

<a id="r4"></a>[4] Rieman, ACM Transactions on Computer-Human Interaction (1996). [A field study of exploratory learning strategies](https://doi.org/10.1145/234526.234527).

<a id="r5"></a>[5] Novick & Ward, SIGDOC (2006). [Why don't people read the manual?](https://doi.org/10.1145/1166324.1166329).

<a id="r6"></a>[6] Bhavnani & John, Human–Computer Interaction (2000). [The Strategic Use of Complex Computer Systems](https://doi.org/10.1207/s15327051hci1523_3).

<a id="r7"></a>[7] Mahmud et al., CHI (2020). [Learning Through Exploration: How Children, Adults, and Older Adults Interact with a New Feature-Rich Application](https://doi.org/10.1145/3313831.3376414).

<a id="r8"></a>[8] Lafreniere et al., ICWSM (2013). [Understanding the Roles and Uses of Web Tutorials](https://doi.org/10.1609/icwsm.v7i1.14413).

<a id="r9"></a>[9] Masson et al., CHI (2022). [Supercharging Trial-and-Error for Learning Complex Software Applications](https://doi.org/10.1145/3491102.3501895).

<a id="r10"></a>[10] Chester, International Journal of Technology and Design Education (2007). [Teaching for CAD expertise](https://doi.org/10.1007/s10798-006-9015-z).

<a id="r11"></a>[11] Khurana et al., IUI (2024). [Why and When LLM-Based Assistants Can Go Wrong: Investigating the Effectiveness of Prompt-Based Interactions for Software Help-Seeking](https://doi.org/10.1145/3640543.3645200).

<a id="r12"></a>[12] Anderson, Psychological Review (1982). [Acquisition of cognitive skill](https://doi.org/10.1037/0033-295x.89.4.369).

<a id="r13"></a>[13] Rittle-Johnson et al., Journal of Educational Psychology (2001). [Developing conceptual understanding and procedural skill in mathematics: An iterative process](https://doi.org/10.1037/0022-0663.93.2.346).

<a id="r14"></a>[14] Rittle-Johnson et al., Educational Psychology Review (2015). [Not a One-Way Street: Bidirectional Relations Between Procedural and Conceptual Knowledge of Mathematics](https://doi.org/10.1007/s10648-015-9302-x).

<a id="r15"></a>[15] Kieras & Bovair, Cognitive Science (1984). [The role of a mental model in learning to operate a device](https://doi.org/10.1016/s0364-0213(84)80003-8).

<a id="r16"></a>[16] Eiriksdottir & Catrambone, Human Factors: The Journal of the Human Factors and Ergonomics Society (2011). [Procedural Instructions, Principles, and Examples: How to Structure Instructions for Procedural Tasks to Enhance Performance, Learning, and Transfer](https://doi.org/10.1177/0018720811419154).

<a id="r17"></a>[17] Koedinger et al., Cognitive Science (2012). [The Knowledge‐Learning‐Instruction Framework: Bridging the Science‐Practice Chasm to Enhance Robust Student Learning](https://doi.org/10.1111/j.1551-6709.2012.01245.x).

<a id="r18"></a>[18] Chi et al., Cognitive Science (1981). [Categorization and Representation of Physics Problems by Experts and Novices](https://doi.org/10.1207/s15516709cog0502_2).

<a id="r19"></a>[19] Soderstrom & Bjork, Perspectives on Psychological Science (2015). [Learning Versus Performance: An Integrative Review](https://doi.org/10.1177/1745691615569000).

<a id="r20"></a>[20] Catrambone, Journal of Experimental Psychology: General (1998). [The subgoal learning model: Creating better examples so that students can solve novel problems](https://doi.org/10.1037/0096-3445.127.4.355).

<a id="r21"></a>[21] Margulieux et al., ICER (2012). [Subgoal-labeled instructional material improves performance and transfer in learning to develop mobile applications](https://doi.org/10.1145/2361276.2361291).

<a id="r22"></a>[22] Weir et al., CHI Extended Abstracts (2014). [Learnersourcing subgoal labels for how-to videos](https://doi.org/10.1145/2559206.2579416).

<a id="r23"></a>[23] Sweller, Cognitive Science (1988). [Cognitive Load During Problem Solving: Effects on Learning](https://doi.org/10.1207/s15516709cog1202_4).

<a id="r24"></a>[24] Sweller & Cooper, Cognition and Instruction (1985). [The Use of Worked Examples as a Substitute for Problem Solving in Learning Algebra](https://doi.org/10.1207/s1532690xci0201_3).

<a id="r25"></a>[25] Atkinson et al., Review of Educational Research (2000). [Learning from Examples: Instructional Principles from the Worked Examples Research](https://doi.org/10.2307/1170661).

<a id="r26"></a>[26] Renkl & Atkinson, Educational Psychologist (2003). [Structuring the Transition From Example Study to Problem Solving in Cognitive Skill Acquisition: A Cognitive Load Perspective](https://doi.org/10.1207/s15326985ep3801_3).

<a id="r27"></a>[27] Kalyuga et al., Educational Psychologist (2003). [The Expertise Reversal Effect](https://doi.org/10.1207/s15326985ep3801_4).

<a id="r28"></a>[28] Wood et al., Journal of Child Psychology and Psychiatry (1976). [The Role of Tutoring in Problem Solving](https://doi.org/10.1111/j.1469-7610.1976.tb00381.x).

<a id="r29"></a>[29] Collins et al., Thinking: The Journal of Philosophy for Children (1988). [Cognitive Apprenticeship: Teaching the Craft of Reading, Writing and Mathematics](https://doi.org/10.5840/thinking19888129).

<a id="r30"></a>[30] van der Meij et al., Computers in Human Behavior (2018). [Effects of practice with videos for software training](https://doi.org/10.1016/j.chb.2017.11.029).

<a id="r31"></a>[31] Chi et al., UIST (2012). [MixT: automatic generation of step-by-step mixed media tutorials](https://doi.org/10.1145/2380116.2380130).

<a id="r32"></a>[32] Harrison, CHI (1995). [A comparison of still, animated, or nonillustrated on-line help with written or spoken instructions in a graphical user interface](https://doi.org/10.1145/223904.223915).

<a id="r33"></a>[33] Palmiter et al., International Journal of Man-Machine Studies (1991). [Animated demonstrations vs written instructions for learning procedural tasks: a preliminary investigation](https://doi.org/10.1016/0020-7373(91)90019-4).

<a id="r34"></a>[34] Plaisant & Shneiderman, VL/HCC (2005). [Show Me! Guidelines for Producing Recorded Demonstrations](https://doi.org/10.1109/vlhcc.2005.57).

<a id="r35"></a>[35] Mayer & Moreno, Educational Psychologist (2003). [Nine Ways to Reduce Cognitive Load in Multimedia Learning](https://doi.org/10.1207/s15326985ep3801_6).

<a id="r36"></a>[36] Rey et al., Educational Psychology Review (2019). [A Meta-analysis of the Segmenting Effect](https://doi.org/10.1007/s10648-018-9456-4).

<a id="r37"></a>[37] Schneider et al., Educational Research Review (2018). [A meta-analysis of how signaling affects learning with media](https://doi.org/10.1016/j.edurev.2017.11.001).

<a id="r38"></a>[38] Schroeder & Cenkci, Educational Psychology Review (2018). [Spatial Contiguity and Spatial Split-Attention Effects in Multimedia Learning Environments: a Meta-Analysis](https://doi.org/10.1007/s10648-018-9435-9).

<a id="r39"></a>[39] Adesope & Nesbit, Journal of Educational Psychology (2012). [Verbal redundancy in multimedia learning environments: A meta-analysis](https://doi.org/10.1037/a0026147).

<a id="r40"></a>[40] Tversky et al., International Journal of Human-Computer Studies (2002). [Animation: can it facilitate?](https://doi.org/10.1006/ijhc.2002.1017).

<a id="r41"></a>[41] Guo et al., L@S (2014). [How video production affects student engagement: an empirical study of MOOC videos](https://doi.org/10.1145/2556325.2566239).

<a id="r42"></a>[42] Yang et al., CHI (2023). [Beyond Instructions: A Taxonomy of Information Types in How-to Videos](https://kixlab.github.io/website-files/2023/chi2023-videomap-paper.pdf).

<a id="r43"></a>[43] Kim et al., CHI (2014). [Crowdsourcing step-by-step information extraction to enhance existing how-to videos](https://doi.org/10.1145/2556288.2556986).

<a id="r44"></a>[44] Truong et al., CHI (2021). [Automatic Generation of Two-Level Hierarchical Tutorials from Instructional Makeup Videos](https://doi.org/10.1145/3411764.3445721).

<a id="r45"></a>[45] Pavel et al., UIST (2014). [Video digests: a browsable, skimmable format for informational lecture videos](https://doi.org/10.1145/2642918.2647400).

<a id="r46"></a>[46] Yang et al., IUI (2022). [SoftVideo: Improving the Learning Experience of Software Tutorial Videos with Collective Interaction Data](https://doi.org/10.1145/3490099.3511106).

<a id="r47"></a>[47] Nguyen & Liu, CHI (2015). [Making Software Tutorial Video Responsive](https://doi.org/10.1145/2702123.2702209).

<a id="r48"></a>[48] Carroll & Carrithers, Communications of the ACM (1984). [Training wheels in a user interface](https://doi.org/10.1145/358198.358218).

<a id="r49"></a>[49] Kelleher & Pausch, CHI (2005). [Stencils-based tutorials: design and evaluation](https://doi.org/10.1145/1054972.1055047).

<a id="r50"></a>[50] Grossman & Fitzmaurice, CHI (2010). [ToolClips: an investigation of contextual video assistance for functionality understanding](https://doi.org/10.1145/1753326.1753552).

<a id="r51"></a>[51] Pongnumkul et al., UIST (2011). [Pause-and-play: automatically linking screencast video tutorials with applications](https://doi.org/10.1145/2047196.2047213).

<a id="r52"></a>[52] Fernquist et al., UIST (2011). [Sketch-sketch revolution: an engaging tutorial system for guided sketching and application learning](https://doi.org/10.1145/2047196.2047245).

<a id="r53"></a>[53] Li et al., UIST (2012). [GamiCAD: a gamified tutorial system for first time autocad users](https://doi.org/10.1145/2380116.2380131).

<a id="r54"></a>[54] Li et al., CHI (2014). [CADament: a gamified multiplayer software tutorial system](https://doi.org/10.1145/2556288.2556954).

<a id="r55"></a>[55] Dong et al., CHI (2012). [Discovery-based games for learning software](https://doi.org/10.1145/2207676.2208358).

<a id="r56"></a>[56] Bergman et al., UIST (2005). [DocWizards: a system for authoring follow-me documentation wizards](https://doi.org/10.1145/1095034.1095067).

<a id="r57"></a>[57] Matejka et al., CHI (2011). [Ambient help](https://doi.org/10.1145/1978942.1979349).

<a id="r58"></a>[58] Khan et al., CHI (2005). [Spotlight: directing users' attention on large displays](https://doi.org/10.1145/1054972.1055082).

<a id="r59"></a>[59] Corbett & Anderson, CHI (2001). [Locus of feedback control in computer-based tutoring: impact on learning rate, achievement and attitudes](https://doi.org/10.1145/365024.365111).

<a id="r60"></a>[60] Liu & Sra, DIS (2026). [TaskLens: Generating Task-Conditioned Scaffolded Interfaces for Learning Professional Creative Software](https://doi.org/10.1145/3800645.3813081).

<a id="r61"></a>[61] Yang et al., CHI (2024). [AQuA: Automated Question-Answering in Software Tutorial Videos with Visual Anchors](https://doi.org/10.1145/3613904.3642752).

<a id="r62"></a>[62] Bier & Stone, SIGGRAPH (1986). [Snap-dragging](https://doi.org/10.1145/15886.15912).

<a id="r63"></a>[63] Baudisch et al., CHI (2005). [Snap-and-go: helping users align objects without the modality of traditional snapping](https://doi.org/10.1145/1054972.1055014).

<a id="r64"></a>[64] Xie et al., UIST (2014). [PortraitSketch: face sketching assistance for novices](https://doi.org/10.1145/2642918.2647399).

<a id="r65"></a>[65] Fitzmaurice et al., I3D (2008). [Safe 3D navigation](https://doi.org/10.1145/1342250.1342252).

<a id="r66"></a>[66] Khan et al., I3D (2008). [ViewCube: a 3D orientation indicator and controller](https://doi.org/10.1145/1342250.1342253).

<a id="r67"></a>[67] Christie et al., Computer Graphics Forum (2008). [Camera Control in Computer Graphics](https://doi.org/10.1111/j.1467-8659.2008.01181.x).

<a id="r68"></a>[68] Elmqvist & Tsigas, IEEE Transactions on Visualization and Computer Graphics (2008). [A Taxonomy of 3D Occlusion Management for Visualization](https://doi.org/10.1109/tvcg.2008.59).

<a id="r69"></a>[69] Bederson & Boltman, InfoVis (1999). [Does animation help users build mental maps of spatial information?](https://doi.org/10.1109/infvis.1999.801854).

<a id="r70"></a>[70] Sellen et al., Human-Computer Interaction (1992). [The Prevention of Mode Errors Through Sensory Feedback](https://doi.org/10.1207/s15327051hci0702_1).

<a id="r71"></a>[71] Shneiderman, Computer (1983). [Direct Manipulation: A Step Beyond Programming Languages](https://doi.org/10.1109/mc.1983.1654471).

<a id="r72"></a>[72] Freeman et al., ITS (2009). [ShadowGuides: visualizations for in-situ learning of multi-touch and whole-hand gestures](https://doi.org/10.1145/1731903.1731935).

<a id="r73"></a>[73] Bau & Mackay, UIST (2008). [OctoPocus: a dynamic guide for learning gesture-based command sets](https://doi.org/10.1145/1449715.1449724).

<a id="r74"></a>[74] Anderson et al., UIST (2013). [YouMove: enhancing movement training with an augmented reality mirror](https://doi.org/10.1145/2501988.2502045).

<a id="r75"></a>[75] Grabler et al., SIGGRAPH (2009). [Generating photo manipulation tutorials by demonstration](https://doi.org/10.1145/1576246.1531372).

<a id="r76"></a>[76] Li et al., IJCAI (2013). [TutorialPlan: Automated Tutorial Generation from CAD Drawings](https://ijcai.org/proceedings/2013/298).

<a id="r77"></a>[77] Grossman et al., UIST (2010). [Chronicle: capture, exploration, and playback of document workflow histories](https://doi.org/10.1145/1866029.1866054).

<a id="r78"></a>[78] Denning et al., SIGGRAPH (2011). [MeshFlow: interactive visualization of mesh construction sequences](https://doi.org/10.1145/1964921.1964961).

<a id="r79"></a>[79] Agrawala et al., SIGGRAPH (2003). [Designing effective step-by-step assembly instructions](https://doi.org/10.1145/1201775.882352).

<a id="r80"></a>[80] Heiser et al., AVI (2004). [Identification and validation of cognitive design principles for automated generation of assembly instructions](https://doi.org/10.1145/989863.989917).

<a id="r81"></a>[81] Li et al., SIGGRAPH (2007). [Interactive cutaway illustrations of complex 3D models](https://doi.org/10.1145/1275808.1276416).

<a id="r82"></a>[82] Li et al., SIGGRAPH (2008). [Automated generation of interactive 3D exploded view diagrams](https://doi.org/10.1145/1399504.1360700).

<a id="r83"></a>[83] Horvitz, CHI (1999). [Principles of mixed-initiative user interfaces](https://doi.org/10.1145/302979.303030).

<a id="r84"></a>[84] Amershi et al., CHI (2019). [Guidelines for Human-AI Interaction](https://doi.org/10.1145/3290605.3300233).

<a id="r85"></a>[85] Khurana et al., CHI (2025). [Do It For Me vs. Do It With Me: Investigating User Perceptions of Different Paradigms of Automation in Copilots for Feature-Rich Software](https://doi.org/10.1145/3706598.3713431).

<a id="r86"></a>[86] Lafreniere et al., CHI (2013). [Community enhanced tutorials: improving tutorials with multiple demonstrations](https://doi.org/10.1145/2470654.2466235).

<a id="r87"></a>[87] Bunt et al., CHI (2014). [TaggedComments: promoting and integrating user comments in online application tutorials](https://doi.org/10.1145/2556288.2557118).

<a id="r88"></a>[88] Lount & Bunt, SIGDOC (2014). [Characterizing Web-Based Tutorials: Exploring Quality, Community, and Showcasing Strategies](https://doi.org/10.1145/2666216.2666221).

<a id="r89"></a>[89] Vermette et al., PACM HCI (CSCW) (2017). [Social CheatSheet: An Interactive Community-Curated Information Overlay for Web Applications](https://doi.org/10.1145/3134737).

<a id="r90"></a>[90] Fraser et al., DIS (2016). [DiscoverySpace: Suggesting Actions in Complex Software](https://doi.org/10.1145/2901790.2901849).

<a id="r91"></a>[91] Chilana et al., CHI (2012). [LemonAid: selection-based crowdsourced contextual help for web applications](https://doi.org/10.1145/2207676.2208620).

<a id="r92"></a>[92] Torrey et al., CHI (2009). [Learning how: the search for craft knowledge on the internet](https://doi.org/10.1145/1518701.1518908).

<a id="r93"></a>[93] Kuznetsov & Paulos, NordiCHI (2010). [Rise of the expert amateur: DIY projects, communities, and cultures](https://doi.org/10.1145/1868914.1868950).

<a id="r94"></a>[94] Wakkary et al., CHI (2015). [Tutorial Authorship and Hybrid Designers: The Joy (and Frustration) of DIY Tutorials](https://doi.org/10.1145/2702123.2702550).

<a id="r95"></a>[95] Tseng & Resnick, DIS (2014). [Product versus process: representing and appropriating DIY projects online](https://doi.org/10.1145/2598510.2598540).

<a id="r96"></a>[96] Oehlberg et al., CHI (2015). [Patterns of Physical Design Remixing in Online Maker Communities](https://doi.org/10.1145/2702123.2702175).

<a id="r97"></a>[97] Dasgupta et al., CSCW (2016). [Remixing as a Pathway to Computational Thinking](https://doi.org/10.1145/2818048.2819984).

<a id="r98"></a>[98] Hill & Monroy-Hernández, American Behavioral Scientist (2012). [The Remixing Dilemma: The Trade-Off Between Generativity and Originality](https://doi.org/10.1177/0002764212469359).

<a id="r99"></a>[99] Alcock et al., GROUP (2016). [Barriers to Using, Customizing, and Printing 3D Designs on Thingiverse](https://doi.org/10.1145/2957276.2957301).

<a id="r100"></a>[100] Hofmann et al., CHI (2018). [Greater than the Sum of its PARTs: Expressing and Reusing Design Intent in 3D Models](https://doi.org/10.1145/3173574.3173875).

<a id="r101"></a>[101] Congdon et al., Learning and Instruction (2017). [Better together: Simultaneous presentation of speech and gesture in math instruction supports generalization and retention](https://doi.org/10.1016/j.learninstruc.2017.03.005).

<a id="r102"></a>[102] Li et al., Educational Psychology Review (2024). [Role of Gesturing Onscreen Instructors in Video Lectures: A Set of Three-level Meta-analyses on the Embodiment Effect](https://doi.org/10.1007/s10648-024-09910-0).

<a id="r103"></a>[103] Fiorella & Mayer, Journal of Educational Psychology (2016). [Effects of observing the instructor draw diagrams on learning from multimedia messages](https://doi.org/10.1037/edu0000065).

<a id="r104"></a>[104] Zhang et al., Memory & Cognition (2024). [Watching videos of a drawing hand improves students' understanding of the normal probability distribution](https://doi.org/10.3758/s13421-024-01526-7).

<a id="r105"></a>[105] Tong & Wang, ICMI (2026). [TraceNote: Instructor Cursor Dynamics as Spatiotemporal Signals for Importance-Aware Lecture Note Generation](https://doi.org/10.1145/3776574.3831188).

<a id="r106"></a>[106] Emhardt et al., Journal of Cognitive Psychology (2022). [What is my teacher talking about? Effects of displaying the teacher's gaze and mouse cursor cues in video lectures on students' learning](https://doi.org/10.1080/20445911.2022.2080831).

<a id="r107"></a>[107] Wagner et al., CHI Extended Abstracts (2023). [Exploring Gesture and Gaze Proxies to Communicate Instructor's Nonverbal Cues in Lecture Videos](https://doi.org/10.1145/3544549.3585842).

<a id="r108"></a>[108] Anderson et al., CHI (2004). [A Study of Digital Ink in Lecture Presentation](https://doi.org/10.1145/985692.985764).

<a id="r109"></a>[109] Norman, in User Centered System Design (1986). [Cognitive Engineering](https://doi.org/10.1201/b15703-3).

<a id="r110"></a>[110] Hutchins et al., Human–Computer Interaction (1985). [Direct Manipulation Interfaces](https://doi.org/10.1207/s15327051hci0104_2).

<a id="r111"></a>[111] Harms et al., IDC (2011). [Improving learning transfer from stencils-based tutorials](https://doi.org/10.1145/1999030.1999050).

<a id="r112"></a>[112] Atkinson et al., Journal of Educational Psychology (2003). [Transitioning From Studying Examples to Solving Problems: Effects of Self-Explanation Prompts and Fading Worked-Out Steps](https://doi.org/10.1037/0022-0663.95.4.774).

<a id="r113"></a>[113] Koedinger & Aleven, Educational Psychology Review (2007). [Exploring the Assistance Dilemma in Experiments with Cognitive Tutors](https://doi.org/10.1007/s10648-007-9049-0).

<a id="r114"></a>[114] Chang et al., Graphics Interface (2020). [Workflow Graphs: A Computational Model of Collective Task Strategies for 3D Design Software](https://doi.org/10.20380/gi2020.13).

<a id="r115"></a>[115] Veuskens et al., SCF (2023). [History in Motion: Interactive 3D Animated Visualizations for Understanding and Exploring the Modeling History of 3D CAD Designs](https://doi.org/10.1145/3623263.3623358).

<a id="r116"></a>[116] Chen et al., UIST (2026). [Treellis: Exposing Editable Assembly Structures for Progressive Human-AI Co-Creation of 3D Models](https://doi.org/10.1145/3830398.3830694).

<a id="r117"></a>[117] Bhavnani et al., CHI (2001). [Beyond command knowledge: identifying and teaching strategic knowledge for using complex computer applications](https://doi.org/10.1145/365024.365107).

<a id="r118"></a>[118] Nieusma et al., ASEE Annual Conference (2018). [From Learning to CAD to CADing to Learn: Teaching the Command, Strategic, and Epistemic Dimensions of CAD Software](https://doi.org/10.18260/1-2--30543).

<a id="r119"></a>[119] Hmelo-Silver & Pfeffer, Cognitive Science (2004). [Comparing expert and novice understanding of a complex system from the perspective of structures, behaviors, and functions](https://doi.org/10.1207/s15516709cog2801_7).

<a id="r120"></a>[120] Toh et al., Journal of Engineering Design (2015). [The impact of virtual product dissection environments on student design learning and self-efficacy](https://doi.org/10.1080/09544828.2015.1018149).

<a id="r121"></a>[121] Biard et al., Computers in Human Behavior (2018). [Effects of segmentation and pacing on procedural learning by video](https://doi.org/10.1016/j.chb.2017.12.002).

<a id="r122"></a>[122] Johnson et al., IDC (2016). [Make or Shake: An Empirical Study of the Value of Making in Learning about Computing Technology](https://doi.org/10.1145/2930674.2930691).

## Notes for us (take out before submission)

- **Read before citing.** Titles, authors, years and links were checked on 2026-12-28. Most papers were read as abstracts only. For [10], [12], [14], [15], [25], [27], [40], [71] not even the abstract was found, so the sentences about them are kept general.
- **[101]–[107] were added on 2026-12-31** and read as abstracts only. For [101] and [102] the abstract was seen only through a search summary, so check both before citing. Parts of the full text of [104], [107] and [108] were read later. In the first experiment of [103] the advantage was found only for learners with little prior knowledge.
- **[109]–[114] were added on 2027-01-01** after a review by another AI. [110], [111], [112] and [114] were read as abstracts only. For [109] and [113] no abstract was found: read them before citing. [111] studied children, not adults.
- **[115]–[122] were added on 2027-01-01** for the question of what we teach. Only the relevant passages of [115] were read. [121] was seen only through a search summary; the others as abstracts or project pages. [119] is about aquariums and [122] about children. The position in section 9 is proposed, not final; the reasoning behind it is in the Chinese list.
- **An idea to test, not a claim:** a repeated operation (the spider robot has 24 outlines, 28 bevels and 35 cuts) could be shown in full the first time and handed over later. The place to draw stays visible; the keys are what the learner takes over. The player does not do this. Fading by learner level was removed on 2026-12-26.
- **A possible gap:** a first search found no study of what a cursor's movements mean, or of their timing with speech, when software is taught. Search properly before claiming it.
- **Read these ten first:** TaskLens [60], MeshFlow [78], Grabler et al. [75], Sketch-Sketch Revolution [52], Stencils [49], Pause-and-Play [51], TutorialPlan [76], Eiriksdottir & Catrambone [16], Learning Versus Performance [19], Product versus Process [95].
- **122 references is a lot for one chapter.** Most venues will want it shorter. Sections 5, 7 and 9 are the ones to keep.
- **Before claiming to be first,** search once more for 2020–2026 work on tutorials made by language models and on 3D/CAD tutorials.
- The Chinese list with one reason per paper: [RELATED_WORK_100.md](RELATED_WORK_100.md). Feature by feature: [LITERATURE_SUPPORT.md](LITERATURE_SUPPORT.md).

---

## 2027-01-01 · What can a learner find out by rebuilding a precedent?

An architecture student can spend days redrawing a house after learning how to draw every line in it. What could the student learn on the last day that was still missing on the first?

### Studying the work through reconstruction

Consider a split-level house. In plan, a stair appears to connect two rooms. To draw a section through it, the student has to decide where the landing meets the upper floor, how far the opening extends and whether there is room to pass underneath. A landing that looks plausible in one drawing may put the stair through a slab in another. The discrepancy gives the student a reason to return to the plans. One discovery might be that the landing also serves as the entrance to a third room. The same small space organizes circulation across the house.

This is an illustrative example. In Atelier Angonese, students redraw houses in plan, section and elevation, and make physical models of selected houses. Fantini describes how the choice of what to draw in detail brings out the spatial organization, proportions and character of each work. Common drawing conventions make different projects easier to compare [[123]](#r123). In a BIM studio, students encoded axes, proportions and modules from precedents in parametric diagrams [[124]](#r124). Both accounts give architectural content to the idea of using CAD to learn [[118]](#r118).

A precedent can thus become a reference the student can think with. Later, when two rooms need separate access at different heights, the designer may remember the house where a landing did the work of a corridor. The student could have forgotten which commands produced the stair and still have learned something specific from that house.

### What does drawing add to looking?

Reconstruction can make an incomplete interpretation visible. Lawson asked people to fill in missing parts of a bicycle. Some drew the chain around both wheels [[125]](#r125). The task exposed a gap in understanding. Whether drawing helps someone close that gap is a separate question.

Bobek and Tversky compared visual and verbal explanations of a bicycle pump. Creating a visual explanation was particularly helpful for learners with lower spatial ability [[126]](#r126). In a review of drawing-to-learn studies, support that helped learners integrate information across representations was associated with greater comprehension gains [[127]](#r127). Careful looking deserves a fair comparison. In a study of unfamiliar art, both copying and sustained observation benefited subsequent creative drawing [[128]](#r128). These studies concern different outcomes. None establishes an advantage for rebuilding a CAD model over inspecting it closely.

For exCAMple, the question is **which relationships the learner has to work out while rebuilding**. A tutorial can specify every point, direction and target so precisely that a learner completes the model without ever deciding how two pieces fit. We can preserve help with unfamiliar controls while leaving a relationship for the learner to predict and check.

### Separating three outcomes

Bhavnani and John observed an architect who confidently mirrored a shape and then patterned both copies separately. Patterning the first shape before mirroring would have avoided repeated work [[129]](#r129). Their subsequent CAD course distinguished recognizing an opportunity to use a strategy from carrying it out [[130]](#r130). Subgoal labels offer a way to organize the operations that implement a strategy [[20]](#r20), [[21]](#r21). The object itself supplies another question.

| What might be learned? | Example from the spider robot | Evidence we would seek |
| --- | --- | --- |
| A software procedure | Set up a Boolean difference in Blender | Complete the operation without prompts |
| A modeling strategy | Use one cutting volume across several bodies | Choose and adapt this approach on a different assembly without being told which tool to use |
| The organization of this particular design | The recess extends across two bodies in the thigh | Given a new view with one body unfinished, mark where the recess should continue and check the fit |

Several construction histories can yield the same recess. The shared cutter is one way to model it. The extent of the recess across the two bodies is a property a learner can examine even if they use a different method. Neither observation establishes what the original designer intended or how the mechanism functions.

### What the teacher can leave for the learner to discover

Asking learners to predict motion from static diagrams helped them understand a mechanical system [[131]](#r131). Automatically inserting pauses in an Excel tutorial yielded no detectable transfer advantage [[132]](#r132). An instructor's precise pointing improved learning in a video study [[133]](#r133). In vocational construction classes, teachers used demonstrations to direct attention to how to interpret the result of a tool action [[134]](#r134). AutoCue made hidden mouse and keyboard inputs visible in Maya tutorials and reduced breakdowns during practice [[135]](#r135). A review after a software demonstration also improved learning in one school study [[136]](#r136).

These findings suggest different uses for a pause or a gesture. In the spider lesson, the first cut is complete at step 181. Before revealing the second cut at step 183, the teacher could show the two bodies together, trace the rim on the first body and ask, *Where would this opening continue?* Let the learner indicate the location before revealing the result. Showing the next button answers a different question. These proposals remain to be tested.

### Study notes for us

- Observe a designer working alone and teaching the same construction. Align the recordings at comparable model states. Mark when the teacher names a relation, changes the view, gestures, waits, or asks the learner to inspect a result.
- Compare careful inspection, guided reproduction and reconstruction with prediction and checking. Match access to views, time and geometric information. First test a new view or a missing piece of the **same** design without software prompts. Then test reuse on another design. Score understanding of the original separately from strategy transfer and command fluency.
- Check the conversion independently. On held-out models, ask instructors which relationships the geometry supports, which the generated lesson exposes, and where it supplies an answer the learner could have worked out. Keep recorded operations, inferred construction paths and proposed teaching choices distinct.

### Additional references · 123–136

Reading note. We consulted the studio account [123] and selected passages in [124], [125], [129], [130] and [135]. For the other additions we relied on the published abstracts. The split-level house and the proposed tests are our examples.

<a id="r123"></a>[123] Fantini, Atelier Walter Angonese (2025). [Redrawing](https://architekturtage.at/2021/aut/magazin/aut-feuilleton/tommaso-fantini-redrawing). Studio account.

<a id="r124"></a>[124] Alassaf, Buildings (2025). [Computational Precedent-Based Instruction (CPBI): Integrating Precedents and BIM-Based Parametric Modeling in Architectural Design Studio](https://doi.org/10.3390/buildings15081287).

<a id="r125"></a>[125] R. Lawson, Memory & Cognition (2006). [The science of cycology: Failures to understand how everyday objects work](https://doi.org/10.3758/BF03195929).

<a id="r126"></a>[126] Bobek & Tversky, Cognitive Research: Principles and Implications (2016). [Creating visual explanations improves learning](https://doi.org/10.1186/s41235-016-0031-6).

<a id="r127"></a>[127] Leutner & Biele, Educational Psychology Review (2025). [Without Integration, Everything Is Nothing: A Meta-Analysis of the Effectiveness of Instructional Support for Drawing-to-Learn](https://doi.org/10.1007/s10648-025-10067-7).

<a id="r128"></a>[128] Okada & Ishibashi, Cognitive Science (2017). [Imitation, Inspiration, and Creation: Cognitive Process of Creative Drawing by Copying Others' Artworks](https://doi.org/10.1111/cogs.12442).

<a id="r129"></a>[129] Bhavnani & John, CHI (1996). [Exploring the Unrealized Potential of Computer-Aided Drafting](https://skbhavnani.com/DIVA/papers/Bhavnani_and_John-CHI-1996.pdf).

<a id="r130"></a>[130] Bhavnani, John & Flemming, CHI (1999). [The Strategic Use of CAD: An Empirically Inspired, Theory-Based Course](https://doi.org/10.1145/302979.303036).

<a id="r131"></a>[131] Hegarty, Kriz & Cate, Cognition and Instruction (2003). [The Roles of Mental Animations and External Animations in Understanding Mechanical Systems](https://doi.org/10.1207/S1532690XCI2104_1).

<a id="r132"></a>[132] Garrett, British Journal of Educational Technology (2021). [Segmentation’s failure to improve software video tutorials](https://doi.org/10.1111/bjet.13000).

<a id="r133"></a>[133] Wang et al., Computers & Education (2026). [Instructor's pointing gestures promote learning more than guiding gaze](https://doi.org/10.1016/j.compedu.2026.105692).

<a id="r134"></a>[134] Härmävaara & Schümchen-Schram, Language & Communication (2025). [How to teach know-how? Corrective manual demonstrations in teaching construction work](https://doi.org/10.1016/j.langcom.2024.12.008).

<a id="r135"></a>[135] Luo et al., arXiv (2026). [AutoCue: Multimodal LLM-Assisted Externalization of Implicit Inputs as Instructional Visual Cues in Screencast Tutorials](https://arxiv.org/abs/2608.04910).

<a id="r136"></a>[136] H. van der Meij & J. van der Meij, Instructional Science (2016). [Demonstration-based training (DBT) in the design of a video tutorial for software training](https://doi.org/10.1007/s11251-016-9394-9).

---

已经按你的意思续写了。**原来的正文、122 篇文献和历史讨论全部保留，一字未改。** 新增了 14 篇文献，从第 123 篇继续编号，只提交了这一份 MD。

[查看 RELATED_WORK.md 新增部分](https://github.com/Scaffolder666/exCADmpleFusion/blob/blender-puree-ui/blender_native_tutorial/RELATED_WORK.md#L380)

---

回到你刚才的问题。我觉得我上一轮确实把问题想窄了，过于关注如何学习建模策略。

你说的建筑临摹，让我重新思考了这件事。

## 一、当我们临摹一栋建筑时，究竟在学什么？

假设你是建筑系一年级学生，老师让你重新画一遍柯布西耶的住宅。

你第一次看它，觉得自己看懂了。

但真正开始画的时候，你会发现自己需要回答很多之前没有意识到的问题。

- 为什么这面墙到这里就结束了？
- 这根柱子为什么没有和上面的墙对齐？
- 这个楼梯上去以后，人到底走到哪里？
- 平面里面的这个空白，在剖面上是什么？
- 这个空间的尺度和旁边那个空间是什么关系？

**看图的时候，你可以带着很多没有被意识到的模糊理解继续往下看。画图的时候，你必须对这些模糊的地方做出具体判断。**

而这些判断之间还必须相互成立。

我觉得这就是临摹非常重要的教育价值。

## 二、我找到了一篇几乎直接回答你这个问题的文章

瑞士 Mendrisio 建筑学院 Atelier Angonese 的 **Tommaso Fantini 写过一篇专门叫《Redrawing》的文章**。

他们每学期都会让二年级学生重新绘制经典建筑，包括平面、立面、剖面，以及制作实体模型。

他提到了三个层面的教学目的。

- 掌握基本的表达工具和操作方法。
- 积累优秀的建筑先例，形成自己的建筑知识储备。
- 理解建筑的空间组织、比例、结构系统和空间特征。

他们甚至会主动简化与核心建筑特征无关的细节，以便学生集中理解这个作品最重要的东西。[[123]](#r123)

还有一篇 2025 年的研究 **Computational Precedent-Based Instruction (CPBI)**，已经在尝试让建筑学生通过 BIM 参数化建模研究建筑先例，从中提取轴线、比例、模块以及不同元素之间的关系。[[124]](#r124)

这两篇非常值得你看。

## 三、这种学习最终留下了什么？

我觉得至少有三个层次。

| 层次 | 建筑临摹 | V8 发动机重建 |
|---|---|---|
| 技能 | 绘图、建模、表达 | Blender 操作、几何构造 |
| 对作品的理解 | 空间如何组织，尺度如何协调 | 部件如何组成整体，几何如何相互配合 |
| 设计经验的积累 | 原来空间还可以这样组织 | 原来复杂的机械构件还可以这样构成 |

**第三个层次，我觉得尤其重要。**

你当年临摹过的一栋建筑，可能现在已经完全忘记了具体尺寸，甚至忘记了它的平面。

但当你未来设计一个类似的空间时，你突然想起来，曾经有一栋建筑通过错层解决了这个问题。

这栋建筑已经成为你的 **design repertoire（设计经验库）** 的一部分。

你获得了一种以前没有想过的设计可能性。

## 四、这对 exCAMple 意味着什么？

我现在会把你的项目放到另一个研究脉络里面。

**Learning from Design Precedents through Reconstruction**

通过重建已有设计来学习。

这个方向里面，CAD 同时承担两个角色。它既是学生需要掌握的工具，也是学生用来研究和理解已有设计的媒介。

这就带来了一个很有意思的 HCI 问题。

> 如果一个 AI 系统把所有操作都告诉了学生，甚至连每一个点应该点在哪里都指定好了，学生还有多少机会去理解这个设计？

假设蜘蛛机器人有两个部件需要共同形成一个凹槽。

老师可以告诉学生用什么工具、怎么切、怎么设置参数。

但是老师也可以在完成第一个部件以后，暂时把第二个部件拿出来，让学生观察。

**如果这两个部件需要配合在一起，你觉得第二个部件应该是什么形状？**

然后学生继续构建，验证自己的判断。

这时候，建模成为了一种研究这个物体的方式。

## 五、我觉得你下一步真正值得研究的问题

我会暂时放下如何优化鼠标手势、如何安排停顿这些具体功能，先研究一个更基础的问题。

> **What do designers learn from reconstructing existing designs that they might otherwise overlook through observation alone?**

设计师在亲手重建已有设计的过程中，能够获得哪些仅通过观察容易忽略的理解？

这里也需要保持学术上的谨慎。2017 年 Cognitive Science 的一项艺术临摹实验发现，临摹和长时间仔细观察陌生风格的作品，都能够促进后续创造力。这意味着亲手重建的独特价值仍然需要实验验证。[[128]](#r128)

但我认为，这个问题比单纯研究交互式教程有没有提高建模成功率更值得你深入。

**你最初想解决的是如何让互联网上海量的 CAD 模型成为可以学习的资源。**

现在我理解，你真正感兴趣的是，如何让一个人通过亲手重新构建别人的设计，逐渐获得理解复杂设计的能力，并积累属于自己的设计经验。

这可能才是 exCAMple 最核心的教育价值。

---

## 2027-01-01 · 要小心的地方、作者的回答，以及更硬的证据

看完上面的讨论之后，有几处要小心。下面是每一处的问题和作者的回答（按口述整理）。

| 要小心的地方 | 作者的回答 |
| --- | --- |
| **教谁？** 上面的问题问的是“设计师学到什么”，而软件一直是做给 Blender 新手的。 | 就是 novice：新手设计师、新手工程师，也就是需要学这些东西的人。 |
| **不是每个模型都值得学。** 建筑课抄的是老师挑过的作品，网上的模型有好有坏。 | 超出这个项目的范围。我们只管怎样把模型转化成教程。什么是好模型很主观，可能是另外一个项目。 |
| **证据比看起来弱。** Redrawing [[123]](#r123) 是老师的个人看法，没有数据。BIM 课 [[124]](#r124) 只有 19 名学生，没有看到对照组，主要的进步来自学生自评。 | 再找更硬的证据，见下面。 |
| **停顿的研究互相矛盾。** 每步自动停一下，一项研究说操作学得更好 [[121]](#r121)，教 Excel 的一项说没有用 [[132]](#r132)。 | 这没有办法，两篇都如实写出来。 |

### 更硬的证据

**支持我们的**

- **拆开、分析、再装回去，比照着步骤做更能用到新问题上。** 290 名大一工科生两种课都上过。之后做改进设计时，把拆装课上学到的东西用出来的学生明显更多 [[137]](#r137)。
- **参与做模型，比只拿到模型考得好。** 110 名医学生随机分组，两组用同样的 3D 打印骨骼模型，参与制作的一组总分是 86.2，另一组是 80.8 [[138]](#r138)。但制作组多花了时间，不能说全是“做”的功劳。
- **只看，会高估自己。** 人们以为自己懂一个东西怎么运作，其实没那么懂；看得见机关的时候，这种错觉最稳固 [[142]](#r142)。反复看别人做，会更相信自己也会，实际水平没有提高 [[143]](#r143)。

**打平的**

- **自己建和拆开看，差不多。** 学人体解剖，用黏土做模型的学生和解剖猫的学生，大部分题目得分相近，只有一类基础题是黏土组更好 [[139]](#r139)。
- **用黏土做模型和做书面练习，也差不多。** 39 名学生，两种都比什么都不加好，彼此没有差别 [[140]](#r140)。

**反面的**

- **自己画不一定比看现成的图好。** 两个实验（132 人和 141 人）里，看现成的图至少一样有效；要给足够的帮助，自己画才可能更好 [[141]](#r141)。

### 这些证据合起来说明什么

1. **不能写“重建一定比观察好”。** 现有结果有好有平。可以写：重建有可能帮助理解，但要看学生在重建时想了什么，也要看有没有合适的帮助。
2. **[137] 既支持我们，也提醒我们。** 输的那一组做的正是“照着步骤一步步做”。如果 exCAMple 只让人跟着点，它就更像输的那一组。所以转化时要加上分析：为什么这样分，谁跟着谁，接下来会是什么样。
3. **还没有找到 CAD 里的直接比较。** 上面的实验来自工程拆装课、解剖课和科学课。没有找到把“重建 CAD 模型”和“仔细看同一个模型”放在一起比的实验。这是我们可以做的研究；说“没有人做过”之前还要再认真查。

### Additional references · 137–143

Reading note. All seven were read as abstracts only, on 2027-01-01. Read them in full before citing. [141] is a conference paper; look for a later journal version.

<a id="r137"></a>[137] Dalrymple et al., Journal of Engineering Education (2011). [The Motivational and Transfer Potential of Disassemble/Analyze/Assemble Activities](https://doi.org/10.1002/j.2168-9830.2011.tb00034.x).

<a id="r138"></a>[138] Zhai et al., Anatomical Sciences Education (2026). [From learners to makers: A randomized controlled trial of student participation in a three-dimensional printing workshop in osteology education](https://doi.org/10.1002/ase.70403).

<a id="r139"></a>[139] DeHoff et al., Advances in Physiology Education (2011). [Learning outcomes and student-perceived value of clay modeling and cat dissection in undergraduate human anatomy and physiology](https://doi.org/10.1152/advan.00094.2010).

<a id="r140"></a>[140] Bareither et al., Anatomical Sciences Education (2013). [Clay modeling versus written modules as effective interventions in understanding human anatomy](https://doi.org/10.1002/ase.1321).

<a id="r141"></a>[141] Zhang, AERA Annual Meeting (2019). [Should Students Generate Drawings or Study Provided Illustrations?](https://doi.org/10.3102/1435670).

<a id="r142"></a>[142] Rozenblit & Keil, Cognitive Science (2002). [The misunderstood limits of folk science: an illusion of explanatory depth](https://doi.org/10.1207/s15516709cog2605_1).

<a id="r143"></a>[143] Kardas & O'Brien, Psychological Science (2018). [Easier Seen Than Done: Merely Watching Others Perform Can Foster an Illusion of Skill Acquisition](https://doi.org/10.1177/0956797617740646).

---

## 2027-01-02 · 两个最贴近的例子：亲手重做一遍，学到的远超过手上做的事

作者认为，最贴近自己想法的是下面两个研究，所以单独记下来。

**作者的想法，从建筑抄图来：** 描图时，手上做的是看图和画图，但学到的远远超过看图和画图。

### 例子一 · 工科生：拆开、分析、再装回去 [[137]](#r137)

- **做了什么：** 290 名大一工科生，拆装课和照着步骤做的实验课都上过，先后顺序错开。
- **手上做的：** 拆一个产品，分析它，再装回去。
- **学到的：** 之后让他们改进设计，把拆装课上学到的东西用出来的学生明显更多。他们也觉得拆装课学到更多、更有意思、更有帮助。
- **为什么贴近：** 动作只是拆和装，带走的却能用在新的设计上。
- **📌 可能和我们的研究验证有关（作者标注）：** 它不只问学生喜不喜欢，还让他们做一个改进设计的任务，看学到的东西有没有用出来。我们以后验证 exCAMple 时可以参考：
  - **怎么考：** 学完以后换一个新任务，例如改进这个东西，而不是只看教程有没有做完。
  - **和谁比：** 它比的是“照着步骤做”的课，和我们要比的普通分步教程很像。
  - **怎么安排人：** 每个人两种课都上，先后顺序错开，需要的人可以少一些。但学过第一种会影响第二种，所以两次要用不同的东西。
  - 这些只是参考，研究方案还没有定。具体任务和评分方法要读全文才知道。

### 例子二 · 医学生：自己参与做骨骼模型 [[138]](#r138)

- **做了什么：** 110 名医学院二年级学生，随机分成两组，每组 55 人。四周的骨学课一样，用的 3D 打印模型也一样。只有一组参与制作：从影像里分出骨头、在电脑里修整、打印、后期处理。
- **手上做的：** 学软件，做模型。额外的 3 小时培训只讲技术，没有正式讲骨学。
- **学到的：** 骨学总分 86.18，只用模型的一组是 80.80。笔试和认标本都更高。
- **为什么贴近：** 两组拿到的是同一个模型，差别在有没有参与把它做出来。这正好对应“已经有 3D 模型了，为什么还要自己做一遍”。
- **要小心：** 制作组总共花的时间更多，新鲜感和投入感也可能有影响，作者自己也这样写。

### 和 exCAMple 的关系

| | 手上做的 | 学到的 |
| --- | --- | --- |
| 建筑抄图（作者的经历） | 看图、画图 | 远超过看图和画图 |
| 工科生拆装 | 拆、分析、装 | 能用到新的设计上 |
| 医学生做模型 | 处理影像、修模型、打印 | 更懂骨骼 |
| exCAMple（我们希望的，还没有验证） | 在 Blender 里重建 | 应该超过 Blender 操作，更懂这个东西本身 |

两篇都没有比较“照着教程重建”和“自己拆着看”，也都没有用 Blender。它们支持这个方向，但不能直接证明 exCAMple 有效。两篇目前只读了摘要。
