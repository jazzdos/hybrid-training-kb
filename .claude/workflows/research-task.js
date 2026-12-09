export const meta = {
  name: 'research-task',
  description: 'Research, check, assemble, review and export one hybrid-training-kb notes file',
  whenToUse: 'One task card end to end. args: {card: JSON from `uv run hkb card <ID>`, date: YYYY-MM-DD, only_questions?: [n], stop_after?: research|check|assemble|review|export}',
  phases: [
    { title: 'Research', detail: 'one section-researcher per question' },
    { title: 'Check', detail: 'hkb fetch and hkb check on each draft' },
    { title: 'Fix', detail: 'section-fixer, two rounds at most per draft' },
    { title: 'Assemble', detail: 'join drafts, merge registers, renumber formula IDs' },
    { title: 'Review', detail: 'notes-reviewer, read-only', model: 'opus' },
    { title: 'Final fix', detail: 'apply must-fix and should-fix items and recheck' },
    { title: 'Verify', detail: 'Opus checks what the final fixer changed', model: 'opus' },
    { title: 'Export', detail: 'covering note and hkb export' },
  ],
}

const PHASES = {
  research: 'Research',
  check: 'Check',
  fix: 'Fix',
  assemble: 'Assemble',
  review: 'Review',
  finalFix: 'Final fix',
  verify: 'Verify',
  export: 'Export',
}
const STOPS = ['research', 'check', 'assemble', 'review', 'export']
const MAX_FIX_ROUNDS = 2

const card = args && args.card
if (!card || !card.id || !Array.isArray(card.questions) || !card.paths) {
  throw new Error('args.card is required: pass the JSON printed by `uv run hkb card <ID>`')
}
if (!/^\d{4}-\d{2}-\d{2}$/.test(String(args.date || ''))) {
  throw new Error('args.date must be YYYY-MM-DD')
}
const stopAfter = args.stop_after || 'export'
if (!STOPS.includes(stopAfter)) {
  throw new Error(`args.stop_after must be one of: ${STOPS.join(', ')}`)
}
const only = Array.isArray(args.only_questions) ? args.only_questions : null
const questions = card.questions.filter((q) => !only || only.includes(q.n))
if (questions.length === 0) {
  throw new Error('args.only_questions selects no question on this card')
}

const ID = card.id
const P = card.paths

const LINES = { type: 'array', items: { type: 'string' } }
const INT = { type: 'integer' }
const STR = { type: 'string' }
const RESEARCH_SCHEMA = {
  type: 'object',
  properties: { question: INT, findings: INT, searches: INT, fail_lines_left: LINES, gaps: LINES, summary: STR },
  required: ['question', 'findings', 'searches', 'fail_lines_left', 'summary'],
}
const COUNTS = {
  type: 'object',
  properties: { fail: INT, warn: INT, findings: INT, pass: INT, uncheckable: INT, numbers_fail: INT },
  required: ['fail', 'warn', 'findings', 'pass', 'uncheckable', 'numbers_fail'],
}
const CHECK_SCHEMA = {
  type: 'object',
  properties: { fetch_exit: INT, fetch_summary: STR, check_exit: INT, counts: COUNTS, fail_lines: LINES, uncheckable_lines: LINES, secondary_pass_lines: LINES },
  required: ['fetch_exit', 'check_exit', 'counts', 'fail_lines', 'uncheckable_lines'],
}
const FIX_SCHEMA = {
  type: 'object',
  properties: { fixed: INT, downgraded: INT, removed: INT, fail_lines_left: LINES, not_applied: LINES, should_fix_gaps: LINES, changed: LINES, summary: STR },
  required: ['fixed', 'downgraded', 'removed', 'fail_lines_left', 'not_applied', 'summary'],
}
const ASSEMBLE_SCHEMA = {
  type: 'object',
  properties: {
    sections_present: { type: 'array', items: INT },
    sections_missing: { type: 'array', items: INT },
    formula_ids: LINES,
    clashes: LINES,
    fail_lines_left: LINES,
    summary: STR,
  },
  required: ['sections_present', 'sections_missing', 'formula_ids', 'clashes', 'fail_lines_left', 'summary'],
}
const ITEM = {
  type: 'object',
  properties: { where: STR, problem: STR, evidence: STR, fix: STR },
  required: ['where', 'problem', 'evidence', 'fix'],
}
const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    must_fix: { type: 'array', items: ITEM },
    should_fix: { type: 'array', items: ITEM },
    uncheckable_confirmed: INT,
    uncheckable_failed: INT,
    size_kb: { type: 'number' },
    verdict: { type: 'string', enum: ['export', 'fix first'] },
    summary: STR,
  },
  required: ['must_fix', 'should_fix', 'uncheckable_confirmed', 'uncheckable_failed', 'size_kb', 'verdict', 'summary'],
}
const VERIFY_SCHEMA = {
  type: 'object',
  properties: { problems: { type: 'array', items: ITEM }, confirmed: INT, summary: STR },
  required: ['problems', 'confirmed', 'summary'],
}
const EXPORT_SCHEMA = {
  type: 'object',
  properties: { exported: { type: 'boolean' }, export_path: STR, note_path: STR, note_words: INT, message: STR },
  required: ['exported', 'message'],
}

const draftPath = (n) => `${P.work_dir}/q${n}.md`
const logPath = (n) => `${P.log_dir}/q${n}.jsonl`
const scratchLine = (name) =>
  `Your scratch folder is ${P.work_dir}/tmp/${name}/. Put every helper script and temporary file there and nowhere else.`
const flagFor = (target) => (target === null ? '' : ` --draft ${target}`)
const snapshotPath = `${P.work_dir}/notes_before_final_fix.md`
const nameFor = (target) => (target === null ? 'final' : `q${target}`)

function researchPrompt(q) {
  const others = card.questions
    .filter((o) => o.n !== q.n)
    .map((o) => `${o.n}. ${o.title}`)
    .join('; ')
  const draftLines = card.questions
    .filter((o) => o.n !== q.n && o.synthesis !== true)
    .map((o) => `${o.n}. ${o.title}: ${draftPath(o.n)}`)
    .join('\n')
  const related =
    q.synthesis === true
      ? `This is a synthesis question. The drafts of the other questions hold most of its evidence:\n${draftLines}\nRead each one that exists before you search. Use their findings by ID in Inferences, and add Cited Findings only for evidence they lack. Follow the Synthesis questions section of your agent instructions.`
      : `Other questions on this card (cross-reference only): ${others || 'none'}.`
  return [
    `Task ${ID}: ${card.title}. Date: ${args.date}.`,
    card.context ? `Context: ${card.context}` : '',
    `Your question is number ${q.n}: ${q.title}.\n${q.text}`,
    related,
    `Out of scope for this task: ${card.out_of_scope}`,
    `Write the draft to ${draftPath(q.n)} and the evidence log to ${logPath(q.n)}.`,
    `Finding IDs: ${ID}-${q.n}-01, ${ID}-${q.n}-02, ... Draft formula IDs: ${ID}-${q.n}a, ${ID}-${q.n}b, ...`,
    `Follow your agent instructions in full, including the self-check with \`uv run hkb check ${ID} --draft ${q.n}\` before you return.`,
    scratchLine(`q${q.n}`),
  ]
    .filter(Boolean)
    .join('\n\n')
}

function checkPrompt(target) {
  const report = target === null ? `${P.work_dir}/check_report.json` : `${P.work_dir}/q${target}_check.json`
  return [
    'Run these commands from the repo root, in the foreground, one after the other. Do not edit any file.',
    `1. uv run hkb fetch ${ID}${flagFor(target)}`,
    '   If it exits with code 2 (network errors), run it once more.',
    `2. uv run hkb check ${ID}${flagFor(target)}`,
    'Report the exit code of each command. Copy every output line that starts with "FAIL" into fail_lines, every line that contains "N4-uncheckable" into uncheckable_lines, and every line that contains "N5-secondary-pass" into secondary_pass_lines, verbatim.',
    `Take counts from the "counts:" line of the check output (the same counts are in ${report}).`,
  ].join('\n')
}

function fixPrompt(target, check, round, mustFix, shouldFix) {
  const file = target === null ? P.notes : draftPath(target)
  const log = target === null ? `${P.log_dir}/ (every q<n>.jsonl)` : logPath(target)
  const parts = [`Task ${ID}, fix round ${round}. File: ${file}. Evidence log: ${log}. Source cache: ${P.sources_dir}.`]
  if (check && check.fail_lines.length) {
    parts.push(`FAIL lines from \`uv run hkb check ${ID}${flagFor(target)}\`:\n${check.fail_lines.join('\n')}`)
  }
  if (mustFix && mustFix.length) {
    parts.push(`Reviewer must-fix items:\n${JSON.stringify(mustFix, null, 2)}`)
  }
  if (shouldFix && shouldFix.length) {
    parts.push(
      `Reviewer should-fix items. Apply each one a source supports; otherwise add a Gaps line that names what is missing and list the item in should_fix_gaps (not in not_applied):\n${JSON.stringify(shouldFix, null, 2)}`,
    )
  }
  if (target === null && round === 1) {
    parts.push(`Before your first edit, copy ${P.notes} to ${snapshotPath}.`)
  }
  parts.push(`Follow your agent instructions, then rerun \`uv run hkb check ${ID}${flagFor(target)}\` and return what is left.`)
  parts.push(scratchLine(`fix-${nameFor(target)}`))
  return parts.join('\n\n')
}

function assemblePrompt() {
  const drafts = card.questions.map((q) => `${q.n}. ${q.title}: ${draftPath(q.n)}`).join('\n')
  return [
    `Task ${ID}: ${card.title}. Date: ${args.date}.`,
    `Out of scope for this task: ${card.out_of_scope}`,
    `Section drafts in order (some may be missing):\n${drafts}`,
    `Evidence logs: ${P.log_dir}/q<n>.jsonl. Write the notes file to ${P.notes}.`,
    `Follow your agent instructions, including \`uv run hkb check ${ID}\` at the end.`,
    scratchLine('assemble'),
  ].join('\n\n')
}

function reviewPrompt(check) {
  const cardText = JSON.stringify(
    { title: card.title, context: card.context, questions: card.questions, out_of_scope: card.out_of_scope },
    null,
    2,
  )
  const checkText = check
    ? `Check counts: ${JSON.stringify(check.counts)}. FAIL lines still open:\n${check.fail_lines.join('\n') || 'none'}`
    : 'The check runner did not return; read the check report file if it exists.'
  return [
    `Task ${ID}: ${card.title}.`,
    `Task card:\n${cardText}`,
    `Notes: ${P.notes}. Evidence logs: ${P.log_dir}/. Check report: ${P.work_dir}/check_report.json. Source cache: ${P.sources_dir}.`,
    checkText,
    'Follow your agent instructions and return the JSON the schema asks for.',
  ].join('\n\n')
}

function verifyPrompt(review, fixes) {
  const rounds = fixes.map((f, i) => ({
    round: i + 1,
    summary: f ? f.summary : null,
    changed: f ? f.changed || [] : [],
    not_applied: f ? f.not_applied || [] : [],
  }))
  return [
    `VERIFY. Task ${ID}: ${card.title}.`,
    `Notes: ${P.notes}. Snapshot taken before the final fix: ${snapshotPath}. Evidence logs: ${P.log_dir}/. Source cache: ${P.sources_dir}.`,
    `Reviewer must-fix items:\n${JSON.stringify(review.must_fix, null, 2)}`,
    `Reviewer should-fix items:\n${JSON.stringify(review.should_fix, null, 2)}`,
    `Final fix rounds (summary, changed, not_applied):\n${JSON.stringify(rounds, null, 2)}`,
    'Follow the Verify mode section of your agent instructions and return the JSON the schema asks for.',
  ].join('\n\n')
}

function checksLine(check, review) {
  const c = check.counts
  const head = `Checks: ${c.findings} findings, ${c.pass} PASS, ${c.uncheckable} UNCHECKABLE`
  if (!c.uncheckable) return `${head}.`
  const ids = [...new Set((check.uncheckable_lines || []).map((l) => (l.match(/\[([A-Z]{2}-\d+-\d+)\]/) || [])[1]).filter(Boolean))]
  const which = ids.length ? ` (${ids.join(', ')})` : ''
  return `${head}${which}. At review time the reviewer confirmed ${review.uncheckable_confirmed} UNCHECKABLE finding(s) against their sources and could not confirm ${review.uncheckable_failed}.`
}

function exportPrompt(check, review) {
  const line = checksLine(check, review)
  return [
    `Task ${ID}: ${card.title}. Notes: ${P.notes}.`,
    `Write the covering note to ${P.work_dir}/covering_note.md: plain Markdown, at most 200 words, British spelling, no em dashes. Per spec section 9 it covers the sections completed, the 3 to 5 most important findings, the provisional formula IDs added, the glossary clashes found and the main gaps. End it with this line:\n${line}`,
    "Take every fact in the note from the notes file and add nothing else. Each main finding restates a Takeaway or a Cited Finding. Each main gap restates one Gaps bullet from the notes in fewer words, without widening it: for example, 'no meta-analysis of X' must not become 'no trial of X'.",
    notApplied.length
      ? `The final fixer did not apply these must-fix or verifier items. List them under the main gaps in the note:\n${notApplied.join('\n')}`
      : '',
    shouldFixGaps.length
      ? `${shouldFixGaps.length} reviewer should-fix item(s) could not be applied. Each is already a Gaps line in the notes, so do not list them one by one; mention the count in one short clause.`
      : '',
    `Then run \`uv run hkb export ${ID}\` from the repo root. If it refuses because of the note, fix the note and run it again; otherwise report the refusal.`,
    scratchLine('export'),
    'Return the JSON the schema asks for.',
  ]
    .filter(Boolean)
    .join('\n\n')
}

function closeoutPrompt(check) {
  const parts = [
    `Task ${ID}, close-out fix. File: ${P.notes}. Evidence log: ${P.log_dir}/ (every q<n>.jsonl). Source cache: ${P.sources_dir}.`,
    'A fresh `hkb fetch` has just run, so sources that timed out earlier may now be cached and checked. Fix only what is listed below and change nothing else. Do not run `hkb fetch`.',
  ]
  if (check.fail_lines.length) {
    parts.push(
      `FAIL lines from \`uv run hkb check ${ID}\`:\n${check.fail_lines.join('\n')}\nWhere a quote differs from the fetched text only in formatting, rewrite it in the fetched text's form with the same words.`,
    )
  }
  const stale = check.secondary_pass_lines || []
  if (stale.length) {
    parts.push(
      `These findings are tagged [secondary], and their Gaps line says a source could not be fetched, but their quotes and numbers now pass against the fetched text:\n${stale.join('\n')}\nFor each one, decide whether the tag still applies. Keep [secondary], its log tag and its S anchor, and delete only the fetch or timeout wording from its Gaps line, when the cited source is a news or press release, media statement, commentary, magazine article, forum post, summary page or reader's notes, or when the finding reports a study, document or figure through another source (wording such as "X reports that study Y found", "as reported by" or "as tabulated by"). Otherwise, when the finding reports what its cited paper's own abstract or full text says, remove [secondary] from the bullet and "secondary" from its log row's tags, and delete its S-anchored Gaps line; keep any real caveat on that line (for example "abstract only") as a plain Gaps line with no S anchor and no fetch claim. When unsure, keep the tag. List every finding ID you changed in changed.`,
    )
  }
  parts.push(`Then rerun \`uv run hkb check ${ID}\` and return what is left.`)
  parts.push(scratchLine('fix-closeout'))
  return parts.join('\n\n')
}

const runCheck = (target, label, phaseTitle) =>
  agent(checkPrompt(target), { label, phase: phaseTitle, model: 'haiku', effort: 'low', schema: CHECK_SCHEMA })

async function fixLoop(target, firstCheck, phaseTitle, mustFix, shouldFix) {
  let check = firstCheck
  let rounds = 0
  const fixes = []
  const name = nameFor(target)
  const itemsPending = () => rounds === 0 && Boolean((mustFix && mustFix.length) || (shouldFix && shouldFix.length))
  while (check && rounds < MAX_FIX_ROUNDS && (check.check_exit !== 0 || itemsPending())) {
    rounds += 1
    const fix = await agent(fixPrompt(target, check, rounds, rounds === 1 ? mustFix : null, rounds === 1 ? shouldFix : null), {
      label: `fix:${name}:r${rounds}`,
      phase: phaseTitle,
      agentType: 'section-fixer',
      model: 'sonnet',
      effort: 'high',
      schema: FIX_SCHEMA,
    })
    fixes.push(fix)
    if (fix && fix.not_applied && fix.not_applied.length) {
      log(`${name} fix round ${rounds}: ${fix.not_applied.length} item(s) not applied: ${fix.not_applied.join(' | ')}`)
    }
    check = await runCheck(target, `recheck:${name}:r${rounds}`, phaseTitle)
  }
  return { check, rounds, fixes }
}

// Research, check and fix each question independently.
phase(PHASES.research)
const researchStage = (q) =>
  agent(researchPrompt(q), {
    label: `research:q${q.n}`,
    phase: PHASES.research,
    agentType: 'section-researcher',
    model: 'sonnet',
    effort: 'high',
    schema: RESEARCH_SCHEMA,
  })
const checkStage = async (research, q) => ({
  question: q.n,
  research,
  check: await runCheck(q.n, `check:q${q.n}`, PHASES.check),
})
const fixStage = async (prev, q) => {
  const fixed = await fixLoop(q.n, prev.check, PHASES.fix, null, null)
  return { ...prev, check: fixed.check, fix_rounds: fixed.rounds, fixes: fixed.fixes }
}
const stages = [researchStage]
if (stopAfter !== 'research') stages.push(checkStage)
if (stopAfter !== 'research' && stopAfter !== 'check') stages.push(fixStage)
// Synthesis questions run after the others, so the drafts they read exist.
const base = questions.filter((q) => q.synthesis !== true)
const synth = questions.filter((q) => q.synthesis === true)
const results = []
for (const group of [base, synth]) {
  if (group.length === 0) continue
  const out = await pipeline(group, ...stages)
  group.forEach((q, i) => results.push({ n: q.n, section: out[i] }))
}
const sections = results.sort((a, b) => a.n - b.n).map((r) => r.section)
for (const s of sections) {
  if (s && s.check) log(`q${s.question}: ${s.check.counts.fail} FAIL, ${s.check.counts.uncheckable} UNCHECKABLE`)
}
if (stopAfter === 'research' || stopAfter === 'check') {
  return { task: ID, stopped_after: stopAfter, sections }
}

phase(PHASES.assemble)
const assembled = await agent(assemblePrompt(), {
  label: 'assemble',
  phase: PHASES.assemble,
  agentType: 'notes-assembler',
  model: 'sonnet',
  effort: 'high',
  schema: ASSEMBLE_SCHEMA,
})
if (!assembled) {
  log('The assembler did not return; stopping before the check, review and export.')
  return { task: ID, stopped_after: 'assemble', sections, assembled: null, exported: false }
}
const assembledCheck = await runCheck(null, 'check:final', PHASES.assemble)
if (stopAfter === 'assemble') {
  return { task: ID, stopped_after: stopAfter, sections, assembled, final_check: assembledCheck }
}

phase(PHASES.review)
const review = await agent(reviewPrompt(assembledCheck), {
  label: 'review',
  phase: PHASES.review,
  agentType: 'notes-reviewer',
  model: 'opus',
  effort: 'xhigh',
  schema: REVIEW_SCHEMA,
})
if (!review) {
  log('The reviewer did not return; stopping before the final fix and export.')
  return { task: ID, stopped_after: 'review', sections, assembled, final_check: assembledCheck, review: null, exported: false }
}
if (stopAfter === 'review') {
  return { task: ID, stopped_after: stopAfter, sections, assembled, final_check: assembledCheck, review }
}

phase(PHASES.finalFix)
const startCheck = assembledCheck || (await runCheck(null, 'check:final:retry', PHASES.finalFix))
const final = await fixLoop(null, startCheck, PHASES.finalFix, review.must_fix, review.should_fix)
const notApplied = final.fixes.flatMap((f) => (f && f.not_applied) || [])
const shouldFixGaps = final.fixes.flatMap((f) => (f && f.should_fix_gaps) || [])
const failLinesLeft = final.fixes.flatMap((f) => (f && f.fail_lines_left) || [])

if (!final.check || final.check.check_exit !== 0) {
  phase(PHASES.export)
  log('FAIL lines remain after the final fix rounds; not exporting.')
  return {
    task: ID,
    stopped_after: 'final fix',
    sections,
    assembled,
    review,
    final_check: final.check,
    exported: false,
    fixes: final.fixes,
    not_applied: notApplied,
    should_fix_gaps: shouldFixGaps,
    fail_lines: final.check ? final.check.fail_lines : [],
  }
}

let verify = null
let verifyFix = null
if (final.rounds === 0) {
  log('No final fix ran; nothing to verify.')
} else {
  phase(PHASES.verify)
  verify = await agent(verifyPrompt(review, final.fixes), {
    label: 'verify',
    phase: PHASES.verify,
    agentType: 'notes-reviewer',
    model: 'opus',
    effort: 'xhigh',
    schema: VERIFY_SCHEMA,
  })
  if (!verify) {
    log('The verifier did not return; stopping before export so the final fixes are not shipped unreviewed.')
    return {
      task: ID,
      stopped_after: 'verify',
      sections,
      assembled,
      review,
      final_check: final.check,
      exported: false,
      fixes: final.fixes,
      verify: null,
      not_applied: notApplied,
      should_fix_gaps: shouldFixGaps,
    }
  } else if (verify.problems.length) {
    verifyFix = await agent(fixPrompt(null, final.check, 'v1', verify.problems), {
      label: 'fix:final:v1',
      phase: PHASES.verify,
      agentType: 'section-fixer',
      model: 'sonnet',
      effort: 'high',
      schema: FIX_SCHEMA,
    })
    if (verifyFix && verifyFix.not_applied && verifyFix.not_applied.length) {
      log(`final verify fix: ${verifyFix.not_applied.length} item(s) not applied: ${verifyFix.not_applied.join(' | ')}`)
      notApplied.push(...verifyFix.not_applied)
    }
    final.check = await runCheck(null, 'recheck:final:v1', PHASES.verify)
    if (!final.check || final.check.check_exit !== 0) {
      log('FAIL lines remain after the verify fix round; not exporting.')
      return {
        task: ID,
        stopped_after: 'verify',
        sections,
        assembled,
        review,
        final_check: final.check,
        exported: false,
        fixes: final.fixes,
        verify,
        verify_fix: verifyFix,
        not_applied: notApplied,
        should_fix_gaps: shouldFixGaps,
        fail_lines: final.check ? final.check.fail_lines : [],
      }
    }
  }
}

phase(PHASES.export)
let closeoutFix = null
const closeout = await runCheck(null, 'check:closeout', PHASES.export)
if (!closeout) {
  log('The close-out check did not return; stopping before export so the notes are not shipped without a fresh fetch and check.')
  return {
    task: ID,
    stopped_after: 'close-out',
    sections,
    assembled,
    review,
    final_check: final.check,
    exported: false,
    fixes: final.fixes,
    verify,
    verify_fix: verifyFix,
    not_applied: notApplied,
    should_fix_gaps: shouldFixGaps,
  }
}
final.check = closeout
const staleSecondary = closeout.secondary_pass_lines || []
if (closeout.check_exit !== 0 || staleSecondary.length) {
  closeoutFix = await agent(closeoutPrompt(closeout), {
    label: 'fix:closeout',
    phase: PHASES.export,
    agentType: 'section-fixer',
    model: 'sonnet',
    effort: 'high',
    schema: FIX_SCHEMA,
  })
  if (closeoutFix && closeoutFix.not_applied && closeoutFix.not_applied.length) {
    log(`close-out fix: ${closeoutFix.not_applied.length} item(s) not applied: ${closeoutFix.not_applied.join(' | ')}`)
    notApplied.push(...closeoutFix.not_applied)
  }
  final.check = await runCheck(null, 'recheck:closeout', PHASES.export)
  if (!final.check || final.check.check_exit !== 0) {
    log('FAIL lines remain after the close-out fix; not exporting.')
    return {
      task: ID,
      stopped_after: 'close-out',
      sections,
      assembled,
      review,
      final_check: final.check,
      exported: false,
      fixes: final.fixes,
      verify,
      verify_fix: verifyFix,
      closeout_fix: closeoutFix,
      not_applied: notApplied,
      should_fix_gaps: shouldFixGaps,
      fail_lines: final.check ? final.check.fail_lines : [],
    }
  }
}

const exported = await agent(exportPrompt(final.check, review), {
  label: 'export',
  phase: PHASES.export,
  model: 'sonnet',
  effort: 'medium',
  schema: EXPORT_SCHEMA,
})
return {
  task: ID,
  stopped_after: 'export',
  sections,
  assembled,
  review,
  final_check: final.check,
  fixes: final.fixes,
  verify,
  verify_fix: verifyFix,
  closeout_fix: closeoutFix,
  not_applied: notApplied,
  should_fix_gaps: shouldFixGaps,
  fail_lines_left: failLinesLeft,
  exported: Boolean(exported && exported.exported),
  export: exported,
}
