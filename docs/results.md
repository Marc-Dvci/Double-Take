# Results

I ran the C programs on QNX OS 8.0.0 x86-64 in QEMU 11.1 with WHPX, two virtual CPUs and 2 GB of RAM. The build used QNX SDP 8.0 and `qcc -Vgcc_ntox86_64 -O2 -Wall -Wextra -Werror -g`. Both session headers include the guest's `cksum` of the binary. Debug paths can change that value on a rebuild.

## What changes with a key

In [the first session](../evidence/qnx.txt), trials 3 and 4 both returned error 3 and then success. The initial services had PIDs 10084378 and 10108954. Their replacements had PIDs 10084380 and 10108956. Trial 4 dispensed twice.

The first 70 trials cover both devices, up to three service losses and 140 restarts. They include a healthy run for each policy and device. The two retry policies also run with two simultaneous submissions per device.

| Policy | Trials | Pass | Duplicate | Missing | Unconfirmed |
|---|---:|---:|---:|---:|---:|
| Blind retry | 32 | 8 | 24 | 0 | 0 |
| Stop on loss | 6 | 2 | 0 | 2 | 2 |
| Keyed retry | 32 | 32 | 0 | 0 | 0 |

The [second session](../evidence/depth4.txt) covers up to four losses. Each retry policy gets 64 trials. Each device contributes one healthy trial, two queued requests in one trial and 30 crash sequences of length one to four. Blind retry produced duplicates in 54 trials. The other ten had one effect each. All 64 keyed trials passed. Stop on loss adds six controls. All 70 schedules common to the two recordings agreed after removing runtime PIDs and the relative order of restart and error notifications.

A pass needs one observed effect and a successful client result. A failure with zero effects is missing. An error with one effect is unconfirmed. A successful response with no effect is a false success. Counts above one are duplicates. A record with missing gates or conflicting observations is inconclusive.

## When the last ID fails

The [interleaved experiment](../evidence/interleaved.json) starts 481, loses its reply, accepts 482 and retries 481. The short cache accepts 481 twice. Full history finds the original receipt. In the [queue run](../evidence/labels.json) the worker exits both before and after a job. Its replacement reads the accepted file. The observer counts two distinct jobs. Reusing order 455 with payload 9 instead of 8 returns a conflict.

The [matrix](../evidence/matrix.txt) holds 96 measured runs. Two IDs appear twice each. Six orders preserve the sequence within each ID. Each ID can lose its first reply before or after the operation. Both second attempts complete. Six orders times four choices times two devices gives 48 trials per policy.

| Device | Last ID only, failed | Full history, failed |
|---|---:|---:|
| Dispenser | 8 / 24 | 0 / 24 |
| Label queue | 8 / 24 | 0 / 24 |

AABB and BBAA passed with either policy. In ABAB, if both first attempts take effect, each retry evicts the other ID. The short cache produces four effects for two orders. The [matrix test](../tests/test_matrix.py) checks every observed count against a separate sequence model. Run `python -m doubletake matrix --host lab --out out/matrix` to repeat it.

## Counted outside Double Take

The [outside count](../evidence/outside-count.txt) ran the interleaved plan on the label queue: 481 with its reply lost
after the job was written, then 482, then 481 again. Both policies gave the client ESRCH, OK and OK. After every Double
Take process had exited, a [shell consumer](../qnx/count-queue.sh) drained the spool and printed one label per job file.

| Policy | Client replies | Labels printed for 481 | Labels printed for 482 |
|---|---|---:|---:|
| Last ID only | ESRCH, OK, OK | 2 | 1 |
| Full history | ESRCH, OK, OK | 1 | 1 |

The same plan through the workbench's QNX backend gave the same counts ([comparison](../evidence/interleaved-labels.json)):
3 jobs and one duplicate for the one-entry cache, 2 jobs and none for full history. CI runs the plan on the host's
worker processes on every push and writes both runs to the run page.

## Finding a pair

I group trials by batch, fixture, policy, order ID and the sequence of client return codes through a failed attempt. The single-order suite uses payload 1. The workbench accepts a payload per request. A pair counts if the two device counts differ at that attempt. I exclude process IDs, elapsed time and later replies. The first 70 trials yielded 400 matches. One trial can belong to many pairs, including at different attempts. A matched pair can still finish correctly under keyed retry.

For each failure the reducer tries shorter subsequences of the crash choices, starting with no crash. It keeps the first recorded trial in the same group with the same fixture, policy and verdict. Twenty failures reduced to one crash after the effect. The reduction covers observed schedules.

## Equal trial budget

The other 80 trials use the duck fixture and blind retry. Each of 20 rounds gives each method two restarts. Visiting both gates found a pair in 20 rounds. Sampling the same gates uniformly with replacement using Python seed 481 found a pair in 9. There were 11 draws of before/before, 5 of before/after and 4 of after/before. The probability of drawing both gates in two independent choices is one half. This compares checkpoint selection. It says nothing about wall-clock fault injection or production failure rates.

## Audit

- I checked the [job files from the QNX shell](../evidence/spool.txt) with `cksum` and `od`. Two distinct paths contained the same order and payload after blind retry. The keyed run retained one file. This recording used a [fresh build](guide.md#read-the-job-files) from the source archive.
- I repeated the 96 matrix trials with the rebuilt binary. Both policies reproduced the original totals. I also exercised the 24-request limit with alternating before and after losses over seven IDs. Each policy used 25 distinct worker PIDs per device. The guest and Docker runs agreed on the issue lists and counts, with 12 effects for blind retry and seven for full history. Every attempt lost its reply, so neither policy confirmed the orders.

- The [expected outcomes](../tests/contracts.csv) precede the implementation in commit `9145e22`. The [tests](../tests/test_evidence.py) apply all 12 rows to both devices and check the deeper run with a separate counting rule.
- The [manual run](../evidence/manual.txt) shows both REPLY edges. The director refused a stale command at stop 2. A separate [traceprinter extract](../evidence/kernel.txt) shows user event 481 on both sides of the operation, before and after the service replacement. Its first data word is the order ID and its second is 2 before the effect or 3 after it. The replacement's parent is HAM, PID 299026.
- The [negative control](../tests/faulty.c) acknowledged a dispense without recording an effect. The second adapter returned one then zero. The [output](../evidence/faulty.txt) exercises false success and contradictory evidence.
- I ran 88 host tests with pytest. Coverage.py recorded 588 of 593 statements and 212 of 216 branches across the Python package. Native checks run on the guest. The coverage figures apply only to Python.
- The [native check](guide.md#verify-a-native-build) built both service layouts and reproduced the 134 recovery and control trials and 96 matrix runs on QNX. In the [threaded run](../evidence/threaded.txt), the original worker and its replacement each used TID 2. The wait check rejects a transcript if the selected thread differs.
- The [browser run](../tests/browser.py) exercised Chrome 158 at 1440 × 920 and 390 × 844. Axe-core 4.14.1 reported zero violations on the initial view, the evidence dialog and the mobile view. The [workbench checks](../tests/browser_lab.py) exercised both backends, plan import and export, policy selection, step controls and the matrix on a mobile viewport.
- I built a fresh source archive and ran the host tests again. A second guest ran the rebuilt binary. The same after-effect schedule produced two effects with blind retry and one with keyed retry.
- I changed six rules one at a time in a separate copy. The suite caught all six changes. They affected the duplicate threshold, pair comparison, expected error code, subsequence search, count continuity and payload conflict check.
- I built the Docker image and served the report through Compose on loopback. The browser submitted fresh plans to the container and checked the results.

```sh
python -m pip install -r requirements-dev.txt
python -m coverage run -m pytest -ra --randomly-seed=481
python -m coverage combine
python -m coverage report -m
python -m doubletake demo
python -m playwright install chromium
npm install --ignore-scripts --no-save axe-core@4.14.1
python tests/browser.py node_modules/axe-core/axe.min.js
python -m tests.browser_lab node_modules/axe-core/axe.min.js
```

Use `python -m doubletake record --host lab --out out/new` to repeat the first session and `python -m doubletake explore --host lab --depth 4 --out out/deep` for the second. Keep the original recordings for comparison.
