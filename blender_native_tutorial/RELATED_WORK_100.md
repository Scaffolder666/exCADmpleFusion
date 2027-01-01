# Related work：100 篇，给 exCAMple 找理由
2026-12-28 逐篇在 Crossref 等网站核对过题目、作者、年份和链接。带 ° 的只核对了这些信息，没看到摘要，那一句话是按题目写的；其他的看过摘要，没有全读。**正式引用前请读全文。**
## 整个 related work 讲一个故事
1. **软件难学。** 新手常常不看说明书，自己试又容易卡住。（第 1 节）
2. **会跟着做，不等于懂了。** 要分开“步骤”和“为什么”。（第 2、3 节）
3. **视频和图文有帮助，但是看的人还是要自己去做。**（第 4 节）
4. **互动教程可以在软件里一步步带着做，** 但大多数只教简单的任务，而且要专门做。（第 5、6 节）
5. **教程可以从别人的建模过程自动生成，** 但多数生成的是拿来看的，不是拿来做的。（第 7 节）
6. **网上有很多别人做好的模型，** 但只看到结果，看不到怎么做的。（第 8 节）
**我们的位置：** 把一个做好的 Blender 模型，变成新手可以在 Blender 里动手跟着做、每一步都会检查对错的教程。作者不用从头写，AI 先做一版，作者再改。
可以直接用的英文：
> Existing systems either generate tutorials that people read or watch, or guide people through short, hand-made tasks inside an application. exCAMple connects the two: it turns an existing 3D model into a lesson that novices carry out in Blender itself, one checked step at a time, and that its author can still edit.
## 1. 为什么需要：复杂软件对新手很难
1. [A survey of software learnability: metrics, methodologies and guidelines](https://doi.org/10.1145/1518701.1518803). Grossman et al., CHI, 2009.<br>什么叫“软件好学”，怎么测。可以用来定义我们要解决的问题。
2. [Beyond "One-Size-Fits-All": Understanding the Diversity in How Software Newcomers Discover and Make Use of Help Resources](https://doi.org/10.1145/3290605.3300570). Kiani et al., CHI, 2019.<br>新手找帮助的方式各不相同，需要更有条理的学习材料。
3. [Understanding Newcomers to 3D Printing: Motivations, Workflows, and Barriers of Casual Makers](https://doi.org/10.1145/2858036.2858266). Hudson et al., CHI, 2016.<br>普通人做 3D 打印会遇到很多困难，需要更合适的 3D 设计工具。
4. [A field study of exploratory learning strategies](https://doi.org/10.1145/234526.234527). Rieman, ACM Transactions on Computer-Human Interaction, 1996.<br>人们只在有任务时才去摸索软件，而且常要靠手册或别人。所以教程要围绕一个真实的模型。
5. [Why don't people read the manual?](https://doi.org/10.1145/1166324.1166329). Novick & Ward, SIGDOC, 2006.<br>说明书难找也讲得不够清楚，很多人宁可问同事或自己试。所以帮助要放在软件里面。
6. [The Strategic Use of Complex Computer Systems](https://doi.org/10.1207/s15327051hci1523_3). Bhavnani & John, Human–Computer Interaction, 2000.<br>只会用命令不够，还要会用好的做法。所以我们不只教按哪个键。
7. [Learning Through Exploration: How Children, Adults, and Older Adults Interact with a New Feature-Rich Application](https://doi.org/10.1145/3313831.3376414). Mahmud et al., CHI, 2020.<br>不同年龄的人第一次用复杂软件，摸索方式不一样，有些人会反复选错。
8. [Understanding the Roles and Uses of Web Tutorials](https://doi.org/10.1609/icwsm.v7i1.14413). Lafreniere et al., ICWSM, 2013.<br>网上教程的用途很多，不只是照着做。
9. [Supercharging Trial-and-Error for Learning Complex Software Applications](https://doi.org/10.1145/3491102.3501895). Masson et al., CHI, 2022.<br>在 Fusion 360 里让人放心试错。和我们互补：它帮人自己试，我们带着人做。
10. [Teaching for CAD expertise](https://doi.org/10.1007/s10798-006-9015-z) °. Chester, International Journal of Technology and Design Education, 2007.<br>CAD 教学不只是教命令，还要教策略。
11. [Why and When LLM-Based Assistants Can Go Wrong: Investigating the Effectiveness of Prompt-Based Interactions for Software Help-Seeking](https://doi.org/10.1145/3640543.3645200). Khurana et al., IUI, 2024.<br>直接问 AI 怎么用软件，新手很难判断答案对不对。所以我们的步骤会先由程序检查。
## 2. 步骤知识和概念知识（procedural / conceptual）
12. [Acquisition of cognitive skill](https://doi.org/10.1037/0033-295x.89.4.369) °. Anderson, Psychological Review, 1982.<br>经典理论：先知道“是什么”，练习以后才变成“会做”。这是动手做的理由。
13. [Developing conceptual understanding and procedural skill in mathematics: An iterative process](https://doi.org/10.1037/0022-0663.93.2.346). Rittle-Johnson et al., Journal of Educational Psychology, 2001.<br>两种知识一起长，互相帮助。所以步骤旁边要有一句原因。
14. [Not a One-Way Street: Bidirectional Relations Between Procedural and Conceptual Knowledge of Mathematics](https://doi.org/10.1007/s10648-015-9302-x) °. Rittle-Johnson et al., Educational Psychology Review, 2015.<br>再次说明两种知识是双向的，不是先学一种再学另一种。
15. [The role of a mental model in learning to operate a device](https://doi.org/10.1016/s0364-0213(84)80003-8) °. Kieras & Bovair, Cognitive Science, 1984.<br>知道机器里面怎么工作，操作会学得更好。这是解释工具的理由。
16. [Procedural Instructions, Principles, and Examples: How to Structure Instructions for Procedural Tasks to Enhance Performance, Learning, and Transfer](https://doi.org/10.1177/0018720811419154). Eiriksdottir & Catrambone, Human Factors: The Journal of the Human Factors and Ergonomics Society, 2011.<br>**最重要的一篇之一。** 步骤越细，当场做得越好；想学会并用到别处，就要更抽象。我们要小心别教得太细。
17. [The Knowledge‐Learning‐Instruction Framework: Bridging the Science‐Practice Chasm to Enhance Robust Student Learning](https://doi.org/10.1111/j.1551-6709.2012.01245.x). Koedinger et al., Cognitive Science, 2012.<br>不同的知识要用不同的教法。可以用来说明我们教的是哪一种。
18. [Categorization and Representation of Physics Problems by Experts and Novices](https://doi.org/10.1207/s15516709cog0502_2). Chi et al., Cognitive Science, 1981.<br>新手看表面，专家看原理。所以分章要说目的，不只说动作。
19. [Learning Versus Performance: An Integrative Review](https://doi.org/10.1177/1745691615569000). Soderstrom & Bjork, Perspectives on Psychological Science, 2015.<br>**做实验必看。** 当场做得好，不代表学会了。
## 3. 示范、例子和慢慢放手
20. [The subgoal learning model: Creating better examples so that students can solve novel problems](https://doi.org/10.1037/0096-3445.127.4.355). Catrambone, Journal of Experimental Psychology: General, 1998.<br>步骤按目的分组，人更会解决新问题。这是分章节的理由。
21. [Subgoal-labeled instructional material improves performance and transfer in learning to develop mobile applications](https://doi.org/10.1145/2361276.2361291). Margulieux et al., ICER, 2012.<br>新手学做手机 App，有目的标签的做得更好。
22. [Learnersourcing subgoal labels for how-to videos](https://doi.org/10.1145/2559206.2579416). Weir et al., CHI Extended Abstracts, 2014.<br>让学习者自己给视频写小目标，质量和作者写的差不多。
23. [Cognitive Load During Problem Solving: Effects on Learning](https://doi.org/10.1207/s15516709cog1202_4). Sweller, Cognitive Science, 1988.<br>没有例子、自己硬解题，会占满脑子，学不到东西。这是先示范的理由。
24. [The Use of Worked Examples as a Substitute for Problem Solving in Learning Algebra](https://doi.org/10.1207/s1532690xci0201_3). Sweller & Cooper, Cognition and Instruction, 1985.<br>看做好的例子，可以代替一部分做题。
25. [Learning from Examples: Instructional Principles from the Worked Examples Research](https://doi.org/10.2307/1170661) °. Atkinson et al., Review of Educational Research, 2000.<br>怎样设计好的例子，综述。
26. [Structuring the Transition From Example Study to Problem Solving in Cognitive Skill Acquisition: A Cognitive Load Perspective](https://doi.org/10.1207/s15326985ep3801_3). Renkl & Atkinson, Educational Psychologist, 2003.<br>从看例子慢慢变成自己做。这是“老师做，然后你做”的理由。
27. [The Expertise Reversal Effect](https://doi.org/10.1207/s15326985ep3801_4) °. Kalyuga et al., Educational Psychologist, 2003.<br>对新手有用的帮助，对熟手可能是负担。所以帮助要能减少。
28. [The Role of Tutoring in Problem Solving](https://doi.org/10.1111/j.1469-7610.1976.tb00381.x). Wood et al., Journal of Child Psychology and Psychiatry, 1976.<br>“脚手架”这个概念的来源：先帮，再慢慢放手。
29. [Cognitive Apprenticeship: Teaching the Craft of Reading, Writing and Mathematics](https://doi.org/10.5840/thinking19888129). Collins et al., Thinking: The Journal of Philosophy for Children, 1988.<br>认知学徒制：示范、辅导、支架、放手。我们整个流程的理论基础。
30. [Effects of practice with videos for software training](https://doi.org/10.1016/j.chb.2017.11.029). van der Meij et al., Computers in Human Behavior, 2018.<br>软件视频加练习，没有测出明显差别。要诚实引用：光加练习不一定有用。
## 4. 教程怎么呈现：图、声音、视频
31. [MixT: automatic generation of step-by-step mixed media tutorials](https://doi.org/10.1145/2380116.2380130). Chi et al., UIST, 2012.<br>文字、图和短视频放在一起，比只有图文或只有视频好。
32. [A comparison of still, animated, or nonillustrated on-line help with written or spoken instructions in a graphical user interface](https://doi.org/10.1145/223904.223915). Harrison, CHI, 1995.<br>176 个学生：有图的帮助，做得更多、更快、错得更少。这是每张卡片都有图的理由。
33. [Animated demonstrations vs written instructions for learning procedural tasks: a preliminary investigation](https://doi.org/10.1016/0020-7373(91)90019-4). Palmiter et al., International Journal of Man-Machine Studies, 1991.<br>只看动画，后来反而做得慢。所以不能只看，要动手。
34. [Show Me! Guidelines for Producing Recorded Demonstrations](https://doi.org/10.1109/vlhcc.2005.57). Plaisant & Shneiderman, VL/HCC, 2005.<br>怎么做操作演示：短、一次一个任务、每步有声音和视觉提示。和我们一步一卡一致。
35. [Nine Ways to Reduce Cognitive Load in Multimedia Learning](https://doi.org/10.1207/s15326985ep3801_6). Mayer & Moreno, Educational Psychologist, 2003.<br>减轻脑子负担的九种办法。
36. [A Meta-analysis of the Segmenting Effect](https://doi.org/10.1007/s10648-018-9456-4). Rey et al., Educational Psychology Review, 2019.<br>把内容切成小段有帮助。这是一步一卡的理由。
37. [A meta-analysis of how signaling affects learning with media](https://doi.org/10.1016/j.edurev.2017.11.001). Schneider et al., Educational Research Review, 2018.<br>提示重点有助于记住和运用。这是高亮和箭头的理由。
38. [Spatial Contiguity and Spatial Split-Attention Effects in Multimedia Learning Environments: a Meta-Analysis](https://doi.org/10.1007/s10648-018-9435-9). Schroeder & Cenkci, Educational Psychology Review, 2018.<br>文字放在它说的东西旁边，学得更好。这是 Callout 的理由。
39. [Verbal redundancy in multimedia learning environments: A meta-analysis](https://doi.org/10.1037/a0026147). Adesope & Nesbit, Journal of Educational Psychology, 2012.<br>声音加上几个关键词的字，比整句字幕好。所以字幕要短。注意：好处主要出现在没有图的材料里，我们有图。
40. [Animation: can it facilitate?](https://doi.org/10.1006/ijhc.2002.1017) °. Tversky et al., International Journal of Human-Computer Studies, 2002.<br>动画不一定比静止图好，要慢、要清楚。
41. [How video production affects student engagement: an empirical study of MOOC videos](https://doi.org/10.1145/2556325.2566239). Guo et al., L@S, 2014.<br>690 万次观看：短视频更留得住人。
42. [Beyond Instructions: A Taxonomy of Information Types in How-to Videos](https://kixlab.github.io/website-files/2023/chi2023-videomap-paper.pdf). Yang et al., CHI, 2023.<br>教学视频里不只有步骤，还有原因、提示和说明。可以对照我们的卡片少了什么。
43. [Crowdsourcing step-by-step information extraction to enhance existing how-to videos](https://doi.org/10.1145/2556288.2556986). Kim et al., CHI, 2014.<br>ToolScape：时间条上有步骤和图，学得更好也更有信心。这是我们时间条的理由。
44. [Automatic Generation of Two-Level Hierarchical Tutorials from Instructional Makeup Videos](https://doi.org/10.1145/3411764.3445721). Truong et al., CHI, 2021.<br>化妆视频自动分两层，更容易找到位置。这是“大部分、小步骤”的理由。
45. [Video digests: a browsable, skimmable format for informational lecture videos](https://doi.org/10.1145/2642918.2647400). Pavel et al., UIST, 2014.<br>把长视频分章、加摘要，更容易浏览。
46. [SoftVideo: Improving the Learning Experience of Software Tutorial Videos with Collective Interaction Data](https://doi.org/10.1145/3490099.3511106). Yang et al., IUI, 2022.<br>学 Photoshop 时看到别人的操作数据，更会安排停顿，也更容易发现错误。
47. [Making Software Tutorial Video Responsive](https://doi.org/10.1145/2702123.2702209). Nguyen & Liu, CHI, 2015.<br>可以直接在视频上操作，比拖时间条更好跟。
## 5. 互动教程需要什么
48. [Training wheels in a user interface](https://doi.org/10.1145/358198.358218). Carroll & Carrithers, Communications of the ACM, 1984.<br>挡住新手容易出错的功能，学得更快更好。这是锁住操作最近的理由。
49. [Stencils-based tutorials: design and evaluation](https://doi.org/10.1145/1054972.1055047). Kelleher & Pausch, CHI, 2005.<br>只露出要点的地方：快 26%，错更少；但学到的一样多。
50. [ToolClips: an investigation of contextual video assistance for functionality understanding](https://doi.org/10.1145/1753326.1753552). Grossman & Fitzmaurice, CHI, 2010.<br>软件里的短视频帮助：完成的陌生任务是一般帮助的 7 倍。
51. [Pause-and-play: automatically linking screencast video tutorials with applications](https://doi.org/10.1145/2047196.2047213). Pongnumkul et al., UIST, 2011.<br>视频会等人做完再继续。这是教程等学生的理由。
52. [Sketch-sketch revolution: an engaging tutorial system for guided sketching and application learning](https://doi.org/10.1145/2047196.2047245). Fernquist et al., UIST, 2011.<br>带着新手画出专家的画，教程从画家的操作里自动生成。和我们很像，但它是 2D 画画。
53. [GamiCAD: a gamified tutorial system for first time autocad users](https://doi.org/10.1145/2380116.2380131). Li et al., UIST, 2012.<br>AutoCAD 里每步告诉你对错，做得更快、更投入。
54. [CADament: a gamified multiplayer software tutorial system](https://doi.org/10.1145/2556288.2556954). Li et al., CHI, 2014.<br>几个人比赛学 CAD，会互相学到做法。
55. [Discovery-based games for learning software](https://doi.org/10.1145/2207676.2208358). Dong et al., CHI, 2012.<br>用拼图游戏学 Photoshop，可以补充示范型的教程；还能想起以前学过又忘了的做法。
56. [DocWizards: a system for authoring follow-me documentation wizards](https://doi.org/10.1145/1095034.1095067). Bergman et al., UIST, 2005.<br>专家做一遍，就生成带人操作的向导；多数人更喜欢它。
57. [Ambient help](https://doi.org/10.1145/1978942.1979349). Matejka et al., CHI, 2011.<br>旁边一直有相关帮助，不影响干活。
58. [Spotlight: directing users' attention on large displays](https://doi.org/10.1145/1054972.1055082). Khan et al., CHI, 2005.<br>周围变暗、只亮一处，更容易找到该看的地方。
59. [Locus of feedback control in computer-based tutoring: impact on learning rate, achievement and attitudes](https://doi.org/10.1145/365024.365111). Corbett & Anderson, CHI, 2001.<br>马上告诉对错，学得最有效率；考试成绩和其他几种提示差不多。
60. [TaskLens: Generating Task-Conditioned Scaffolded Interfaces for Learning Professional Creative Software](https://doi.org/10.1145/3800645.3813081). Liu & Sra, DIS, 2026.<br>**最接近的新论文。** 也是 Blender、新手和 AI，测了 32 人。它简化界面，我们带人做完整个模型。
61. [AQuA: Automated Question-Answering in Software Tutorial Videos with Visual Anchors](https://doi.org/10.1145/3613904.3642752). Yang et al., CHI, 2024.<br>对着 Fusion 360 的教程视频提问，AI 回答。它回答问题，我们带着做。
## 6. 具体的 UI 操作
62. [Snap-dragging](https://doi.org/10.1145/15886.15912). Bier & Stone, SIGGRAPH, 1986.<br>吸附的经典论文：不用算数也能画准。这是黄框吸附的理由。
63. [Snap-and-go: helping users align objects without the modality of traditional snapping](https://doi.org/10.1145/1054972.1055014). Baudisch et al., CHI, 2005.<br>有吸附，对齐快很多。
64. [PortraitSketch: face sketching assistance for novices](https://doi.org/10.1145/2642918.2647399). Xie et al., UIST, 2014.<br>画画时自动帮一点，新手画得更好，也不觉得是机器画的。这是吸附不会抢走参与感的理由。
65. [Safe 3D navigation](https://doi.org/10.1145/1342250.1342252). Fitzmaurice et al., I3D, 2008.<br>新手转 3D 视角容易迷路。这是镜头自动转的理由。
66. [ViewCube: a 3D orientation indicator and controller](https://doi.org/10.1145/1342250.1342253). Khan et al., I3D, 2008.<br>让人知道自己在从哪边看，也能快速换角度。
67. [Camera Control in Computer Graphics](https://doi.org/10.1111/j.1467-8659.2008.01181.x). Christie et al., Computer Graphics Forum, 2008.<br>自动选镜头的方法综述，包括怎样避免被挡住。
68. [A Taxonomy of 3D Occlusion Management for Visualization](https://doi.org/10.1109/tvcg.2008.59). Elmqvist & Tsigas, IEEE Transactions on Visualization and Computer Graphics, 2008.<br>3D 里东西被挡住，有哪些办法。这是零件变透明的理由。
69. [Does animation help users build mental maps of spatial information?](https://doi.org/10.1109/infvis.1999.801854). Bederson & Boltman, InfoVis, 1999.<br>镜头移动时有动画，人更记得空间关系。这是镜头滑过去、不是跳过去的理由。
70. [The Prevention of Mode Errors Through Sensory Feedback](https://doi.org/10.1207/s15327051hci0702_1). Sellen et al., Human-Computer Interaction, 1992.<br>让人看见自己在什么模式，会少犯错。这是提醒模式的理由。
71. [Direct Manipulation: A Step Beyond Programming Languages](https://doi.org/10.1109/mc.1983.1654471) °. Shneiderman, Computer, 1983.<br>直接在东西上操作，结果马上看得见。这是在 Blender 里做的理由。
72. [ShadowGuides: visualizations for in-situ learning of multi-touch and whole-hand gestures](https://doi.org/10.1145/1731903.1731935). Freeman et al., ITS, 2009.<br>手势旁边直接显示怎么做，比看视频记得更多。这是在操作位置上给提示的理由。
73. [OctoPocus: a dynamic guide for learning gesture-based command sets](https://doi.org/10.1145/1449715.1449724). Bau & Mackay, UIST, 2008.<br>一边做一边显示接下来怎么走，学得更快。和我们画“1、2、3”相似。
74. [YouMove: enhancing movement training with an augmented reality mirror](https://doi.org/10.1145/2501988.2502045). Anderson et al., UIST, 2013.<br>先看、再跟、慢慢减少提示；记住的是看视频的两倍。很适合支持我们的流程。
## 7. 从模型和操作过程生成教程，作者再改
75. [Generating photo manipulation tutorials by demonstration](https://doi.org/10.1145/1576246.1531372). Grabler et al., SIGGRAPH, 2009.<br>录下操作，自动生成教程：快 20–44%，错误少 60–95%。
76. [TutorialPlan: Automated Tutorial Generation from CAD Drawings](https://ijcai.org/proceedings/2013/298). Li et al., IJCAI, 2013.<br>从 CAD 图自动算出教程。它是 2D、拿来看的；我们是 3D、动手做的。
77. [Chronicle: capture, exploration, and playback of document workflow histories](https://doi.org/10.1145/1866029.1866054). Grossman et al., UIST, 2010.<br>保存整个制作过程，可以回头看每一处是怎么做的。
78. [MeshFlow: interactive visualization of mesh construction sequences](https://doi.org/10.1145/1964921.1964961). Denning et al., SIGGRAPH, 2011.<br>把几小时的 3D 建模过程分层显示，比视频更容易懂。**一定要比较：** 它给人看，我们给人做。
79. [Designing effective step-by-step assembly instructions](https://doi.org/10.1145/1201775.882352). Agrawala et al., SIGGRAPH, 2003.<br>组装说明怎样自动生成：先后顺序和看得见都要考虑。
80. [Identification and validation of cognitive design principles for automated generation of assembly instructions](https://doi.org/10.1145/989863.989917). Heiser et al., AVI, 2004.<br>按人的理解方式做的组装说明：时间少 35%，错误少 50%。
81. [Interactive cutaway illustrations of complex 3D models](https://doi.org/10.1145/1275808.1276416). Li et al., SIGGRAPH, 2007.<br>自动切开外壳，看见里面的零件。
82. [Automated generation of interactive 3D exploded view diagrams](https://doi.org/10.1145/1399504.1360700). Li et al., SIGGRAPH, 2008.<br>自动把零件拉开，看清怎么装。这是展示整体和部分的理由。
83. [Principles of mixed-initiative user interfaces](https://doi.org/10.1145/302979.303030). Horvitz, CHI, 1999.<br>AI 做一部分，人能随时接手和修改。这是“AI 先做一版，作者再改”的理由。
84. [Guidelines for Human-AI Interaction](https://doi.org/10.1145/3290605.3300233). Amershi et al., CHI, 2019.<br>做 AI 界面的 18 条规则，可以拿来检查 Studio。
85. [Do It For Me vs. Do It With Me: Investigating User Perceptions of Different Paradigms of Automation in Copilots for Feature-Rich Software](https://doi.org/10.1145/3706598.3713431). Khurana et al., CHI, 2025.<br>AI 全部代劳，还是陪着人一起做？人需要控制权和合适的指导。支持“带着做”。
## 8. 社区和重复利用（community reuse）
86. [Community enhanced tutorials: improving tutorials with multiple demonstrations](https://doi.org/10.1145/2470654.2466235). Lafreniere et al., CHI, 2013.<br>同一步有好几个人的示范，学的人做得更好。
87. [TaggedComments: promoting and integrating user comments in online application tutorials](https://doi.org/10.1145/2556288.2557118). Bunt et al., CHI, 2014.<br>把有用的评论放到教程对应的位置。
88. [Characterizing Web-Based Tutorials: Exploring Quality, Community, and Showcasing Strategies](https://doi.org/10.1145/2666216.2666221). Lount & Bunt, SIGDOC, 2014.<br>网上教程质量不一，一个五星评分看不出好坏。
89. [Social CheatSheet: An Interactive Community-Curated Information Overlay for Web Applications](https://doi.org/10.1145/3134737). Vermette et al., PACM HCI (CSCW), 2017.<br>大家一起做、一起整理的软件帮助，直接盖在网页上。
90. [DiscoverySpace: Suggesting Actions in Complex Software](https://doi.org/10.1145/2901790.2901849). Fraser et al., DIS, 2016.<br>用网上社区的 Photoshop 做法给新手建议，让人更有信心。
91. [LemonAid: selection-based crowdsourced contextual help for web applications](https://doi.org/10.1145/2207676.2208620). Chilana et al., CHI, 2012.<br>点一下界面，就找到别人问过的答案。
92. [Learning how: the search for craft knowledge on the internet](https://doi.org/10.1145/1518701.1518908). Torrey et al., CHI, 2009.<br>人们怎样在网上学手艺：常常要自己动手做一做，才能判断教程行不行。这是动手做的理由。
93. [Rise of the expert amateur: DIY projects, communities, and cultures](https://doi.org/10.1145/1868914.1868950). Kuznetsov & Paulos, NordiCHI, 2010.<br>DIY 社区的人看重分享和学习，不是赚钱。
94. [Tutorial Authorship and Hybrid Designers: The Joy (and Frustration) of DIY Tutorials](https://doi.org/10.1145/2702123.2702550). Wakkary et al., CHI, 2015.<br>照着 10 个 DIY 教程做，发现要改进的地方：信息要准确、工具要写清楚、顺序要对。这是帮作者做教程的理由。
95. [Product versus process: representing and appropriating DIY projects online](https://doi.org/10.1145/2598510.2598540). Tseng & Resnick, DIS, 2014.<br>在 Instructables 上，写教程的人和用教程的人，做法很不一样。这是帮作者整理过程的理由。
96. [Patterns of Physical Design Remixing in Online Maker Communities](https://doi.org/10.1145/2702123.2702175). Oehlberg et al., CHI, 2015.<br>人们在网上怎样改别人的 3D 模型。
97. [Remixing as a Pathway to Computational Thinking](https://doi.org/10.1145/2818048.2819984). Dasgupta et al., CSCW, 2016.<br>孩子改别人的作品，也学到了编程概念。这是“重做别人的模型也能学习”的理由。
98. [The Remixing Dilemma: The Trade-Off Between Generativity and Originality](https://doi.org/10.1177/0002764212469359). Hill & Monroy-Hernández, American Behavioral Scientist, 2012.<br>容易被改编的作品，改出来的往往不够新。要小心：跟着做会不会太像。
99. [Barriers to Using, Customizing, and Printing 3D Designs on Thingiverse](https://doi.org/10.1145/2957276.2957301). Alcock et al., GROUP, 2016.<br>下载来的 3D 模型很难用、很难改，需要作者给更多说明。这是把模型变成教程的理由。
100. [Greater than the Sum of its PARTs: Expressing and Reusing Design Intent in 3D Models](https://doi.org/10.1145/3173574.3173875). Hofmann et al., CHI, 2018.<br>把设计意图放进 3D 模型，别人更容易改。
## 补充：老师的手势和鼠标（2026-12-31 加）
101. [Better together: Simultaneous presentation of speech and gesture in math instruction supports generalization and retention](https://doi.org/10.1016/j.learninstruc.2017.03.005). Congdon et al., Learning and Instruction, 2017.<br>话和手势同时出现，比一前一后记得更牢。这是“说到哪、手指到哪”的理由。
102. [Role of Gesturing Onscreen Instructors in Video Lectures: A Set of Three-level Meta-analyses on the Embodiment Effect](https://doi.org/10.1007/s10648-024-09910-0). Li et al., Educational Psychology Review, 2024.<br>很多研究合起来看：视频里老师有手势，学得更好。
103. [Effects of observing the instructor draw diagrams on learning from multimedia messages](https://doi.org/10.1037/edu0000065). Fiorella & Mayer, Journal of Educational Psychology, 2016.<br>看着老师画，比看画好的图学得好；看不见手，好处就没了。
104. [Watching videos of a drawing hand improves students’ understanding of the normal probability distribution](https://doi.org/10.3758/s13421-024-01526-7). Zhang et al., Memory & Cognition, 2024.<br>光标在图上动，和真手在画，效果差不多。和我们最像的一篇。
105. [TraceNote: Instructor Cursor Dynamics as Spatiotemporal Signals for Importance-Aware Lecture Note Generation](https://doi.org/10.1145/3776574.3831188). Tong & Wang, ICMI, 2026.<br>从光标怎么动、停在哪，能推测老师在强调什么。
106. [What is my teacher talking about? Effects of displaying the teacher’s gaze and mouse cursor cues in video lectures on students’ learning](https://doi.org/10.1080/20445911.2022.2080831). Emhardt et al., Journal of Cognitive Psychology, 2022.<br>反面的结果：有没有鼠标光标，学习效果没有明显差别。
107. [Exploring Gesture and Gaze Proxies to Communicate Instructor’s Nonverbal Cues in Lecture Videos](https://doi.org/10.1145/3544549.3585842). Wagner et al., CHI Extended Abstracts, 2023.<br>反面的结果：用替代物显示老师的手势和视线，没有让人学得更好。
108. [A Study of Digital Ink in Lecture Presentation](https://doi.org/10.1145/985692.985764). Anderson et al., CHI, 2004.<br>老师在幻灯片上动笔，大约四分之三是提醒“看这里”：圈、箭头、下划线、连线。这是我们让手画圈、连线、画下划线的来源。

## 补充：看得出做成了没有，什么时候放手（2027-01-01 加）
109. [Cognitive Engineering](https://doi.org/10.1201/b15703-3) °. Norman, User Centered System Design, 1986.<br>两道坎：不知道怎么做，和看不出做成了没有。Blender 里第二道很常见：复制出来的零件和原件叠在一起，切完了切割块还盖着。
110. [Direct Manipulation Interfaces](https://doi.org/10.1207/s15327051hci0104_2). Hutchins et al., Human–Computer Interaction, 1985.<br>把界面设计得“直接”，就是让人少费力去想怎么做、做成了没有。
111. [Improving learning transfer from stencils-based tutorials](https://doi.org/10.1145/1999030.1999050). Harms et al., IDC, 2011.<br>要帮忙时才出现提示的孩子，换一个新任务时多完成 47%。研究的是儿童，引用时要写明。
112. [Transitioning From Studying Examples to Solving Problems: Effects of Self-Explanation Prompts and Fading Worked-Out Steps](https://doi.org/10.1037/0022-0663.95.4.774). Atkinson et al., Journal of Educational Psychology, 2003.<br>慢慢拿走提示，对相似的题有用；对很不一样的题不一定，要再加“这一步的道理是什么”。
113. [Exploring the Assistance Dilemma in Experiments with Cognitive Tutors](https://doi.org/10.1007/s10648-007-9049-0) °. Koedinger & Aleven, Educational Psychology Review, 2007.<br>帮多少、什么时候不帮，是还没解决的问题。
114. [Workflow Graphs: A Computational Model of Collective Task Strategies for 3D Design Software](https://doi.org/10.20380/gi2020.13). Chang et al., Graphics Interface, 2020.<br>把很多人做同一个 3D 任务的不同做法画成一张图。它比较做法，我们教一种做法。

## 补充：我们到底教什么（2027-01-01 加）
### 作者的想法（按口述整理）
- 这个项目的主线是把 CAD 模型转化成教程。重点是**怎样转化，以及转化成什么**。转化成有交互的教程之后，要证明这些交互有教学价值，才能说明转化的方法是对的。
- **教程不是把步骤展示出来就行。** History in Motion 展示了步骤，但步骤本身不一定能教会人。
- 要从两个方面加强生成：一是真实的教学里，老师什么时候停顿、什么时候强调、用什么节奏和方法；二是怎样用语言和非语言的信息（比如鼠标手势）把意思传得更清楚。
- **要说清楚我们到底教什么。** 是一步步的步骤，还是建模？学建筑时学 SketchUp，就是看一两个教程，知道推拉、画线怎么用，剩下的自己摸索。所以值得教的可能是复杂的东西。
- 工程师要学 V8 发动机这样复杂的东西，比起看书和图纸，最好的办法可能是拿到它，拆开看，再反推它是怎么做的。但实物成本很高。网上有现成的 3D 模型，CAD 又给了重新构建的条件。它像一个 worked example，**过程中学到的不只是建模知识**。
- 我们不说用了这个工具就能完全学会 V8，或者完全学会建模软件。

### 由此提出的定位（建议，还没有最后定）
**教的是怎么看懂一个复杂的东西，并把它拆成自己做得出来的小块。** 重新建一遍是学的方法，Blender 是工具。分三层：
1. **按钮**：怎么挤出、怎么切。看一两个教程就会，不是重点。
2. **怎么拆（主角）**：先做哪块，为什么从这里开始，哪些零件其实是同一个，哪块要等另一块做完。
3. **零件有什么用（配角）**：很有价值，但从形状里读不准，要靠作者补。

目标是：下次遇到没见过的复杂模型，知道从哪里下手。这是**目标，还没有证明**；现在的软件主要还是教步骤。

**论点：** 历史记录只有“做了什么”。转化要补上为什么这样做、哪里重要、什么时候停、看哪里，以及什么时候轮到学生。

### 下一步的想法（还没有做）
- **每一步在后台分三种：** 做决定的步骤，老师停一下、用手势指出来、说一句原因；第一次用的动作，慢慢示范；重复的动作，快速带过。
- **实验分三组：** 只看历史动画；照着普通步骤做；用 exCAMple。最后给一个没见过的模型，问“你会怎么拆，先做哪块？”。
- **可能的空白：** 初步搜索没有找到专门观察 CAD 或 Blender 老师何时停顿、何时强调的研究。可以自己看 5 到 10 个好的 Blender 教程，总结规律。说“没有人做过”之前要再认真查。

### 新加的论文
[115] 读了原文的相关段落；[121] 只看了搜索摘要；其余只看了摘要或项目页。**引用前要读全文。**
115. [History in Motion: Interactive 3D Animated Visualizations for Understanding and Exploring the Modeling History of 3D CAD Designs](https://doi.org/10.1145/3623263.3623358). Veuskens et al., SCF, 2023.<br>选一处形状，就用动画放出它是怎么做出来的。论文说它能让模型变成“可能很强的学习工具”，是学习的“第一步”，但是没有做用户实验。**最该拿来对比的一篇。**
116. [Treellis: Exposing Editable Assembly Structures for Progressive Human-AI Co-Creation of 3D Models](https://doi.org/10.1145/3830398.3830694). Chen et al., UIST, 2026.<br>UIST 2026 最佳论文。人和 AI 一起做 3D 模型，把零件结构露出来让人改。看到的摘要和项目页都没有说它能教人，所以不要写成“它以为展示步骤就能教”。
117. [Beyond command knowledge: identifying and teaching strategic knowledge for using complex computer applications](https://doi.org/10.1145/365024.365107). Bhavnani et al., CHI, 2001.<br>[6] 的后续，有对照实验：做事的策略可以专门教，也不影响学命令。有些策略学命令时自己就会了，有些要更多练习。
118. [From Learning to CAD to CADing to Learn: Teaching the Command, Strategic, and Epistemic Dimensions of CAD Software](https://doi.org/10.18260/1-2--30543). Nieusma et al., ASEE Annual Conference, 2018.<br>CAD 课不只教命令，还要教策略，再用 CAD 去学别的东西。和“重建时学到的不只是建模”最接近。
119. [Comparing expert and novice understanding of a complex system from the perspective of structures, behaviors, and functions](https://doi.org/10.1207/s15516709cog2801_7). Hmelo-Silver & Pfeffer, Cognitive Science, 2004.<br>新手多半只说得出看得见的部分，专家会把结构、作用和原理连起来。研究的是水族箱，不是机器。
120. [The impact of virtual product dissection environments on student design learning and self-efficacy](https://doi.org/10.1080/09544828.2015.1018149). Toh et al., Journal of Engineering Design, 2015.<br>虚拟拆产品和真拆，学到的没有差别；但真拆更能增加信心。这支持用 3D 模型代替昂贵的实物。
121. [Effects of segmentation and pacing on procedural learning by video](https://doi.org/10.1016/j.chb.2017.12.002). Biard et al., Computers in Human Behavior, 2018.<br>68 名学生。每一步自动停一下的视频，操作学得更好；记住的内容没有明显差别。所以光停顿不够。
122. [Make or Shake: An Empirical Study of the Value of Making in Learning about Computing Technology](https://doi.org/10.1145/2930674.2930691). Johnson et al., IDC, 2016.<br>先自己动手做，再学它的原理：只对年纪小的孩子有帮助，大一点的孩子没有差别。所以“动手做更好”要自己验证。

## 要诚实写的三点
1. **我们主要教步骤，概念只教了一点**（每步一句原因、工具解释）。“教怎么拆”是目标，要用新模型测过才能说做到了。不要说我们证明了概念学习。
2. **社区只做了一半。** 模型能变成教程，文件能分享；但是没有分享网站，也没有评论。可以写成动机和以后的工作，不能写成已有的功能。
3. **这些论文只能说明想法合理，** 不能证明我们的软件有用，还是要做新手实验。
## 只有时间读 10 篇，先读这些
TaskLens、MeshFlow、Grabler 等 2009、Sketch-Sketch Revolution、Stencils、Pause-and-Play、TutorialPlan、Eiriksdottir & Catrambone 2011、Learning Versus Performance、Product versus process。
