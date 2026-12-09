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
    { title: 'Final fix', detail: 'apply must-fix items and recheck' },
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
  properties: { fetch_exit: INT, fetch_summary: STR, check_exit: INT, counts: COUNTS, fail_lines: LINES, uncheckable_lines: LINES },
  required: ['fetch_exit', 'check_exit', 'counts', 'fail_lines', 'uncheckable_lines'],
}
const FIX_SCHEMA = {
  type: 'object',
  properties: { fixed: INT, downgraded: INT, removed: INT, fail_lines_left: LINES, not_applied: LINES, summary: STR },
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
const EXPORT_SCHEMA = {
  type: 'object',
  properties: { exported: { type: 'boolean' }, export_path: STR, note_path: STR, note_words: INT, message: STR },
  required: ['exported', 'message'],
}

const draftPath = (n) => `${P.work_dir}/q${n}.md`
const logPath = (n) => `${P.log_dir}/q${n}.jsonl`
const flagFor = (target) => (target === null ? '' : ` --draft ${target}`)
const nameFor = (target) => (target === null ? 'final' : `q${target}`)

function researchPrompt(q) {
  const others = card.questions
    .filter((o) => o.n !== q.n)
    .map((o) => `${o.n}. ${o.title}`)
    .join('; ')
  return [
    `Task ${ID}: ${card.title}. Date: ${args.date}.`,
    card.context ? `Context: ${card.context}` : '',
    `Your question is number ${q.n}: ${q.title}.\n${q.text}`,
    `Other questions on this card (cross-reference only): ${others || 'none'}.`,
    `Out of scope for this task: ${card.out_of_scope}`,
    `Write the draft to ${draftPath(q.n)} and the evidence log to ${logPath(q.n)}.`,
    `Finding IDs: ${ID}-${q.n}-01, ${ID}-${q.n}-02, ... Draft formula IDs: ${ID}-${q.n}a, ${ID}-${q.n}b, ...`,
    `Follow your agent instructions in full, including the self-check with \`uv run hkb check ${ID} --draft ${q.n}\` before you return.`,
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
    'Report the exit code of each command. Copy every output line that starts with "FAIL" into fail_lines, and every line that contains "N4-uncheckable" into uncheckable_lines, verbatim.',
    `Take counts from the "counts:" line of the check output (the same counts are in ${report}).`,
  ].join('\n')
}

function fixPrompt(target, check, round, mustFix) {
  const file = target === null ? P.notes : draftPath(target)
  const log = target === null ? `${P.log_dir}/ (every q<n>.jsonl)` : logPath(target)
  const parts = [`Task ${ID}, fix round ${round}. File: ${file}. Evidence log: ${log}. Source cache: ${P.sources_dir}.`]
  if (check && check.fail_lines.length) {
    parts.push(`FAIL lines from \`uv run hkb check ${ID}${flagFor(target)}\`:\n${check.fail_lines.join('\n')}`)
  }
  if (mustFix && mustFix.length) {
    parts.push(`Reviewer must-fix items:\n${JSON.stringify(mustFix, null, 2)}`)
  }
  parts.push(`Follow your agent instructions, then rerun \`uv run hkb check ${ID}${flagFor(target)}\` and return what is left.`)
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

function exportPrompt(check, review) {
  const c = check.counts
  const line = `Checks: ${c.findings} findings, ${c.pass} PASS, ${c.uncheckable} UNCHECKABLE (${review.uncheckable_confirmed} confirmed by the reviewer, ${review.uncheckable_failed} not confirmed).`
  return [
    `Task ${ID}: ${card.title}. Notes: ${P.notes}.`,
    `Write the covering note to ${P.work_dir}/covering_note.md: plain Markdown, at most 200 words, British spelling, no em dashes. Per spec section 9 it covers the sections completed, the 3 to 5 most important findings, the provisional formula IDs added, the glossary clashes found and the main gaps. End it with this line:\n${line}`,
    'Take every fact in the note from the notes file. Add nothing else.',
    notApplied.length
      ? `The final fixer did not apply these reviewer must-fix items. List them under the main gaps in the note:\n${notApplied.join('\n')}`
      : '',
    `Then run \`uv run hkb export ${ID}\` from the repo root. If it refuses because of the note, fix the note and run it again; otherwise report the refusal.`,
    'Return the JSON the schema asks for.',
  ]
    .filter(Boolean)
    .join('\n\n')
}

const runCheck = (target, label, phaseTitle) =>
  agent(checkPrompt(target), { label, phase: phaseTitle, model: 'haiku', effort: 'low', schema: CHECK_SCHEMA })

async function fixLoop(target, firstCheck, phaseTitle, mustFix) {
  let check = firstCheck
  let rounds = 0
  const fixes = []
  const name = nameFor(target)
  const mustFixPending = () => rounds === 0 && Boolean(mustFix && mustFix.length)
  while (check && rounds < MAX_FIX_ROUNDS && (check.check_exit !== 0 || mustFixPending())) {
    rounds += 1
    const fix = await agent(fixPrompt(target, check, rounds, rounds === 1 ? mustFix : null), {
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
  const fixed = await fixLoop(q.n, prev.check, PHASES.fix, null)
  return { ...prev, check: fixed.check, fix_rounds: fixed.rounds, fixes: fixed.fixes }
}
const stages = [researchStage]
if (stopAfter !== 'research') stages.push(checkStage)
if (stopAfter !== 'research' && stopAfter !== 'check') stages.push(fixStage)
const sections = await pipeline(questions, ...stages)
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
const final = await fixLoop(null, startCheck, PHASES.finalFix, review.must_fix)
const notApplied = final.fixes.flatMap((f) => (f && f.not_applied) || [])
const failLinesLeft = final.fixes.flatMap((f) => (f && f.fail_lines_left) || [])

phase(PHASES.export)
if (!final.check || final.check.check_exit !== 0) {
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
    fail_lines: final.check ? final.check.fail_lines : [],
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
  not_applied: notApplied,
  fail_lines_left: failLinesLeft,
  exported: Boolean(exported && exported.exported),
  export: exported,
}
