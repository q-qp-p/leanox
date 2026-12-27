# LeanOx review 1 · What a worker has already checked

27 December 2026 · [LeanOx ca2f12c](https://github.com/querygraph/leanox/tree/ca2f12c1604c3fe571f2a47b504e693af2b45aa3) · OxCaml 5.4 · Arena export of Mathlib

**Keep one evaluation kernel. Fix conversion for Lean 4.37 first. Then make
the common application cheaper, and give each reader a disjoint part of
the store.** Those are three separately testable changes. I would submit a
build only after the first and a measured improvement from at least one of
the other two.

The reason to start with conversion came out of this review. On the Mac,
the released 0.3.4 source got **502 of 502** scored Arena outcomes right.
On the BLean book's examples it **accepted 15 files Lean 4.37 refused**.
A further 23 rejections appeared to agree until I asked *which declaration*
each checker rejected first. There is a reproducer below. These are
differences in the decisions of two algorithms. I found no proof of a false
statement.

For performance, **472 million** attempts to construct an application
produced **97 million** new ones. That makes the route to an existing
application more interesting than the cost of allocating a new one.
Measuring the reader separately also changed my priorities. Even
recognizing the records without building the store took about 221 billion
instructions on this Mac.

The ML interface should say exactly which Lean operation is legal.
The representation behind it can stay as compact as today's integer arrays.

| Order | Lean operation | OxCaml boundary | First check |
|---|---|---|---|
| 1 | Compare two expressions | One edition-aware conversion decision, with a distinct result for an interrupted guess | [Replay the 614 histories](#reproduce-the-review) |
| 2 | Apply a head to its arguments | A worker owns a `Spine` and the only way to intern it | Count eligible calls and cycles before changing the hash |
| 3 | Resolve an expression id | A writable `Slice` becomes readable only as its rows are sealed | Force overlapping ids at a block boundary |

The release target I propose is **under 19 s and 900 billion instructions**
on the Arena export with eight workers. The [release checks](#decision-for-the-next-arena-entry)
also describe when a smaller improvement is worth shipping.

## Which race to run

Use eight-worker elapsed time from an ordinary NDJSON file as the product
measure for this release. Keep Mathlib instructions as a second release
measure. The [Arena orders entries](https://github.com/leanprover/lean-kernel-arena/blob/2c1a9450204a53fb49a15d32725f036e224f717c/lka.py#L2778-L2800)
by wrong accepts, wrong rejections, Mathlib instruction cost, then declines.
The [clock on the board](https://arena.lean-lang.org/) divides instructions
by 6 billion/s. LeanOx's 175.1 virtual seconds, 132.35 CPU seconds and
21.63 elapsed seconds all describe the same run. Keep installed `.olean`
checking as a regression test. A warm cache or a prepacked Susz comparison
gets its own table.

I froze the [published results](https://arena.lean-lang.org/results.json)
at [2c1a9450, 22:51:16 UTC](https://github.com/leanprover/lean-kernel-arena/actions/runs/52179805855).
[All 40 entries](bench/astra1/mathlib.csv) include measurement date, job
and revision where published. These selected rows all used eight workers.
RSS is decimal GB. The last column counts correct scored verdicts.
Twelve other files allow either answer.

| Entry | Revision | Elapsed s | CPU s | Billion instructions | RSS GB | /502 |
|---|---|---:|---:|---:|---:|---:|
| corn | 791e034e | 5.736 | 35.72 | 291.171 | 0.71 | 469 |
| PluPlu | 79758f94 | 8.296 | 45.05 | 197.343 | 4.73 | 502 |
| Orleans | 6957560a | 8.354 | 45.68 | 165.107 | 5.00 | 500 |
| AITP | 7606ef44 | 8.505 | 50.14 | 237.620 | 0.86 | 502 |
| lojok | 664346b4 | 10.624 | 71.69 | 98.515 | 10.12 | 502 |
| slean | 0dbc9df0 | 10.797 | 80.98 | 325.850 | 3.78 | 495 |
| BLean | 8f64aa04 | 11.063 | 70.06 | 467.826 | 5.28 | 502 |
| Diesis | 49d7763c | 13.534 | 59.68 | 86.426 | 10.26 | 502 |
| **LeanOx** | **5a43965c** | **21.634** | **132.35** | **1,050.691** | **5.13** | **502** |

Of 33 Mathlib acceptances, LeanOx was 15th by elapsed time and 23rd by
instructions considered alone. Among the 13 with all 502 correct it was
8th and 12th respectively. These are single observations on different jobs.
The [LeanOx row](https://github.com/leanprover/lean-kernel-arena/actions/runs/51772789353/job/160054740892)
is still 0.3.3 from December 25. The 7.46 s PluPlu and single-threaded
lojok in the older handoff belonged to other builds. PluPlu's later
[submission](https://github.com/leanprover/lean-kernel-arena/actions/runs/52136716990/job/161216619052)
saved 74.3 G instructions over [its predecessor](https://github.com/leanprover/lean-kernel-arena/actions/runs/52081737079/job/161040555017)
yet recorded *more* elapsed time.
The two clocks can move in opposite directions.

**What would move us up?** Among the all-correct entries the next
elapsed time is soulgem's 19.511 s. The next instruction count is
lean-ember's 922.709 G. Passing those marks on this snapshot needs
about 9.8% less time and 12.2% fewer instructions respectively.
A single 5% win is worth keeping
even if it leaves the order unchanged.

For all Mathlib comparisons use the [same export](https://github.com/leanprover/lean-kernel-arena/blob/2c1a9450204a53fb49a15d32725f036e224f717c/tests/mathlib.yaml),
Lean 4.38.0-rc1, format 3.2.0, 6,744,548,877 bytes, 118,667,316 lines,
SHA-256 `69b9d2463f562f5aef126a74b64629fe55922370edccbbf00540c9c25a46c290`.
LeanOx reports 838,926 declarations on it. The 845,099 of the installed
4.38 library belong to a different measurement. Count input bytes and
verdicts across implementations, since tools group inductives differently.

* The Arena log gives 8.133 s reading and 13.137 s checking. Allow 0.364 s
  outside those timers. Free input would still leave 13.50 s. Perfect
  utilization at unchanged CPU cost takes at least 132.35 / 8 = 16.54 s.
  Overlap alone cannot get us to BLean.
* Saving 5% of elapsed time here means 1.08 s. With the rest unchanged
  that takes **8.2% of checking** or **13.3% of reading**. A 20% cut to
  checking alone would give about 19.0 s. To reach 11.06 s with a 3.5 s
  load would require a 7.2 s kernel. These are targets for a phase in isolation.
* On Init, Std, Cedar, Con Leche, CSLib, Navier–Stokes–Euler and Mathlib
  LeanOx spent 4.19–5.58 times PluPlu's instructions. A change to ordinary
  applications should show up well before the biggest run. Keep Mathlib
  in the loop because the mix of universe instantiations changes there.

## Checkpoint 1 · Reproduce Lean's decision

I built the 0.3.4 checker from this tree in the release profile. The
checker sources match `e25c587`. On the 514 [hash-checked files](bench/astra1/arena.csv)
at `-j 8` it accepted 268 required accepts, rejected 234 required rejects
and gave 4 accepts and 8 rejects on the others. One result deserves a note.
On `bugs/anonymous-name-quot-lift`, it rejected `T.mk` and `T.rec` for
negative occurrences, then reported stack exhaustion at `bad`. There are
independent reasons for the rejection. A resource error alone would leave
the mathematical question open.

Then I regenerated the two books' cases, checked the content hashes and ran
the corresponding stock `leanchecker --from-export` on each file, followed
by LeanOx in fresh processes at 1 and 8 workers. Both widths gave the same
verdicts and first failing names.

| Cases | Stock accepts / rejects | LeanOx accepts / rejects | Extra accepts | Both reject, different first name |
|---|---:|---:|---:|---:|
| BLean equality, 4.37.0 | 58 / 154 | 73 / 139 | **15** | **23** |
| BLean equality, 4.38.0-rc1 | 188 / 24 | 188 / 24 | 0 | 0 |
| PluPlu histories, 4.38.0-rc1 | 95 / 95 | 95 / 95 | 0 | 0 |

The 190 histories contain 184 distinct byte strings. The BLean suite has
424 distinct files. These families were constructed to separate algorithms.
The fractions tell us nothing about prevalence in a library. The paper's
earlier 408-case BLean experiment used a smaller generator.

**Start with `b37-acc-chain-prefix`.** One application of `Acc.rec`
receives a neutral witness and the other an explicit constructor proof.
Under the older elimination rules the result can be data. If we compare
arguments first, proof irrelevance can settle the comparison. If we reduce
first, the constructor side computes while the neutral side stays stuck.
Lean rejects `first`. LeanOx accepts all 45 declarations. In `acc-chain`
the later rejection of `target` hides this difference. Keep the prefix,
the whole file, the positive `accDef` wrapper and their 4.38 partners.

**Then use `proofType-cold`.** Two proofs can each check against the
expected proposition while the procedure fails to compare their two
*inferred* propositions directly. The four `proofType` and `proofEq`
cold/chain cases separated this from reduction order. The remaining nine
extra accepts are the `chain-prefix` cases of `elimRec`, `elimAbbrev`,
`fieldAbbrev`, `applyDef`, `applyAbbrev`, `rebuildAbbrev`, `match`,
`addLeft` and `addRight`. The two `acc` cases are `chain-prefix` and
`bridge`.

I changed one decision at a time in a disposable build of
[Nbe](lib/nbe.ml). All rows below cover the 212 older files at one worker.
The last column only counts files both rejected.

| Diagnostic variation | Extra accepts | Extra rejects | First name differs |
|---|---:|---:|---:|
| Unchanged or forced graph reader | 15 | 0 | 23 |
| Compare every argument in `same_args` (mask = −1) | 11 | 0 | 23 |
| Bypass the early `same_head && probe_args` in `defeq_core` | 10 | 0 | 12 |
| Both changes | 6 | 0 | 12 |
| Both, also skip the nonregular equal-rank probe in `delta_loop` | 0 | **2** | 7 |
| Existing substitution kernel, selected alone | 11 | 0 | 23 |

The fifth row wrongly refused `fieldDef-chain-prefix` and
`rebuildDef-chain-prefix`. Blanket disabling loses valid proofs. Switching
to the substitution checker also changes *which* cases slip through.
Neither checker can certify the other.

### What to build

1. Save the smallest separating pairs under `test/` before changing a rule.
   Record the first comparison where the two procedures diverge. Trace
   [Lean 4.37's order](https://github.com/leanprover/lean4/blob/v4.37.0/src/kernel/type_checker.cpp#L1139-L1206)
   and its [regular definition test](https://github.com/leanprover/lean4/blob/v4.37.0/src/kernel/type_checker.cpp#L973-L1027).
   Include projections with extra arguments, abbreviations, recursors,
   regular definitions and terms where a let or beta step hides the written
   proof type. Preserve the 4.38 rules separately through `Edition`.
2. Give `defeq_core`, `delta_loop` and `met_past` one decision about when
   a congruence result may settle the comparison. Keep the distinction
   between the identity of a value, an answer for an exact pair and a
   shortcut that Lean would also take at this stage. Carry dependence on
   proof irrelevance, eta and unit-like conversion through nested successes
   and cache hits. On a sensitive answer outside that order, continue the
   ordinary comparison. Keep the pair and eager mode keys. No transitive
   union of results. Compare [BLean’s order test](https://github.com/querygraph/blean/blob/dc7cb614e4ab6fa9d36339ab6011252782ea0961/kernel/value_convert.blood#L202-L232).
3. Split the reasons for omitting an argument in `relevant`. A binder
   unused by the remaining body and a proof binder have different
   obligations. The mask experiment disabled both shortcuts. Where Lean
   checks proofs, compare the actual propositions of distinct proofs after
   cheaper arguments have passed. Preserve the source premises before
   reduction erases them. Compare [BLean's proof positions](https://github.com/querygraph/blean/blob/dc7cb614e4ab6fa9d36339ab6011252782ea0961/kernel/value_convert.blood#L532-L581)
   and [Diesis's counterexamples](https://github.com/michaelreaton/Diesis/blob/49d7763c3a822f75a3ac9f63db1b44b28accd951/docs/design.md#L921-L959).
4. A bounded probe can establish equality, complete without doing so, or
   run out of budget. Encode these as an ML variant. A cut may suppress
   another expensive guess. It cannot establish inequality. Audit the
   distinct uses of `w.equal` slots 0, 1 and 3 and the restoration of
   locals, stack and nested budget in `attempt`. Revert the decision in
   a test build and require the prefix test to fail again.

**Exit criterion.** All 614 histories must agree with stock at both widths,
including the first failure. Vary declaration order where legal and force
session boundaries. Verify the old annotation fixtures, primitive checks
and syntactic recursor reconstruction independently. A conformance repair
earns a separate commit and its own cost report. Rebase speed comparisons
on that corrected build and also compare the final candidate to 0.3.4.

## Where the work is

I rotated three release-profile programs on the M1 Max with eight domains,
using the file above. P parses the records only. F loads the flat store
using `bench_export` with `LEANOX_GRAPH=1`, which selects
`Export_store.file` including its default direct path. C runs the full
checker without counters. Each measurement used a fresh process. The seconds
include process startup and exit.

| Program | Retired G in round order | Elapsed s, min / median | Peak RSS GB, median |
|---|---|---:|---:|
| P · parse | 221.61 / 220.75 / 233.37 | 3.15 / 5.94 | 0.152 |
| F · load | 311.84 / 312.06 / 311.38 | 9.19 / 9.88 | 3.921 |
| C · check | 1,157.39 / 1,158.69 / 1,157.30 | 46.49 / 46.97 | 5.547 |

The [run order](bench/astra1/phases.csv) was PFC, FCP, CPF. Other builds
and a VM were active. The full
checker used 160–166 CPU seconds but elapsed time ranged from 46 to
54 s. The third parse retired 5% more instructions, even though it
finished fastest. Three additional parse runs gave 221.00–221.71 G.
Use this for sizing experiments only. P uses independent file ranges and
different buffering. Subtracting its seconds from F would have little
meaning. F/C gives a useful **27%** estimate of the load's instruction
share. The difference C − F is about **846 G**. Do not extrapolate these ARM
counts to x86.

A separate `LEANOX_STATS=1` run reached the direct reader and checked
838,926 declarations with 0 errors, 4 axioms and 7,579 inductives/quotients.
It counted 1,391 M evaluations, 476 M evaluation misses, 167 M values,
47.9 M environments, 207 M inferences, 72.3 M inference misses, 32.7 M
comparison misses and 20.7 M unfoldings. A miss includes work on the
stack in `eval_at`, where no table need have been probed. Workers reset
their sessions 2,476 times in total. Counter definitions matter when
comparing kernels.

### What the other implementations change

* **BLean.** Chapters 10–12 and 16 of the book distinguish exact pairs,
  lifetimes and renaming. The public 502/502 build accepted 107 files
  that stock refused. The corrected `dc7cb61` got all 424 right. In the
  book's one-worker Linux emulation, `d2d84bb → dc7cb61` cut
  `eval_spine` calls from 192.87 M to 159.66 M and instructions per call
  from 435 to 378. Both compiler and checker changed. Read the
  [stack fill](https://github.com/querygraph/blean/blob/dc7cb61/kernel/value.blood#L1613-L1660)
  for a way to price the work on each call.
* **PluPlu.** Chapters 5–9 explain why retaining the original argument is
  necessary even when only the value matters later. On the withdrawn
  `300d6f8` experiment, 40 of 45 bad cases passed with five earlier
  definitions and four passed without them. One valid definition could
  change a later verdict. Keep the full history. The [reader](https://github.com/firstpair/pluplu/blob/79758f94e65c5fb9f34d06fe1a802c07ffd9bb43/src/reader.cpp#L226-L289)
  recognizes repetitions across binder depths. Its [46% figure](https://github.com/firstpair/pluplu/commit/2366999)
  counts open *rows*. The next section measures a different quantity,
  repeated *requests* in LeanOx.
* **Orleans on Morrobay.** Book chapters 5–9 and [design §§17–18](https://github.com/querygraph/orleans/blob/cdbd67e/DESIGN.md)
  explain the biggest improvement. K1 paid for two representations. K2
  kept levels with closures, checked terms against expected types and
  retained worker sessions. LeanOx already does all three. K0 never sees
  a mistaken K2 acceptance in normal operation. Another accepting kernel
  would add the same obligation here. The later review also found that a
  closed function had retained an expected type mentioning a dead local.
  Do not cache the expected type as the inferred type. Keep the existing
  syntax checks where evaluation loses information.

## Checkpoint 2 · Make one application cheap

Lean writes `App (App (f, a), b)`. The evaluator wants a head and the
sequence of arguments, called its spine. [Store_node.app](lib/store_node.ml)
already computes the length. [Nbe.eval_node and eval_at](lib/nbe.ml#L949)
walk backwards to collect the arguments. `intern_run` then walks forward
to hash them, compares on a candidate hit, and scans for open values and
copies on a miss. The useful abstraction is the **whole application**.

### A count before a redesign

I added [observation only](bench/astra1/census.patch) to a disposable tree.
Neither diagnostic table supplied answers. On Mathlib at eight workers,
`intern_run` saw 471,984,085 requests. It found an existing application
374,693,422 times (79.4%). Of all requests, 456,579,186 had a constant
head and a fresh first block with no previous arguments. These accounted
for 1,402,506,250 of 1,445,892,518 argument positions hashed there.
The count includes calls from outside the two evaluation loops. Count
the eligible fraction at those callers before attributing a saving to them.

I also sampled each worker's sessions numbered 7 modulo 32, starting at
zero. I recorded application visits in `eval_node` and the stack path of
`eval_at`. For open applications with narrow support, two unbounded
worker-local tables recorded the value returned, under the relevant
universe substitution and the ordered values of the loose variables read.

| Hypothetical key | Repeated requests | Visits inside repeated calls, counting a nested visit once | Fraction of 14,783,489 visits |
|---|---:|---:|---:|
| Original row and captures | 8,460,678 | 8,479,275 | 57.36% |
| Application shape and captures | 9,352,251 | 9,380,893 | 63.46% |

14,054,860 visits qualified. The second key recursively renumbers variables
in applications only. It keeps every other kind of subterm by row. Each
child includes the positions it reads in the parent's ordered support.
Thus `f #2 #0` and `f #5 #1` can ask the same question if their two
captures match. `f #1 #5` reverses the arguments and `f #1 #1` repeats
one. Neither is the same shape. Compare [lojok's lookup](https://github.com/pmatos/lojok/blob/664346b4ba8a0b5aa0d5a47a321fce2bfff67faa/lojok/fast.mojo#L3498-L3555)
and [Diesis's representation](https://github.com/michaelreaton/Diesis/blob/49d7763c3a822f75a3ac9f63db1b44b28accd951/docs/design.md#L1627-L1662).

Two findings temper the apparent opportunity.

1. Renaming adds **6.10 percentage points** here. A single extra 32-bit
   column on 113,031,998 rows costs **452 MB** before the search table.
   [Prior experiments](https://github.com/querygraph/leanox/blob/ca2f12c1604c3fe571f2a47b504e693af2b45aa3/FASTER.md?plain=1#L737)
   found it as cheap to recompute small bodies as to gather a key.
   Here 60.1% of repeated row requests and 59.4% of repeated shape
   requests had no other observed application visit inside them.
   This sample measures neither the cost of the skipped visits nor the
   effect on later cache contents. Wider terms count as visits but cannot
   supply keys. The sample excludes renaming inside closures. It cannot
   bound a full Orleans-style representation.
2. **A value can have two IDs.** On 4,403 row hits and 4,404 shape
   hits the returned ID differed. I compared the structures without
   calling conversion. On 4,310 and 4,311 of those respectively, the
   difference reduced to a closure with identical slots, the same source
   and substitution, but two ways of constructing the environment.
   [`trim`](lib/nbe.ml#L752) can retain a sequence of pushes whereas
   [`eval_at`](lib/nbe.ml#L1032) builds a frame. Recursively comparing
   slot contents accounted for the remaining 93 in each group.
   All sampled structures agreed by this test. That does not prove
   reuse safe under a different scope, mode or budget. Force hash
   collisions, session resets and the BLean wide-mask example before
   using any such key.

Earlier runs of the observer gave 58.51% and 58.75% coverage by row,
64.55% and 64.91% by shape. Schedule changes which sessions are sampled.
In all three, about 79.4% of interner requests found an existing value.

### First performance experiment

Build a worker-private `Spine` module around the existing growable stack
and one application interner. Model the two sources of a bound variable
with a small module interface, instantiated statically for an environment
and for an environment extended by a stack slice. Use raw indices inside
the module and distinct abstract types for source terms, values and stack
positions at its boundary. No closure per argument. Inspect generated code
and allocations to confirm specialization. Keep `infer` and `eval` separate.

* First count which requests come directly from a syntactic constant head,
  by length, previous block, probes and bytes compared. Sample cycles
  inside lookup and gathering separately. A 5% whole-run instruction cut
  here would require about **123 instructions per request** if spread
  across *every* call, or 40 per hashed position. If the removable
  passes cost less, skip fusion on its own. Measure whether avoiding
  repeated evaluation as well can reach that threshold.
* Try gathering, hashing and looking up the common spine in one walk
  plus exact comparison. The current rolling hash is order sensitive.
  Pick one traversal order for the entire value table, including
  `hash_value` on resize and `mk_apps` on extension. Preserve evaluation
  order. Begin with fresh blocks of at most 256 arguments. Keep indices
  across recursive calls since a reservation can replace the stack.
  Keep openness checks and copying on the miss path. Keep ordinary
  beta reduction, growing blocks, exact equality after every hash match
  and the `eval_body` sharing budget. Test length 0, 1, 255, 256, 257
  and many blocks, built both all at once and incrementally across resize.
  This differs from [saving a prefix hash](https://github.com/querygraph/leanox/blob/ca2f12c1604c3fe571f2a47b504e693af2b45aa3/FASTER.md?plain=1#L7497), already tried.
* If the profile instead shows repeated argument evaluation dominates,
  start with one bounded per-worker table keyed by original row,
  substitution and captures. Count avoided nested
  work, key construction, collisions, memory and time. Restrict reuse
  to evaluation. `infer` must still check the original term under its
  scope, safety and visibility. Add renaming only if it beats that control
  including loading. Forget all session-local IDs together.
* A separate simplification if profiling warrants it is to use
  [one stack run for a checked prefix and an unread suffix](https://github.com/michaelreaton/Diesis/blob/49d7763c3a822f75a3ac9f63db1b44b28accd951/docs/design.md#L1568-L1582).
  Today `check_args` reserves another run for `check_chain`. Advance a
  typed cursor only after checking each argument. Keep the ordinary path
  when the next Pi must reduce. Avoid adding a permanent second traversal.

Drop this change if fewer instructions buy more cycles or more allocation
and no elapsed gain. Preserve the 64-step escape from exponential replay
and never impose a maximum arity. Keep the evaluator's small integers
behind the interface. ML should distinguish the operations a caller can
perform without forcing a block allocation for every Lean constructor.

## Checkpoint 3 · A reader with one owner per row

**First establish what each worker can write.** The reader is already
parallel. [Record_stream.pipeline](lib/record_stream.ml) alternates two
sets of 64 blocks of about 64 KiB each. Decoding, ordered consumption and
completion of deferred term headers overlap. On the separate stats run,
8.07 s of loading broke down into 6.22 s in that pipeline, 0.47 s fixing
references and 1.38 s computing visibility and finishing the store. The
seal and consume subtotals are inside the 6.22 s.

In [Export_store.place](lib/export_store.ml#L150), a block checks that
its ids are consecutive starting at its own first expression. It can
write to those ids before `consume` checks continuity *between* blocks.
Two locally consecutive blocks can therefore target the same words on an
irregular input before the reader gives the file back. This is an ownership
problem found by inspection. I have no example of a wrong verdict from it.
BLean's chapter 5 shows what to test. Reordering the fields of a sort
once gave two writers independent claims on row zero. All the resulting
links were in bounds.

1. In a diagnostic build, perturb the first id of block 2 back into block
   1, across a batch boundary and into a previously sealed prefix. Track
   ownership before writes. Test gaps, empty blocks, a line larger than a
   block, reordered keys, escaped names, missing digits and aliases as well.
2. Try [AITP's boundary probes](https://github.com/wogikaze/AITP/blob/7606ef4474c8674187c6ce222af6f9a6baa4c7a5/src/reader/parallel_ndjson.rs#L2710-L2803).
   Before dispatch, identify the first expression id in each nonempty
   range and the next boundary, checking monotonicity and capacity. Use
   lookahead or stage the final range privately until its end is known.
   Give each worker an abstract writable `Slice.t`. A write must match
   its next cursor and stay below its limit. Check the final count.
   Expose only sealed children for reads, and retain ordered validation of
   names, levels, annotations, declarations, references and latest lines.
   On irregular input, join, discard the attempt and use the existing
   graph reader from byte zero. Keep stdin's single-read path.
3. **Price the grammar separately.** Only 1,218,878 of 118,667,316
   records went through general JSON. [Record.next](lib/record.ml)
   produces `Application (id,f,x)`. The consumer constructs `[f; x]` for
   two predicates. Check the optimized code for what actually allocates.
   Try one functor over a record consumer, instantiated for direct
   placement and for retaining records. Decode the usual row straight
   into the slice, with fixed-arity child checks and one shared
   [Store_node](lib/store_node.ml) layout. Keep a checked decimal decoder
   and exact line endings. Measure before specializing digit runs.
   A 5% full-run cut on the Mac needs about 58 G fewer instructions,
   **26% of P** or **19% of F**. Time the boundary pass too.
4. Extend [export_store_test](test/export_store_test.ml). The word checks
   currently compare the environment and forced graph paths. The direct
   case checks names, parameter names, lines and verdicts, and may silently
   use the graph. Require evidence of the chosen path. Map reachable
   nodes by corresponding declaration roots, allowing different ids.
   Compare children, binder information where retained, levels, literals,
   annotations, support, visibility, recursor rules and diagnostics. Force
   general JSON independently with leading whitespace. Compare both valid
   and broken exports at 1, 2 and 8 workers, including dangling unused
   rows. A failed fast read must contribute nothing to a later success.

### Where to spend the next domain

Keep [Kernel_schedule](lib/kernel_schedule.ml) for now. It already
dispatches the heaviest 512 estimates singly, then keeps neighbours on
the same worker and lets idle workers claim shrinking pieces. Record time
waiting at each phase and the last few declarations before rescheduling.
[Scheduler.lean](proofs/Scheduler.lean) proves fixed-grain arithmetic.
Prove the shrinking claim's coverage and disjointness separately, and
connect it to the compiled tests. Keep the immutable store visible to all
workers. Keep session ids, locals and demand-loaded proof chunks private.
Use OxCaml's portability checks at that boundary as dependencies permit.

Orleans measured a real gain from starting checks during disk waits.
[Its controlled comparison](https://github.com/querygraph/orleans/blob/cdbd67e/GOALS.md)
gave 12.3 to 10.2 s at 1.2 GB/s. Across whole revisions `6957560 → 9c51276`
the medians went from 12.6 to 10.1 s there and from 8.9 to 8.7 s resident.
Review found a premature read, a write into another worker's rows and an
acceptance past Lean's number limit. **Defer overlap** until an eight-core
Linux trace shows enough idle time specifically waiting for input. A
future attempt needs an immutable, fully resolved prefix, the same budgets
and primitive checks, and a single final publication after file validation.
Test a bad final line, a late duplicate name and fallback after early work.

Also defer global value sharing. [SHARED.md](SHARED.md) bounded the
benefit at about 7% of the eight-domain Lean kernel on its workload.
Orleans found 98.4% of renumbered repeats in a shared *syntax* table.
Private copies cost 11–22% more kernel instructions there. That is a
reason to test sharing syntax if checkpoint 2 justifies it. Sharing live
closures across sessions has a different cost and proof obligation.

## A separate queue for slow proofs

The 54 `perf/` cases cost the published LeanOx 273.38 G instructions and
32.62 s summed over fresh processes. PluPlu spent 8.90 G and 2.77 s.
These cases can expose timeouts even though they do not set the Mathlib
clock. Use them to reject bad changes at every checkpoint.

* `discarded-argument-chain` alone took 32.39 G and 4.07 s. Test whether
  a failed guess finances the next guess. `probe_args` sizes an attempt
  from fuel already spent, `met_past` has its own allowance, and one
  equal-rank branch in `delta_loop` calls `same_args` directly. Count
  conclusive, failed and cut probes, nested work and subsequent reductions.
  Compare [PluPlu's approach](https://github.com/firstpair/pluplu/blob/79758f94e65c5fb9f34d06fe1a802c07ffd9bb43/src/probe.h).
  Only work outside guesses earns credit. Charge nested work once. Keep
  declaration fuel monotone and treat exhaustion as inconclusive. Double
  chain length twice at fixed argument cost, then invert which side is
  expensive with `args-before-unfold-tree`. Include `unit-like-eta-fail`,
  mixed cheap and costly guesses and [delta_test](test/delta_test.ml).
  Require the same answers and roughly linear growth on the chain.
* Four `proj-applied-struct` and `unfold-before-literal` cases cost
  106.28 G together. Trace the doubled induction hypothesis `ih (ih a)`
  under the wrappers before proposing any arithmetic shortcut. Preserve
  recursor validation, the edition's reduction order and number limits.
  Include changed negative controls. Track `gf3-matrix-product` separately
  at 46.17 G. No dispatch by theorem name or fixture.

## What a green result means

The [first Continuous Proving draft](https://github.com/firstpair/brattle/blob/16b50038f02642c8b100acbceb498e033ef58b44/papers/continuous-proving/paper.md)
asks which proof, checked by which program, is still evidence after an
edit. The [second draft and appendix](https://github.com/firstpair/brattle/blob/16b50038f02642c8b100acbceb498e033ef58b44/papers/continuous-proving-ii/paper.md)
ask which executable ran and whether the test reached the changed code.
Apply both questions to this release.

* Keep a run record outside the timed process with source and binary
  hashes, toolchain, edition, input digest, worker count, flags, path
  taken, first failing declaration, resource outcome and counters. Preserve
  the whole sequence of preceding declarations. Saving only the last
  rejected term loses the reason for the test.
* A change to conversion invalidates earlier evidence for every check
  that could have used it. In the absence of a dependency record replay
  the full suite. A store-cache hit proves only that decoding was reusable.
  Never reuse a verdict across editions, trusted inputs or kernel builds.
  Keep proof checking independent of IR and runtime externs.
* For each fix keep a failing control that changes the result when the
  old behaviour is restored. Also retain a passing neighbour. If a path
  was bypassed, no fact about it was tested. If a run stopped for resources,
  record that separately. The same discipline applies inside the kernel.
  The [Brattle book's example of atomicity](https://github.com/firstpair/brattle/blob/16b50038f02642c8b100acbceb498e033ef58b44/book/09-charter.md)
  suggests an explicit test for every exit from speculation. After a cut
  the live locals and stack must be intact, and only completed facts may
  remain visible.

## Reproduce the review

From the LeanOx root, with Python 3.11+ and both stock toolchains under
elan or `LEAN_437` and `LEAN_438` pointing to their installation roots.
[The replay script](bench/astra1/replay.py) expects sibling checkouts of
`blean-book` at `85a8cd9` (generator and pairs manifest), `pluplu-book`
with `fd9ab82` in its history, and `brattle` at `16b50038` (paper II's
generator driver and replay.csv). Pass `--src DIR` for another parent.
The first replay **should exit 1 on 0.3.4**. It saves the cases for
shrinking and prints each difference. Run the second separately.

```sh
opam exec --switch=5.4.0+ox -- dune build --profile release bin/main.exe
L="$PWD/_build/default/bin/main.exe"
lab=$(mktemp -d)
m="$HOME/src/lean/exports/Mathlib-4.38.ndjson"
python3 -B bench/astra1/replay.py "$L" --save-cases "$lab/histories"
```

```sh
ln -s "$m" "$lab/mathlib.ndjson"
python3 -B bench/astra1/replay.py "$L" --arena \
  ../pluca/build/submission/arena/_build/tests "$lab" ../blastra/build/sprint25/verified
```

The fixture roots are the local copies available during the review.
Any combination of roots with the named files and SHA-256s in
[arena.csv](bench/astra1/arena.csv) works. The small test download alone
is insufficient. The CSV contains **local 0.3.4 exits** alongside **published
0.3.3 and PluPlu timings**. A blank timeout in the source became 60 s in
the harness. The original results.json digest was
`9c59882c6888fdcdbd4b9ee328c8fc0be86de952ad9c4e4f311d4962de1cefbe`.
The local release executable was
`cf7414adbaadbb963de178ad8245b4b5ca60c872c2ae2837fe51073dc1b9dd6a`.

To repeat the counters, use a disposable copy. Never benchmark the build
with observation enabled against an ordinary build.

```sh
mkdir "$lab/probe"
git archive ca2f12c | tar -xf - -C "$lab/probe"
patch="$PWD/bench/astra1/census.patch"
(
  cd "$lab/probe" &&
  git apply "$patch" &&
  opam exec --switch=5.4.0+ox -- dune build --profile release bin/main.exe &&
  LEANOX_STATS=1 CENSUS=7 _build/default/bin/main.exe check -j 8 "$m"
)
```

Sum the worker rows in [census.csv](bench/astra1/census.csv) by column.
The header follows the fields printed after `CENSUS`. Only visits, keys
and their outcomes are sampled. Interner and inferred Pi counts are for
the whole run. Session assignment varies by schedule. For the phase table
build `tools/bench_parse.exe` and `tools/bench_export.exe` with the same
release profile in the original tree. Invoke each with `8 "$m"`, setting
`LEANOX_GRAPH=1` on the latter only. Wrap each process in macOS
`/usr/bin/time -l` and rotate as above.

### Reading trail

* LeanOx [inside the kernel](guide/8-inside.md), [trying to fool it](guide/9-fooling-it.md),
  [failed experiments and profiles](FASTER.md), [handoff](HANDOFF.md).
* BLean `guide/05-reader.md`, chapters 10–16 and `guide/data/pairs.json`
  at `85a8cd9`. Check the submitted tree `dc7cb61` separately from
  `8f64aa0` on the board and subsequent work in BLean and Blastra.
* PluPlu book `fb0f06a`, chapters 5–9, `guide/evidence/history.py` and
  `clocks.csv`. Compare the submitted `79758f9` with the later PluPlu
  and Pluca experiments. The paper's replay includes the bad histories.
* Morrobay, Orleans `cdbd67e`, `export/src/copies.rt`,
  `kernel/src/k2.rt`, `DESIGN.md` §§17–18 and the December 27 entries
  in `GOALS.md`. Orleans book `ee4fad5`, chapters 5–9. The published
  run predates the work on cold files.
* Brattle `16b50038`, Continuous Proving I §§ “A vocabulary for partial
  knowledge” and “Decide what must be checked again”, II § “The price
  of a second opinion”, appendix and `evidence/`. See also
  `../cp-review/answers.md` on identifying the binary and confirming
  the failing fixture reached the intended rule.

## Decision for the next Arena entry

1. **Conformance commit.** Replay both suites and the latest Arena
   inputs, then `make test` and `make oracle`. Run the named fuzz families
   below. Restore coverage for slean's new `numbers` family separately.
   At `5c16663855` it reaches no question in our recorder. Investigate
   the known `fast_kernel_queries` normal form difference in
   `make slean-kernel` separately from verdicts. Check that the numeral
   limits and resource diagnostics on adversarial inputs remain visible.
2. **One performance commit per winner.** Build two release executables
   with the same compiler. Set `candidate` and `baseline` to their absolute
   paths. Smoke-test Init and Std, then measure the full export and
   installed Lean. Keep warm module cache and direct reads separate.
   Each commit gets its own handoff entry. Remove losing paths.

```sh
make kernel-fuzz SEED=1 CASES=2000 FAMILY="arithmetic equations inductive long proofs rare shapes variables"
tools/ab.sh "$m" 7 "$candidate" "$baseline" 8
tools/ab.sh "$m" 7 "$candidate" "$baseline" 1
LEANOX_CACHE=off tools/ab.sh Lean 7 "$candidate" "$baseline" 8
tools/ab.sh Lean 7 "$candidate" "$baseline" 8
make bench-references MODULE="$m" JOBS=8 ROUNDS=7
```

3. **Proposed threshold.** Aim for at least 5% lower median paired
   eight-worker time with at least six of seven wins and a reduction
   in instructions. Report minimum, median, every A/B time and instruction
   ratio, cycles, RSS and allocations from separate stats runs. Repeat
   noisy results or a trade between clocks on quiet hardware. Investigate
   any repeatable one-worker or small-input regression and any memory
   increase. Record rebuilt slean and gruszka revisions. Report prepacked
   Susz separately. Compare the final candidate to both the corrected
   baseline and the published source on that machine.
4. **Linux rehearsal.** Use a clean disposable x86-64 Linux checkout
   for [the Arena build](tools/arena-build.sh), which removes its build
   and opam directories. Run `sh tools/arena-build.sh`, then
   `./leanox check -j 8 "$m"` and the full replay. Measure process elapsed
   time including exit, CPU, instructions and peak RSS on eight CPUs,
   alternating builds with resident and separately cold input. Do not
   infer a cold run from a warm-up loop or rely on PR CI for Mathlib.
5. **Submission.** Freeze the exact tested revision on the release branch.
   Recheck the [current rules](https://github.com/leanprover/lean-kernel-arena#contributing-checkers)
   and [LeanOx entry](https://github.com/leanprover/lean-kernel-arena/blob/2c1a9450204a53fb49a15d32725f036e224f717c/checkers/leanox.yaml).
   Prepare a version and full revision update retaining eight workers.
   Include verdicts, evidence of the 4.37 fix and both performance clocks.
   After approval and publication, verify the recorded revision, all
   verdicts and the Mathlib job against the saved baseline.

Start with two small 4.37 regression tests. The review leaves the
production checker and the published Arena entry unchanged.
