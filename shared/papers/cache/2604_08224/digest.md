# Paper Digest: Externalization in LLM Agents: A Unified Review of Memory, Skills, Protocols and Harness Engineering

- **Extracted Dir:** `C:/Users/ADMIN/.gemini/antigravity/scratch/cv-opt-research-lab/shared/papers/cache/2604_08224`
- **Pages:** 54 | **Sections:** Preamble, Abstract, 1  Introduction, 2  Background: From Weights to Context to Harness, abstract knowledge and lightweight neural components., 9  Conclusion, References

## Compressed Takeaways
### Preamble
Externalization in LLM Agents: A Unified Review of
Memory, Skills, Protocols and Harness Engineering
Chenyu Zhou1, Huacan Chai1,∗, Wenteng Chen1,∗, Zihan Guo2,3,∗, Rong Shan1,∗, Yuanyi
Song1,∗, Tianyi Xu1,∗, Yingxuan Yang1,∗, Aofan Yu1,∗, Weiming Zhang1,∗, Congming
Zheng1,∗, Jiachen Zhu1,∗, Zeyu Zheng4, Zhuosheng Zhang1, Xingyu Lou5, Changwang
Zhang5, Zhihui Fu5, Jun Wang5,†, Weiwen Liu1,†, Jianghao Lin1,†, Weinan Zhang1,3,†
1Shanghai Jiao Tong University, 2Sun Yat-Sen University, 3Shanghai Innovation Institute, 4Carnegie
Mellon University, 5OPPO2026
authors
Apr

### Abstract
Large language model (LLM) agents are increasingly built less by changing model weights than by
reorganizing the runtime around them. Capabilities that earlier systems expected the model to
recover internally are now externalized into memory stores, reusable skills, interaction protocols,[cs.SE]                and the surrounding harness that makes these modules reliable in practice. This paper reviews
that shift through the lens of externalization.  Drawing on the idea of cognitive artifacts, we
argue that agent infrastructure matters not merely because it adds auxiliary components, but
becau

## Structural Clues
- [p.4] Figure 1  Externalization as the organizing principle of LLM agent design.  Upper panel: The arc of human cogni-
- [p.5] Figure 1 summarizes the argument.  The upper panel traces the familiar arc of human cognitive exter-
- [p.7] Figure 2  Community theme evolution across three capability layers.  The stacked layers—Weights, Context, and
- [p.7] Figure 2 visualizes this trajectory as three stacked layers—Weights, Context, and Harness—unfolding across
- [p.9] Figure 3  Externalization architecture of a harnessed LLM agent. The Harness sits at the center; three externaliza-
- [p.12] Figure 4 Memory as externalized state. Raw context from the ephemeral context window and environment feedback
- [p.16] Figure 5 Skills as externalized expertise. The figure traces the full lifecycle of a skill through three phases—invocation,
- [p.25] Figure 6 Protocols as externalized interaction. Upper panel: The evolutionary trajectory of agent interaction—from
- [p.29] Figure 7 provides an overview: the foundation model sits at the center, surrounded by six harness dimensions
- [p.30] Figure 7 The harness as cognitive environment. The Foundation Model (Agent Core) sits at the center; six harness
- [p.35] Figure 8 Couplings among memory, skills, and protocols. The six arrows summarize how the three externalization
