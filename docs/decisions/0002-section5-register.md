# 0002 Handoff section 5 is the term register

## Status

Accepted, 2026-12-09.

## Context

The spec asks researchers to attach `GLOSSARY.md`, which holds formulas
F23 to F72 from the Conditioning, Running, Cycling, Swimming and Athletic
Development knowledge bases. No copy exists on lux or on the External drive
(searched 2026-12-09).

## Decision

Jarrod chose on 2026-12-09 to use the list in spec section 5 as the
register. `config/register_section5.yaml` holds it as data: the defined
abbreviations, formulas F1 to F22, the banned, reserved and clash rules,
and the symbols reserved by F23 to F72 (*S*, *T*, *D*, CS, CP, *W*′, CSS,
NPw, IF, FTP, HRR, *H*_J, *g*₀).

## Consequences

- Clash checks cover the section 5 list only. A new term that clashes with
  an F23 to F72 symbol not named in section 5 will not be caught here; the
  later merge step that owns GLOSSARY.md has to catch it.
- If GLOSSARY.md turns up, it is added to the register and the linter is
  rerun over every finished file.
