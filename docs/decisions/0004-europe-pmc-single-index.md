# 0004 Europe PMC as the single PubMed index for hkb

## Status

Accepted, 2026-12-09.

## Context

The design named NCBI E-utilities for PubMed records and OpenAlex for DOI
metadata and retraction flags. While planning, live calls on 2026-12-09
showed that one Europe PMC search (`resultType=core`) returns the PMID,
DOI, PMCID, title, authors, year, journal, abstract, open-access licence
and publication types, and that its publication types include
`Retracted Publication`. Crossref `updated-by` entries of type
`retraction` give a second retraction signal for any DOI.

## Decision

`hkb fetch` uses Europe PMC for PMIDs (and DOIs it indexes), Europe PMC
open-access JATS for full text, Crossref for DOI metadata and retraction
notices, and plain HTTP for web pages and PDFs. NCBI E-utilities and
OpenAlex are not called.

## Consequences

- Two services instead of four, one rate limit to respect per service, and
  fewer response shapes to test.
- A paper that Europe PMC does not index and that has no DOI can only be
  cited by URL.
- If Europe PMC is down, `hkb fetch` exits 2 and the check runner retries
  once; the citations stay unchecked until it returns.
