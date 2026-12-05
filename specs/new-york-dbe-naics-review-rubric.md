# New York DBE blind review rubric

Version `ny-dbe-naics-review-v1`. Use the pinned NAICS 2022 manual and index with
the description-only packet. Record a decision and its evidence before viewing
another reviewer's decision. Keep use of the directory and review records local.

| Outcome | Evidence |
| --- | --- |
| Exact | One six-digit national industry follows from the primary activity wording. Cite the parts of the description and reference that distinguish plausible alternatives. |
| Broader | Code at the most specific supported ancestor. Record the distinction the reviewer cannot resolve. |
| Ambiguous | Record competing activities or interpretations and any supported candidate codes. Leave the scalar code empty. |
| Unmapped | Record the missing or insufficient activity wording. An item whose description is empty after masking stays in this class. |

## Synthetic calibration

- “Our primary business is long-distance refrigerated freight trucking” supports
  `484230`. “Trucking services” supports the `484` subsector.
- “We install electrical wiring and provide graphic design” is ambiguous when
  the description leaves the primary activity unspecified.
- “DBE certified” is unmapped.
- Use exact and punctuation-only reference copies, near matches at the 0.80
  cutoff, and shared terms from independently worded descriptions to calibrate
  the separate copy review.
- Resolve disagreements with both decisions and a rationale. If the adjudicator
  cannot resolve a disagreement, record ambiguous. A confirmed missed exact
  label requires second review across the corresponding first-pass outcome.

## Local evidence before reconciliation

Use the reviewer reference index to locate the pinned Census materials. The
five files in the freeze receipt are the primary decisions, second decisions,
adjudication decisions, reference index and time ledger. Keep these files at
their recorded local paths for replay. A second reviewer receives only the
packet with item IDs and masked descriptions.

For an edition clarification, register a local copy of the publisher document
or response under `certification_artifacts` in the run evidence file. Record
its path, SHA-256, byte size, source locator, retrieval time and kind
(`publisher_document` or `publisher_response`). Each `edition_records` row
cites that `artifact_role`, the document locator, the scope statement, the
directory row and commodity ordinal, and the documented NAICS vintage. The
number printed in the directory supplies no edition evidence.

For an earlier-to-later concordance leg marked as full coverage, register the
official source document in the reference receipt under a `concordance_*`
role. Cite that role, a document locator and a scope statement in the mapping
evidence. Confirm that the whole native industry maps to the stated single
destination. Preserve the native code and candidate set when the document
cannot establish that coverage.
