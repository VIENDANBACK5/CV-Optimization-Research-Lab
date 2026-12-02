# Paper Digest: From Prompts to Contracts: Harness Engineering for Auditable Enterprise LLM Agents

- **Extracted Dir:** `C:/Users/ADMIN/.gemini/antigravity/scratch/cv-opt-research-lab/shared/papers/cache/2607_08028`
- **Pages:** 32 | **Sections:** Preamble, Abstract, 1  Introduction, 2  Related Work, 3  Method, ablation (Section 5.5)., 6  Discussion, 7  Conclusion

## Compressed Takeaways
### Preamble
From Prompts to Contracts: Harness Engineering
for Auditable Enterprise LLM Agents
Joongho Ahn                  Moonsoo Kim∗
AI Leadership Research Center     AI Leadership Research Center
jhahn@ceoai.kr                 mskim@ceoai.kr

### Abstract
Enterprise large language model (LLM) applications often begin as prototypes whose
behavior is carried by prompts and retrieval context. Productization adds requirements for
source boundaries, entity routing, answer contracts, and reproducible traces. We present a
harness-engineering approach that reconstructs this pattern into a traceable, auditable LLM-
agent architecture: deterministic behavior moves into code, manifests, schemas, and validation
artifacts around a replaceable composition boundary, while source-backed claims remain2026            the authority for runtime answers. We instant

## Structural Clues
- [p.6] Figure 1: Traceable LLM-agent harness. The architecture separates source layer, runtime assembly, a
- [p.7] Table 1: Runtime trace contract: stage-by-stage recorded values, evidence artifacts, and user visibility.
- [p.9] Table 2: Reference-slice company selection. Each corporate group contributes five listed companies
- [p.10] Figure 2: Korean product interface of the reference implementation (mobile), captured with deterministic
- [p.11] Table 3: Worked example of source-backed claim promotion.
- [p.11] Figure 3: Source-to-claim pipeline (generalized). DART filings, issuer IR materials, KRX market rows,
- [p.12] Table 4: Source-backed runtime claim layer in the reference implementation. The per-group counts sum to
- [p.13] Table 5: Contract frame for system-level assessment.
- [p.13] Table 6 are not claim counts. The 30/30 trace contract confirms that every answer preserved the
- [p.14] Table 6: Fixed validation-scenario contract results.
- [p.15] Figure 4: Mobile answer view for a fixed finance-brief scenario in the Korean product interface of the
- [p.16] Table 7: Live-LLM composition-boundary check. Models attach only at the composition boundary; the
- [p.17] Figure 5: Runtime harness flow for the enforcement-layer ablation. A user question is routed, planned,
- [p.18] Table 8: Enforcement-layer ablation over the same model and paired scenarios. Each condition has 120
- [p.18] Table 9: Fixed-scenario latency before and after runtime optimization. Both conditions use the
