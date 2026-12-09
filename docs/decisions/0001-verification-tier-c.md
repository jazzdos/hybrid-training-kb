# 0001 Verification tier C: scripts plus one reviewer per file

## Status

Accepted, 2026-12-09. Amended by 0005 (a verify step after the final fix).

## Context

`pillars/research.md` in the standards asks for three `claim-verifier`
checks per claim, promoted on 2-of-3 agreement. The 13 tasks hold about 85
questions and roughly 15 findings each, so that rule would mean about 4,000
Opus verifier runs. Three tiers were offered on 2026-12-09:

- A: script checks on every citation and number, plus three-vote
  verification on load-bearing claims only.
- B: three-vote verification on every finding.
- C: script checks only, plus one Opus reviewer per file.

## Decision

Jarrod chose C on 2026-12-09, with A offered as an optional pass once all
13 files are done.

The scripts fetch every cited source independently of the research agents,
check that each PMID and DOI resolve to the same paper with matching title,
first author and year, flag retractions, and check that each finding's
numbers appear in its quote and the quote appears in the fetched text.
Findings whose source text cannot be fetched are marked UNCHECKABLE and go
to the reviewer. `hkb export` refuses a file with any script FAIL.

## Consequences

- This is a deliberate departure from the three-vote rule in
  `pillars/research.md` for this project.
- Under C nothing mechanical checks that a finding says no more than its
  quote (for example, a dropped population qualifier). Only the Opus
  reviewer reads for this.
- The optional A pass adds a Haiku quote check on every finding and
  three-vote `claim-verifier` checks on the claims the plans depend on:
  formulas, HRV and sleep thresholds, energy-availability cut-offs, protein
  and caffeine doses.
