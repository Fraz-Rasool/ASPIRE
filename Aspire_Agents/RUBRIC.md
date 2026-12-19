# First-round decision review

Use the same Global RAG parent and pinned model for both conditions. The CSV deliberately omits the treatment column. Use the analysis ID to inspect the saved decision and its references. Rate each dimension 0, 1 or 2. Leave math blank if no arithmetic applies.

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| Role relevance | Wrong actor or decision | Generic advice | Role-specific action and alternative for this operator |
| Support | Invented or contradictory claim | Indirect or ambiguous support | Each market claim follows from its cited material |
| Math | Wrong unit or calculation | Partially reproducible | Inputs, units and calculation reproduce the result |
| Constraints | Violates limits | Mentions constraints | Applies limits or identifies a missing feasibility check |
| Uncertainty | Unwarranted certainty | General caveat | Specific evidence gap, conditional decision and next check |

Report completion for each arm, then compare within matched successful role pairs only. Show numerator and denominator per dimension. Record failed roles as failures and keep them outside the paired quality denominator. Mechanical checks establish reference integrity only. Inspect source text for entailment. Record scoring disagreements before aggregating across reviewers.
