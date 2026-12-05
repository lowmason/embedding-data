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
