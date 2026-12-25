# exCAMple Authoring Studio — research rationale

## Closest precedent: TutoAI (CHI 2024)

Yuexi Chen, Vlad I. Morariu, Anh Truong, and Zhicheng Liu. *TutoAI: A Cross-domain Framework for AI-assisted Mixed-media Tutorial Creation on Physical Tasks*. CHI 2024. [DOI](https://doi.org/10.1145/3613904.3642443) · [Author PDF](https://www.hdi.cs.umd.edu/papers/TutoAI_CHI24.pdf)

- Sections 4–6 describe dependencies between steps, including activities presented sequentially that could be performed in parallel. The prototype constructs a directed acyclic graph (DAG) using temporal order and shared objects.
- Section 6, task 5, shows a node-link diagram where creators can add or delete links by dragging. Figure 8 and Appendix Figure 15 illustrate dependency presentation and editing.
- Section 8 reports that 17 of 24 general participants rated the dependency diagram useful (4 or 5 out of 5). Two YouTube creators offered mixed feedback. One valued branching and skipping, while the other saw less value for a mostly linear DIY task.
- These findings support the relevance of editable dependency diagrams. The study does not isolate their causal effect on authoring time or establish an advantage for CAD tutorials specifically.

## Implications for exCAMple

1. Organize chapters and sections around meaningful teaching goals. Let authors regroup and rename them.
2. Keep dependency relationships separately from teaching groups and playback order. Display parallel branches and joins when the model supports them.
3. Prefer recorded CAD references as evidence. Mark inferred relationships separately and let authors review them. A reference may constrain a specific operation rather than the start of an entire part.
4. When authors reorder or edit sections, show affected prerequisites and downstream steps. Keep simple models simple.
5. Evaluate authoring benefits with CAD authors using the same models and tasks, comparing editing with and without dependency support. Measure time, invalid reorderings, missed prerequisites, and repair effort.

The authoring benefit of the CAD-specific implementation remains a hypothesis to test.

## Related work

- Andrew Head et al., *Composing Flexibly-Organized Step-by-Step Tutorials from Linked Source Code, Snippets, and Outputs*, CHI 2020. [Paper](https://andrewhead.info/assets/pdf/tutorial-authoring.pdf). Studies authors' need to keep tutorial content and source artifacts consistent during edits.
- Xie et al., *From Task to Tutorial: An Automated GUI Framework for Excel Tutorial Document and Video Creation*, FSE 2026 Industry Track. [Microsoft Research](https://www.microsoft.com/en-us/research/publication/from-task-to-tutorial-an-automated-gui-framework-for-excel-tutorial-document-and-video-creation/). Uses execution artifacts to produce structured documents and videos.
