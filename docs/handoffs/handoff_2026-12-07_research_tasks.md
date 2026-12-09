# Research handoff: evidence notes for a 12-month hybrid training plan

> Prepared 2026-12-07. This document is self-contained: it holds everything needed to do the
> research without access to the project. Send back one Markdown file per task (section 9).
> Attach `GLOSSARY.md` if you can. Section 5 summarises it for when you can't.

## Contents

1. What this is and how to use it
2. Who the research is for
3. What is already researched (do not repeat)
4. Evidence standard and grading
5. Terminology rules (shared glossary)
6. Output file format
7. Working method
8. Task cards (13 tasks)
9. Returning the work, and checklist

---

## 1. What this is and how to use it

I'm building a general, evidence-based knowledge base for planning 12-month training, nutrition and
health programmes for many different people. The strength and endurance research is done. **Thirteen research tasks
remain**, covering Strongman (implements), Mobility, Nutrition and Health (sleep, mental, social).

Each task produces **one Markdown file of raw research notes**. These are not polished articles. A later
writing step turns them into the finished knowledge base, so completeness, accurate numbers and correct
citations matter more than prose.

**Running a task with an AI assistant.** Use one with web search and page fetching, e.g. Claude with
research or web search enabled. Start a fresh conversation per task and paste in, in this order:

- sections 2–7 of this document (the shared rules);
- the one task card from section 8;
- `GLOSSARY.md` if you have it.

Then ask for the notes file, or save its output as the file. One task is roughly one long research
session (about 25–40 searches).

You can take any subset of tasks. The tasks are independent: none needs another's output.

---

## 2. Who the research is for

**Research general best practice, not one person.** The notes describe what the evidence says for the
target population below. Don't assume any personal details (body mass, lifts, age, location, devices).

**Target population.** Healthy adults aged 18 and over, of any sex, from novice to well-trained, training
mostly for health and fitness rather than competition. The focus is **hybrid training**: strength work
combined with endurance work (running, cycling, swimming), plus mobility, nutrition and health habits.
This research base will be applied to **many different people**, so cover the range: where findings,
equations or recommendations differ by sex, age, training status, body size, equipment or climate, give
each version and say who it applies to. Tailoring to one person happens later, in their plan.

"Strongman" means strongman-style exercises (carries and implements) built into training, not a
competition goal.

**Typical weekly template** (the minimum most plans start from; it varies by person)

| Session type | Per week |
|---|---|
| Strength | 2 |
| Running | 1 |
| Swimming | 1 (from learners to competent swimmers) |
| Cycling | 1 (outdoors or on an indoor trainer) |
| Mobility / yoga / flexibility | Frequency to be set from this research |

Volume can rise block to block.

**Setting.** Both commercial gyms and home gyms. A common home set-up is a barbell, rack and bench, hex
(trap) bar, kettlebells, gymnastic rings, ab wheel and farmer's carry handles. Where a method needs
commercial-gym machines, give the home-gym alternative too. Pool length varies between venues (25 m,
50 m, yards), and climates range from cool to hot.

**How the plans that use this research are structured**

- 12 months, split into 4–6-week blocks (base → build → peak/test → deload). Each block ends in a
  test day or week and is adjusted at its end.
- Weekly check-in log, plus a review at the end of each block.
- **Integration rule: "health floors, training spine."**
  - Fixed first: a sleep window, 1–2 full rest days a week, and protected social time.
  - Inside those floors, the training calendar drives everything. Each day has a type
    (Easy / Moderate / Hard / Rest), and the type sets that day's nutrition targets.
- **Weekly autoregulation.** If HRV or sleep falls below the personal baseline, swap a hard session for an
  easy one. *The exact thresholds must come from this research* (tasks HV and SL).
- **Body composition is phased by block.** The direction (fat loss / maintain / lean gain) is chosen at
  each block review.
- **Logging.** A consumer wrist wearable captures activities, sleep, HRV and stress. A simple dashboard
  logs the rest: lifts done, bodyweight, food, mood and energy. Treat devices as data sources: choose
  methods on the evidence, then say which devices can supply them.
- **Health priorities**, all equal: sleep quality and schedule; stress and workload; motivation and
  habits; social connection.

---

## 3. What is already researched (do not repeat)

These are finished or in progress. **Don't research them again**: name them as a cross-reference,
e.g. "(see Gym KB 05)", and move on.

| Knowledge base | Covers |
|---|---|
| Gym KB 01 | Strength adaptation, specificity, individual variability, training-status classification |
| Gym KB 02 | Strength programming variables (load, volume, frequency, failure, rest, ROM), position stands |
| Gym KB 03 | Periodisation models, deloads, tapering, block length, progression schemes, named programs (5/3/1 etc.) |
| Gym KB 04 | 1RM testing, e1RM, RPE/RIR, autoregulation, VBT, session-RPE load (sRPE × min), ACWR critique, a basic HRV low-flag rule (F19), meaningful change, detraining |
| Gym KB 05 | Concurrent strength + endurance training: interference, sequencing, strength for endurance performance, weekly templates, brief concurrent nutrition |
| Gym KB 06 | Exercise selection and technique, incl. kettlebell efficacy, rings, core, loaded carries (brief), belts |
| Gym KB 07 | Warm-up (RAMP), acute stretching and foam rolling *as warm-up*, injury epidemiology for lifting, home-gym safety |
| Athletic Development | Sprinting, agility, plyometrics, jumps, power |
| Conditioning (shared) | Intensity zones, intensity distribution, HIIT vs MICT, TRIMP, cross-training transfer, wrist-HR accuracy, heat acclimation physiology, aerobic detraining |
| Running | Training methods, testing, pace tools, economy, technique, footwear, injury prevention and load |
| Cycling | FTP/critical power, power metrics, sessions, bike fit, indoor training, sweat-rate formula |
| Swimming | Technique learning, CSS testing, swim sessions, swim metrics, shoulder health |

---

## 4. Evidence standard and grading

**Evidence-first.**

- **Core sources:** meta-analyses, umbrella reviews, systematic reviews, and position stands or consensus
  statements (ACSM, NSCA, ISSN, IOC, AASM, Sleep Research Society, WHO, Australian guidelines, etc.).
- **Next tier:** large RCTs and prospective cohorts.
- **Practitioner sources** (books, coaching sites, apps, manufacturer pages) are allowed but must be tagged.

**Grade every finding with exactly one label.** Where a source sits between two grades, use the lower.

| Label | Meaning |
|---|---|
| **[Strong]** | Several concordant meta-analyses, umbrella reviews or standards with large samples in relevant populations |
| **[Moderate]** | One good meta-analysis; concordant reviews with notable heterogeneity; consistent RCTs; or a consensus built on an evidence review |
| **[Limited]** | Small or few studies, a single RCT, cross-sectional or acute data, narrative review, expert consensus, extrapolation |

**Tags, added alongside the grade:**

- `[practitioner]`: coaching or practitioner source.
- `[preprint]`: not peer reviewed.
- `[secondary]`: the number came from a search snippet, press release or secondary summary rather than the
  abstract or full text. Also list it under Gaps.

**Hard rules**

- **Never invent a number, author, year, title or DOI.** If something couldn't be verified, say so under
  Gaps. An honest gap is worth far more than a plausible-looking citation.
- Report effect sizes with CI, number of studies (k) and participants (n) where available.
- Prefer the newest meta-analysis or position stand on each question, and note where newer evidence departs
  from an older position stand.

---

## 5. Terminology rules (shared glossary)

The whole knowledge base uses **one term register**: one symbol per quantity, one definition, one
unit. A formula is defined **once**. Rearrangements and special cases are uses of it, not new formulas.

**Units:** kg, km, min/km pace, W, m, kcal, g/kg/day, h. Swim pace is time per 100 m.

**Abbreviations already defined. Reuse them unchanged and never give them a second meaning:**

> %1RM, %e1RM, %TM, 1RM, xRM, e1RM, TM, ΔTM, ACSM, ACWR, AMPK, AMRAP, APRE, AU, BM (body mass, kg), CE,
> CI (confidence interval), COD, CR-10, CrI, CSA, CV, DUP, EMG, ES, GRADE, HIIT, HRV (ms), HRV Status,
> I², IAP, ICC, IUSCA, LP (linear periodisation only), MD, MDC95, MICT, MMF, MVC, NP (= non-periodised),
> NSCA, OHP, OR, PBT, PEDro, PNF, PR, QoE, *r*, R², RAMP, RCT, RDL, RFESS, RIR, RMSSD, lnRMSSD, ROM
> (degrees), RPE (set-level, RIR-based: RPE = 10 − RIR), RTF, RTS (= Reactive Training Systems), SAID,
> SD, SDNN, SEE, SIT, SMD, sRPE (session RPE on CR-10, AU), SWC, *t* (time, min), TE (typical error),
> TL (training load = sRPE × *t*), Monotony, Strain, *v* (velocity, m·s⁻¹), VBT, VL (volume load, kg),
> VLoss (velocity loss, %), VO₂max, *w* (load, kg), *x* (reps).

**Formulas already registered, cited by ID:**

| ID | Formula |
|---|---|
| F1 | Relative load (%1RM) |
| F2 | Training max |
| F3 | Rep-based e1RM |
| F4 | Reps to failure |
| F5 | RPE = 10 − RIR |
| F6 | Prediction error |
| F7 | Load–velocity profile |
| F8 | Velocity loss |
| F9 | Volume load |
| F10 | Fractional weekly sets |
| F11 | Session load TL = sRPE × *t* |
| F12 | Daily and weekly load |
| F13 | Monotony |
| F14 | Strain |
| F15 | Typical error |
| F16 | Coefficient of variation |
| F17 | Smallest worthwhile change = 0.2 × between-subject SD |
| F18 | MDC95 = 1.96 · √2 · TE |
| F19 | **HRV low flag:** flag when today's lnRMSSD < baseline mean − 1 SD, over a ~10-day baseline |
| F20 | Relative strength |
| F21 | Generator %TM schedule |
| F22 | Fixed-increment TM progression |
| F23–F72 | Conditioning, Running, Cycling, Swimming and Athletic Development formulas (see the attached GLOSSARY.md) |

**Banned, reserved and clash rules**

- "BP" is never used (bench press vs blood pressure). Write "bench press" or "blood pressure".
- HR means **heart rate**. Spell out *hazard ratio*. Heart rate reserve is HRR.
- **IF** is taken by *intensity factor* (cycling). Spell out *intermittent fasting*. Use TRE for
  time-restricted eating.
- TE means typical error. Spell out *time to exhaustion*. Write the SEM a source reports as TE.
- RPE means the set-level lifting scale (F5). Name endurance or other effort scales explicitly
  (e.g. "Borg 6–20", "CR-10").
- *h* is the unit "hour". Don't use it as a variable.
- *g* means Hedges' g. Don't use it for grams-as-a-variable or gravity.
- Reserved by other knowledge bases (merged 2026-12-07, formulas F23–F72; the attached GLOSSARY.md
  has them all):
  - *S* is speed in every mode (m·s⁻¹), *T* is the duration of one effort (s), *D* is a distance (m);
  - CS, CP and *W*′, CSS, NPw (normalised power), IF (intensity factor), FTP, HRR (heart rate reserve);
  - *H*_J (jump height), *g*₀ (gravity).
- **F1 is now general relative intensity** (100 × measure / reference maximum or threshold). Any new
  "% of something" quantity is a use of F1, not a new formula. Likewise **F8** is the general
  percentage-decrement form (e.g. % body-mass loss).

**Your own new formulas** get provisional IDs with your task's prefix (e.g. `NB-1`, `NB-2`), so they
can't collide with anyone else's. Final numbers are assigned later.

---

## 6. Output file format

One Markdown file per task, at the filename on the task card. British spelling, plain direct English.
Match this skeleton:

```markdown
# <Title>

> Researcher notes, <date>. Scope: … Out of scope (covered elsewhere): … (name where).
> Evidence tags: [Strong] / [Moderate] / [Limited]; [practitioner]; [preprint]; [secondary].
> Reused glossary terms: … Provisional formula IDs: <PREFIX>-1 … (see register).

## 1. <Research question from the task card>

### Takeaway
2–4 sentences that answer the question.

### Cited Findings
- One bullet per finding: the finding with its numbers, its grade, and a citation.
  Full citation at first use in each section (Authors Year, *Title*, Journal, DOI or PMID link).
  Later uses in the same section: Author Year.

### Inferences
Practical implications for recreational adults doing hybrid training. No new facts here.
Implications, not a plan, and nothing tailored to one person.

### Gaps
What couldn't be verified, what doesn't exist in the literature, what was only seen second-hand.

## 2. …  (one ## section per question on the task card)

## Symbol and formula register (whole document)

**Terms**

| Term / abbreviation | Definition | Unit | Status (reused / new / clash) and note |
|---|---|---|---|

**Formulas**

| Provisional ID | Name | Formula | Variables (all listed in Terms) | Source |
|---|---|---|---|---|
```

**Register rules**

- One row per *distinct* relationship. If your formula is a rearrangement or special case of F1–F22 or of
  another of your rows, don't add a row: say which ID it uses.
- Give formulas exactly as the source states them, with the source named.
- Flag every clash with section 5.

**Depth.** Full reference: physiology, methods, dose-response, open debates. The completed notes run
about 50–100 KB each. Where depth and breadth conflict, choose depth.

---

## 7. Working method

1. **Save as you go.** Write the header and question list first, then add each section as you finish
   it, so a cut-off session keeps its finished sections.
2. **Search with intent.** Start each question with the newest meta-analysis or position stand. Prefer one
   good fetch of an abstract or PubMed/PMC page over many snippet searches.
3. **Watch the budget.** Aim for about 25–40 searches per task. If searching stops working, finish writing
   from what you have and list the open items under Gaps.
4. **Stay in scope.** Each task card lists what belongs to other tasks. Mention those topics only as
   cross-references.

---

## 8. Task cards

Thirteen tasks in four groups:

| Group | Tasks |
|---|---|
| Strongman | SM, SC |
| Mobility | MO, YG |
| Nutrition | NB, NM, NT, NA |
| Health | SL, HV, ME, MH, SO |

### Task SM: Loaded carries and strongman implements

- **File:** `Strongman knowledge base/carries_implements.md`
- **Prefix:** `SM-`
- **Context:** strongman here means implement and carry exercises built into training, in commercial or
  home gyms (e.g. farmer's carry handles, hex bar, kettlebells, sandbags).

**Questions**

1. **Carry biomechanics:** farmer's, suitcase, front-rack/goblet kettlebell and overhead carries. Cover spinal
   load, trunk and hip-abductor demands, and comparison with other trunk exercises.
2. **Training effects of carries:** grip strength, trunk endurance, transfer to lifting strength, work capacity.
   What trials and reviews exist?
3. **Carry programming:**
   - load (as % BM or % deadlift), distance vs time, sets, rest, frequency, progression;
   - practitioner benchmarks (e.g. body mass per hand) [practitioner];
   - farmer's handles vs kettlebells vs hex-bar carries.
4. **Grip strength as a health marker and a trainable quality:**
   - mortality and morbidity meta-analyses;
   - grip training methods;
   - field tests without a dynamometer (dead hang, carry for time) and their reliability.
5. **Implement options, including home-gym and DIY ones:** hex-bar carries, kettlebell variations, DIY implements
   (sandbag, stones, keg). Say whether anything is worth buying, and cover DIY implement safety [practitioner].
6. **Injury and safety:**
   - injury epidemiology in strongman training;
   - which implements and events injure;
   - safe progression at home (surface, dropping handles).
7. **Fitting it into the week:** placing carries in a 2-session strength week (finisher, accessory slot or
   conditioning day). Cover fatigue cost and interaction with the deadlift day.

**Out of scope:** kettlebell efficacy and general exercise technique (Gym KB 06); strongman as
conditioning or circuits (task SC).

### Task SC: Strongman-style training as a method and as conditioning

- **File:** `Strongman knowledge base/strongman_training_conditioning.md`
- **Prefix:** `SC-`

**Questions**

1. **Strongman training as a method for non-strongman athletes:** effects on strength, power and body
   composition compared with traditional resistance training (RCTs and reviews).
2. **Metabolic demands of strongman events, medleys and carries:** HR, lactate, energy expenditure. Can
   implement circuits serve as conditioning or HIIT, and how do they compare with run/ride intervals for
   VO₂max?
3. **Implement conditioning prescriptions:** medleys, EMOMs, kettlebell complexes and carry intervals;
   work:rest; how to log them on the sRPE load scale (F11); which day type (Easy/Moderate/Hard) they count as.
4. **Practitioner frameworks [practitioner]** for strongman-style and kettlebell work in general athletes,
   e.g. loaded-carry programming (Dan John), StrongFirst "Simple & Sinister", starter strongman templates.
   Cover what each prescribes and any empirical tests of it.
5. **Testing implement performance in a block test week:** carry for distance or time at a fixed load,
   kettlebell swing tests. Reliability (reuse F15–F18).
6. **Interaction with endurance training:** grip, trunk and lower-back fatigue from implement work, and
   next-day effects on runs and rides. Evidence is likely thin, so separate findings from inference.

**Out of scope:** carry biomechanics, grip health and implement selection (task SM); interference
meta-analyses (Gym KB 05); HIIT physiology (Conditioning).

### Task MO: Flexibility and stretching

- **File:** `Mobility knowledge base/flexibility_stretching.md`
- **Prefix:** `MO-`

**Questions**

1. **What limits ROM** (stretch tolerance vs tissue change), and the mechanisms of long-term ROM gains.
2. **Long-term stretching dose-response:** static, dynamic, PNF and ballistic. Cover duration per week,
   intensity, frequency and time course, plus retention after stopping (recent meta-analyses and umbrella
   reviews).
3. **Resistance training vs stretching for ROM:** does full-ROM strength training improve flexibility as much
   as stretching? What does that mean for a lifter?
4. **Stretching's effects on performance:**
   - acute stretch-induced strength and power loss;
   - long-term effects of stretching on strength and hypertrophy;
   - effects on running economy.
5. **Stretching and injury, soreness and recovery:** meta-analyses, plus long-term foam-rolling effects.
   (Foam rolling *as warm-up* is in Gym KB 07.)
6. **ROM assessment for hybrid athletes:** ankle dorsiflexion (knee-to-wall), hip flexion/extension (Thomas
   test), hip rotation, thoracic rotation, shoulder flexion (overhead, for swimming and pressing),
   sit-and-reach. Cover reliability, norms, and how much ROM squatting, swimming and running need.
7. **Minimum effective mobility dose and frequency per week.** This sets the plan's still-open mobility
   frequency.

**Out of scope:** yoga and practical routines (task YG); warm-up protocols (Gym KB 07).

### Task YG: Yoga and practical mobility routines

- **File:** `Mobility knowledge base/yoga_mobility_routines.md`
- **Prefix:** `YG-`

**Questions**

1. **Yoga for healthy adults:** effects on flexibility, strength, balance and aerobic fitness
   (meta-analyses).
2. **Yoga for athletes:** performance, injury and recovery effects, and yoga as a recovery session. Cover
   effects on HRV, stress and sleep briefly; the Health tasks own those in depth.
3. **Styles and dose:** hatha, vinyasa, yin, power. Session length, frequency and intensity (METs), and how to
   count a yoga session on the sRPE load scale (F11).
4. **Injury risk in yoga:** epidemiology, and which poses and populations are affected.
5. **Mobility routines for a hybrid athlete:** hip, ankle, thoracic spine and shoulder (for running, cycling,
   swimming and lifting). Separate the evidence from practitioner systems [practitioner], e.g. FRC/Kinstretch,
   Knees Over Toes, GMB, Starrett.
6. **Scheduling:** standalone sessions vs warm-up integration vs short daily "micro-doses", rest-day use,
   adherence, follow-along apps.
7. **Breathing within yoga:** brief only. Breathwork for stress belongs to task ME.

**Out of scope:** stretching dose-response and ROM testing (task MO).

### Task NB: Energy needs and body composition

- **File:** `Nutrition baseline knowledge base/energy_body_composition.md`
- **Prefix:** `NB-`

**Questions**

1. **Resting/basal metabolic rate equations:** Mifflin-St Jeor, Harris-Benedict (revised), Cunningham,
   Katch-McArdle, ten Haaf (athletes). Give the exact formulas and their accuracy in active adults, in both
   sex versions.
2. **Total daily energy expenditure:**
   - activity multipliers / PAL and their evidence;
   - exercise energy from METs;
   - accuracy of wrist-watch calorie estimates (Garmin);
   - NEAT, and adaptive thermogenesis.
3. **Energy availability (EA):**
   - exact definition and formula;
   - thresholds (kcal/kg FFM/day);
   - low energy availability and RED-S in males and females (IOC 2023 consensus);
   - screening tools.
4. **Fat-loss phases:**
   - rate of loss that preserves lean mass and strength (% BM/week), and deficit size;
   - effects on strength and endurance performance;
   - diet breaks and refeeds (e.g. MATADOR).
5. **Lean-gain phases:** surplus size and rate of gain for intermediate lifters, the fat-gain trade-off,
   recomposition in trained people, and lean gain during concurrent training.
6. **Body composition measurement at home:** consumer BIA scales, skinfolds, circumferences, scale weight, with
   DXA as reference. Cover reliability (reuse F15–F18) and which to use.
7. **Interpreting bodyweight trends:** day-to-day noise (water, glycogen, sodium), smoothing methods (moving
   average, exponentially weighted average), and how many weeks it takes to detect a real change of a given
   size.

**Out of scope:** macro/micronutrient targets and supplements (task NM); timing and hydration (task NT);
adherence, tracking and phase logistics (task NA).

### Task NM: Macronutrients, micronutrients and supplements

- **File:** `Nutrition baseline knowledge base/macros_micros_supplements.md`
- **Prefix:** `NM-`

**Questions**

1. **Protein:**
   - g/kg/day for strength + endurance (meta-regressions, ISSN position stand);
   - higher needs during an energy deficit;
   - per-meal dose (g/kg/meal) and leucine;
   - plant vs animal protein, and safety.
2. **Carbohydrate:**
   - g/kg/day by training load (ACSM/Academy/Dietitians of Canada 2016, IOC);
   - low-carbohydrate/ketogenic diets for endurance and strength (meta-analyses);
   - the evidence behind carbohydrate periodisation ("train low").
3. **Fat, fibre and diet quality:** minimum fat intake, omega-3, fibre; the Australian Dietary Guidelines and
   NRVs as the baseline.
4. **Micronutrients of concern for active adults:** iron, vitamin D (sun exposure), calcium,
   magnesium, zinc, sodium. Cover testing and when supplementation is warranted, for both sexes.
5. **Supplements with evidence** for non-competing hybrid athletes (IOC 2018 consensus, ISSN stands):
   - creatine (strength and endurance; dose);
   - caffeine (dose in mg/kg, timing);
   - nitrate, beta-alanine, sodium bicarbonate, protein powder, omega-3, vitamin D;
   - safety and batch testing (Informed Sport, HASTA in Australia).
6. **Alcohol:** effects on recovery, strength, endurance and sleep (meta-analyses; brief).

**Out of scope:** energy and body composition (task NB); timing, fuelling and hydration (task NT).

### Task NT: Nutrient timing, session fuelling and hydration

- **File:** `Nutrition plan knowledge base/timing_fuelling_hydration.md`
- **Prefix:** `NT-`

**Questions**

1. **Timing for strength:** protein timing and the "anabolic window" (meta-analyses), protein distribution
   across the day, pre-sleep protein.
2. **Endurance fuelling:**
   - carbohydrate before sessions;
   - carbohydrate during sessions over 60–90 min (g/h);
   - fasted training: performance and adaptation evidence;
   - glycogen resynthesis when sessions are close together (g/kg/h).
3. **Concurrent-training fuelling:** two sessions in a day, refuelling between them, nutrition to limit
   interference. (Gym KB 05 covers this briefly, so add depth, not repetition.)
4. **Hydration:**
   - daily needs;
   - sweat-rate testing (the Cycling KB already has a sweat-rate formula, so cite it as a use rather than
     re-deriving it);
   - sodium and hyponatraemia;
   - hot-weather practice;
   - simple monitoring (body mass change, urine colour).
5. **Day-type nutrition:** matching intake to each day's training (Easy/Moderate/Hard/Rest) and "fuel for the
   work required" frameworks. What evidence supports periodising carbohydrate by day?
6. **Practical session nutrition:** pre-training meals and snacks, gut tolerance and "gut training",
   caffeine timing relative to evening sleep.

**Out of scope:** daily macro totals and supplements (task NM); energy and body composition (task NB);
adherence and tracking (task NA).

### Task NA: Diet adherence, tracking and phase management

- **File:** `Nutrition plan knowledge base/adherence_tracking_phases.md`
- **Prefix:** `NA-`

**Questions**

1. **Diet approach and adherence:**
   - adherence vs macro composition (meta-analyses);
   - flexible vs rigid restraint;
   - intermittent fasting and time-restricted eating (TRE) with training;
   - Mediterranean-style patterns.
2. **Food tracking:** accuracy of apps, weighing and photo logging; size of under-reporting; low-burden
   methods (hand portions, partial tracking). What should a dashboard food log capture to be useful without
   being a burden?
3. **Phase logistics across 12 months:**
   - sequencing fat-loss / maintenance / gain blocks of 4–6 weeks;
   - maintenance after a cut;
   - algorithms for adjusting intake from the weight trend (e.g. kcal change per 0.1 kg/week deviation;
     app methods [practitioner]);
   - preventing weight regain.
4. **Meal planning and preparation:** batch cooking, home cooking and diet quality, cost. A practical weekly
   structure for hybrid athletes.
5. **Appetite regulation under heavy training:** exercise effects on appetite, satiety from protein and fibre,
   hunger management in a deficit, eating enough on hard days.
6. **Nutrition-specific behaviour change:** self-monitoring, implementation intentions, environment design.
   (General habit formation belongs to task MH.)

**Out of scope:** physiology of deficit and surplus rates (task NB); macro targets (task NM).

### Task SL: Sleep for performance and health

- **File:** `Sleep knowledge base/sleep_performance_hygiene.md`
- **Prefix:** `SL-`

**Questions**

1. **Sleep need:**
   - adult recommendations (AASM/SRS, National Sleep Foundation) and athletes' needs;
   - sleep-extension studies;
   - sleep regularity and timing, including any regularity index (give the formula).
2. **Sleep loss and performance:** effects on strength, endurance, skill, injury risk, illness, appetite and
   body composition (meta-analyses).
3. **Sleep for recovery and adaptation:** muscle protein synthesis and hypertrophy, hormones, immune function.
4. **Sleep interventions and hygiene:**
   - CBT-I;
   - the evidence for each hygiene component;
   - light exposure;
   - caffeine (half-life, cut-off time);
   - alcohol;
   - screens;
   - bedroom temperature (hot summer nights);
   - naps;
   - evening exercise and sleep (meta-analyses).
5. **Chronotype and training time of day:** diurnal variation in performance, choosing session times.
6. **Wearable sleep tracking:** validity of consumer wrist devices (e.g. Garmin) against polysomnography for total
   sleep time, timing and stages; the Garmin sleep score; orthosomnia. What can be trusted?
7. **Setting the "sleep window" health floor:** fixed bed and wake times, a consistency target, minimum
   duration. Define "sleep below personal baseline" for weekly autoregulation (e.g. a duration or regularity
   threshold), and how it combines with HRV (coordinate with task HV: give the sleep side).

**Out of scope:** HRV and daily readiness markers (task HV); stress (task ME).

### Task HV: Recovery monitoring and autoregulation thresholds

- **File:** `Sleep knowledge base/recovery_monitoring_thresholds.md`
- **Prefix:** `HV-`
- **Context:** the plans swap a hard session for an easy one when HRV or sleep is below the personal
  baseline. Gym KB 04 has a provisional HRV low-flag rule (F19: today's lnRMSSD < 10-day baseline mean
  − 1 SD). This task produces the evidence for the final rule.

**Questions**

1. **HRV measurement:**
   - rMSSD and lnRMSSD;
   - overnight vs morning readings;
   - how consumer overnight HRV features work (e.g. Garmin HRV Status: overnight average, 7-day average vs
     baseline band);
   - their validity against ECG.
2. **HRV-guided training:** meta-analyses of endurance outcomes, and any data in strength or concurrent
   training.
3. **Decision rules:**
   - smallest-worthwhile-change bands (e.g. 7-day rolling lnRMSSD ± 0.5 SD);
   - single-day vs rolling-average triggers;
   - coefficient of variation of HRV as a marker;
   - combining HRV with resting HR, sleep and subjective wellness.

   Compare these with F19 and recommend.
4. **Other daily readiness markers:**
   - resting HR trends;
   - consumer wearable readiness and stress scores, e.g. Garmin Body Battery and stress score (validity);
   - short wellness questionnaires (e.g. Hooper index, McLean), with their reliability.
5. **Overreaching and overtraining:** definitions (ECSS/ACSM consensus), markers, prevalence in recreational
   athletes; illness and training ("above the neck" rule and return-to-training guidance).
6. **Writing the autoregulation rule:**
   - thresholds for "below baseline";
   - how many low days trigger a swap;
   - false-positive rates;
   - confounders (alcohol, heat, travel, late training, illness).

   Make it a concrete, evidence-graded proposal.

**Out of scope:** sleep need and hygiene (task SL); chronic stress measurement and interventions (task ME).

### Task ME: Stress, workload and mental health

- **File:** `Mental knowledge base/stress_workload.md`
- **Prefix:** `ME-`

**Questions**

1. **Life stress and training:** effects on strength and aerobic adaptation and on injury risk
   (meta-analyses); the allostatic-load model.
2. **Measuring chronic stress and workload:** PSS, RESTQ-Sport, DASS-21; wearable stress score validity (e.g. Garmin); how
   often to measure.
3. **Stress-management interventions:**
   - mindfulness (MBSR);
   - slow-paced breathing and HRV biofeedback;
   - CBT-based approaches;
   - nature exposure;
   - time management.

   Give effect sizes and minimum doses.
4. **Exercise for mental health:** umbrella reviews and meta-analyses for depression and anxiety, including
   resistance training. Which dose and type? Also cover the risks of exercise dependence and compulsive
   training.
5. **Work–training balance:** recovery from work (psychological detachment), overcommitment and burnout, and
   adjusting training in high-workload weeks.
6. **Monitoring and red flags:** brief screening tools (PHQ-9, GAD-7) and when to seek professional help
   (Australian resources may be listed [practitioner]).
7. **Daily mood and energy logging:** validated single-item or short scales suitable for a daily dashboard
   entry, their reliability, and how to read trends.

**Out of scope:** HRV and daily readiness rules (task HV); motivation and habits (task MH); sleep (task SL).

### Task MH: Motivation, habits and adherence

- **File:** `Mental knowledge base/motivation_habits.md`
- **Prefix:** `MH-`

**Questions**

1. **Habit formation:** time to automaticity (e.g. Lally 2010), habit-strength measures (SRBAI), context cues,
   consistent timing, habit vs motivation as drivers of exercise adherence.
2. **Motivation theory applied:** self-determination theory (autonomous motivation, meta-analyses),
   enjoyment, competence. Staying motivated without competitions.
3. **Goal setting:** goal-setting meta-analyses for physical activity; process vs outcome goals; using
   block-end test days as goals.
4. **Behaviour-change techniques with evidence for long-term adherence:** self-monitoring, implementation
   intentions, action planning, feedback, prompts. Also cover wearables' effects on activity (umbrella
   reviews).
5. **Dropout and lapses in long programmes:**
   - predictors of dropout;
   - lapse vs relapse;
   - the "abstinence violation" effect;
   - minimum-dose fallback plans;
   - flexible vs rigid plans.
6. **Long-term engagement:** boredom and variety, novelty, streaks and gamification (evidence).
7. **Weekly check-ins and block reviews:** evidence on self-monitoring frequency and structured reflection.
   Which questions should a weekly check-in ask?

**Out of scope:** stress and mental health (task ME); social support (task SO).

### Task SO: Social connection

- **File:** `Social knowledge base/social_connection.md`
- **Prefix:** `SO-`

**Questions**

1. **Social connection and health:** mortality and morbidity meta-analyses (Holt-Lunstad); loneliness vs
   isolation; the US Surgeon General 2023 advisory; WHO Commission on Social Connection (2025).
2. **Dose:** how much and what kind of social contact matters; quality vs quantity; frequency.
3. **Social support and exercise adherence:**
   - group vs solo exercise (meta-analyses);
   - training partners and accountability;
   - community groups (parkrun, masters swimming squads, group rides);
   - group effects on effort.
4. **Training time vs relationships:** conflict between training and partner, family or friend time; time
   budgeting; combining social and training time.
5. **Protected social time as a health floor:** how to define and schedule it (minimum per week, weekends)
   and reconcile it with rest days and long sessions.
6. **Social media and fitness apps** (e.g. Strava): effects on motivation, comparison and wellbeing.

**Out of scope:** motivation theory and habits (task MH); stress (task ME).

---

## 9. Returning the work, and checklist

Send back each finished `.md` file with its filename unchanged. A short covering note per file is
helpful (≤ 200 words):

- sections completed;
- the 3–5 most important findings;
- provisional formula IDs added;
- glossary clashes found;
- the main gaps.

| Task | Topic | Taken by | Returned |
|---|---|---|---|
| SM | Carries and implements | | ☐ |
| SC | Strongman training and conditioning | | ☐ |
| MO | Flexibility and stretching | | ☐ |
| YG | Yoga and mobility routines | | ☐ |
| NB | Energy and body composition | | ☐ |
| NM | Macros, micros, supplements | | ☐ |
| NT | Timing, fuelling, hydration | | ☐ |
| NA | Adherence, tracking, phases | | ☐ |
| SL | Sleep | | ☐ |
| HV | Recovery monitoring thresholds | | ☐ |
| ME | Stress and workload | | ☐ |
| MH | Motivation and habits | | ☐ |
| SO | Social connection | | ☐ |
