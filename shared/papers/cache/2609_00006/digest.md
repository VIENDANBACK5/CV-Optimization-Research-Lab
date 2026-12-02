# Paper Digest: Harness Engineering: Anatomy, Architecture, and Evolution of Coding Agents -- A Source-Code Study of Eleven Systems

- **Extracted Dir:** `C:/Users/ADMIN/.gemini/antigravity/scratch/cv-opt-research-lab/shared/papers/cache/2609_00006`
- **Pages:** 83 | **Sections:** Preamble, 15                                          Abstract, 1  Introduction, 3  Background and Related Work, 4  Methodology, 15  Discussion, 17  Conclusion and Future Work, References

## Compressed Takeaways
### Preamble
Harness Engineering:
Anatomy, Architecture, and Evolution of Coding
Agents
A Source-Code Study of Eleven Systems
Paul Barbaste∗1,2, Tristan Darrigol2, Germain Vu2, and Tom Wiltberger2
1Inclusive Brains
2Wavestone AI Lab
July 20262026
Jul

### 15                                          Abstract
An agent is a model plus a harness: the runtime that couples an LLM to the world through a
loop, tools, context management, safety controls, orchestration, and extension surfaces. Harness
engineering, named as a discipline in early 2026, is the design and evolution of that runtime.
This paper gives the young discipline its most comprehensive empirical foundation to date.  It
is a source-code anatomy of eleven production coding harnesses: Claude Code (Anthropic),[cs.SE]       Codex CLI (OpenAI), Gemini CLI (Google), Mistral Vibe (Mistral), OpenHands, Aider,
Mini-SWE-Agent, Hermes (Nous Research

## Structural Clues
- [p.4] Figure 1: The canonical anatomy of a coding-agent harness: seven subsystems around an agent
- [p.5] Table 1: The component map of a coding-agent harness: the seven subsystems, with the minimal
- [p.8] Table 2); both enter our corpus in this revision, together with Pi [23], the poster child of the oppo-
- [p.9] Table 2: The broader coding-agent harness landscape, July 2026 (systems not in the study corpus).
- [p.10] Table 3: System selection criteria. The top eleven rows are the study corpus; Omnigent is analyzed
- [p.11] Table 4 presents a high-level comparison of the eleven systems. The corpus spans three orders of
- [p.12] Table 4:  High-level comparison of the eleven systems, with each system’s signature capability.
- [p.16] Figure 2 contrasts the three paradigms.
- [p.17] Figure  2:   Three  agent  loop  paradigms:   (a)  iterative  action-observation (OpenHands,
- [p.17] Table 5 provides a detailed comparison of loop characteristics.
- [p.17] Table 5: Detailed agent loop characteristics across the eleven systems.
- [p.20] Table 6: Prompt engineering architectures across the eleven systems.
- [p.27] Figure 3 illustrates the spectrum from minimalist to maximal tool designs. The systems span from
- [p.27] Figure 3: Tool count spectrum (July 2026). Numbers indicate distinct built-in tools or edit formats;
- [p.28] Table 7: File editing strategies across the eleven systems (July 2026).
