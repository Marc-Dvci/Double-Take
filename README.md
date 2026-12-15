# Double Take

[![Tests](https://github.com/Marc-Dvci/Double-Take/actions/workflows/test.yml/badge.svg)](https://github.com/Marc-Dvci/Double-Take/actions/workflows/test.yml)
[![CodeQL](https://github.com/Marc-Dvci/Double-Take/actions/workflows/codeql.yml/badge.svg)](https://github.com/Marc-Dvci/Double-Take/actions/workflows/codeql.yml)
[![Recorded QNX trials](https://img.shields.io/badge/live-recorded_QNX_trials-e0a800)](https://marc-dvci.github.io/Double-Take/)
![QNX 8.0](https://img.shields.io/badge/QNX-8.0-176ea3)
![Host tests](https://img.shields.io/badge/host_tests-88_passed-26775a)
![Keyed trials](https://img.shields.io/badge/keyed_trials-64%2F64-26775a)
[![MIT](https://img.shields.io/badge/license-MIT-555)](LICENSE)

[![Watch the 2:50 film: one order, two ducks, and the QNX test that catches the duplicate](docs/film.jpg)](https://youtu.be/1ONWkVe0Gk4)

[Watch the film (2:50)](https://youtu.be/1ONWkVe0Gk4) · [Recorded QNX trials](https://marc-dvci.github.io/Double-Take/) · [Workbench in Codespaces](https://codespaces.new/Marc-Dvci/Double-Take?quickstart=1)

**Double Take helps QNX developers reproduce a service crash that makes one successful order dispense twice.**

I worked on payment systems audits. For this test I wanted a way to count a duplicate by eye. I used rubber ducks.

> [!TIP]
> Nothing to install: open the [150 recorded QNX trials](https://marc-dvci.github.io/Double-Take/) in a browser, or [run the workbench in GitHub Codespaces](https://codespaces.new/Marc-Dvci/Double-Take?quickstart=1) and send your own orders.

[Why it matters](#why-it-matters) · [For judges](#for-judges) · [Try it](#run-a-new-experiment) · [How it works](#how-it-works) · [Evidence](#evidence-and-scope) · [Run it](#run-it)

| | |
|---|---|
| Live | [Recorded QNX trials](https://marc-dvci.github.io/Double-Take/) · [Workbench in Codespaces](https://codespaces.new/Marc-Dvci/Double-Take?quickstart=1) · `python -m doubletake serve` |
| Category | Developer Tooling & Host Tools |
| Bonus | Best Use of QNX-specific Technologies |
| Target | QNX OS 8.0.0, x86-64, QEMU with WHPX. C on the target, Python and JavaScript on the host. |
| Result | A one-entry cache failed [16 of 48 schedules](evidence/matrix.txt). Full key history passed all 48. Counted [outside Double Take](evidence/outside-count.txt): the same interleaved retry printed order 481 twice under the one-entry cache and once under full history. |
| Tests | 88 host tests covering 99 % of the lines and 98 % of the branches of the Python package, browser checks with axe-core, and a [native check](docs/guide.md#verify-a-native-build) that rebuilds both service layouts and repeats the QNX runs. |

## Why it matters

QNX runs machines that act on the physical world: medical devices, robot cells, vehicles and industrial controllers. When a service dies after it acts and before it replies, its client sees the same error as when nothing happened. A reconnect that retries can repeat an action that cannot be taken back, and a restart test that checks the service came back still passes.

QNX makes that gap testable. A service call is a synchronous message, so the moment between doing the work and replying is a kernel state: the client is REPLY-blocked on the service. Double Take holds that state open, checks it through procfs, ends the service on a chosen side of the effect, lets HAM restart it and counts what the device did. The saved schedule then fails the build whenever a retry dispenses twice.

The [label queue](examples/label_queue.c) shows the same problem in a directory. A [shell inspection on QNX](evidence/spool.txt) found two separate eight-byte files for order 481 after a blind retry. Keeping the original receipt left one file. [Repeat the inspection](docs/guide.md#read-the-job-files).

The count does not have to come from Double Take. In the [outside count](evidence/outside-count.txt), the guest runs orders 481, 482 and 481 again, with the first reply lost after the job was written. Both policies give the client the same replies: ESRCH, then OK, then OK. Then every Double Take process exits, and a separate [shell consumer](qnx/count-queue.sh) drains the spool, prints each job as a label and counts them. With the one-entry cache it printed 481 twice. With full key history it printed 481 once. CI runs the same plan on every push and puts both runs, client replies beside job counts, on the run page and in the `double-take-report` artifact.

## For judges

| Criterion | Where to look |
|---|---|
| Implementation | [The gate loop](https://github.com/Marc-Dvci/Double-Take/blob/v1.0.0/qnx/main.c#L203-L237) checks both REPLY waits with `DCMD_PROC_TIDSTATUS`, follows the worker by its sender TID, then releases it or ends it at the checkpoint. [Live session on QNX](evidence/manual.txt). |
| Design | [Recorded QNX trials](https://marc-dvci.github.io/Double-Take/): select **Compare at error**, then **Replay**. The [workbench](https://codespaces.new/Marc-Dvci/Double-Take?quickstart=1) edits up to 24 sends, compares two retry policies and saves the plan for CI. |
| Potential impact | [Gate a change in CI](docs/guide.md#gate-a-change-in-ci): exit 1 on a duplicate even when the client reports success. [Test your own queue](docs/guide.md#integrate-a-test-build) through three C functions. |
| Innovation | [Pair runs](https://github.com/Marc-Dvci/Double-Take/blob/v1.0.0/doubletake/evidence.py#L128-L151) whose client histories match and whose device counts differ, then [shorten a failure](https://github.com/Marc-Dvci/Double-Take/blob/v1.0.0/doubletake/evidence.py#L154-L177) to a measured example. [Tests against an independent search](tests/test_evidence.py). |
| QNX technologies | [Message gates](https://github.com/Marc-Dvci/Double-Take/blob/v1.0.0/qnx/dt.c#L26-L34), [HAM restart](https://github.com/Marc-Dvci/Double-Take/blob/v1.0.0/qnx/main.c#L33-L41), [thread state through procfs](https://github.com/Marc-Dvci/Double-Take/blob/v1.0.0/qnx/main.c#L60-L73), [resource manager](https://github.com/Marc-Dvci/Double-Take/blob/v1.0.0/qnx/control.c#L44-L75), [kernel trace user events](evidence/kernel.txt). |

## Run a new experiment

![Order 481 arrives again after 482. The device that remembers only its last order dispenses a second 481.](docs/workbench.png)

Open the workbench in [Codespaces](https://codespaces.new/Marc-Dvci/Double-Take?quickstart=1), or run `python -m doubletake serve` and visit http://127.0.0.1:8000/lab. Select **Interleaved retry** and run the comparison. The first worker accepts 481 and exits before replying. Order 482 arrives. When 481 returns, a cache holding only 482 lets a duplicate through.

Change the second order to 481 with payload 1. Run it again. The same cache works when the requests are consecutive. Try **Label conflict**, edit the values or generate a new workload. Save a plan to use as a regression test. The matrix at `/matrix` opens any recorded two-order schedule in the editor.

By default the workbench runs disposable worker processes against SQLite or job files. Run `python -m doubletake serve --host lab` to send the same plans to a [QNX guest](docs/guide.md#build-a-target). The header names the backend. [Native dispenser run](evidence/interleaved.json) · [Native queue run](evidence/labels.json) · [Integrate a queue](docs/guide.md#integrate-a-test-build).

## Reproduce the duplicate

Open the [recorded QNX trials](https://marc-dvci.github.io/Double-Take/), or run `python -m doubletake demo` and open `out/index.html`.

![Playback of the recorded QNX trials and the change to keyed retry](docs/replay.gif)

1. Select **Compare at error**. Both clients have received `ESRCH`. In A the chute is empty. In B one duck has already passed the counter.
2. Select **Replay** to continue. Both clients retry order 481. Both receive success. B now has two ducks.
3. Switch **Recovery** to **Keyed retry**. The device remembers the request across service restarts. Each run ends with one duck.
4. Switch **Fixture** to **Label queue**. The second adapter counts accepted job files. The same test applies to a print service.

The console reads the session recorded on the QNX guest. The native director can also [stop at each gate on a running target](docs/guide.md#choose-a-gate-live). Each lane starts a separate order in a fresh fixture. The slider follows event order and aligns the shared error. It carries no timing scale.

## How it works

A maintainer has changed the recovery loop for a dispenser service. A health check can confirm the service came back. A count at the chute answers the next question. How many items left the machine?

![Sequence: the client sends order 481 to the service, the service sends BEFORE to the director and waits, the director replies, the service applies 481 to the device, sends AFTER, the director reads a count of 1 and replies exit, the client receives ESRCH, HAM restarts the service, the client retries 481 and the director reads the final count](docs/architecture.png)

The service is a separate process. Its worker sends a second synchronous message while the original client waits. The director holds the receive ID. At each gate it reads both wait states through `DCMD_PROC_TIDSTATUS`. It can release the worker or ask that worker to terminate itself. The test service is disposable.

The [QNX MsgSend reference](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html) describes what happens when the server dies. Both examples above lose the server while waiting for a reply. Only the device can distinguish them. [HAM](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/h/ham.html) starts the replacement. The director hands the client the replacement's channel in its reply, and the client connects to it.

The director identifies the worker from the kernel's message metadata. In a [threaded service](evidence/threaded.txt), the main thread waits in JOIN while thread 2 handles the order. The director checks thread 2 on both sides of the operation, including after the restart. [Run both service layouts and the native test suites](docs/guide.md#verify-a-native-build).

## Evidence and scope

| Claim | Code | Check |
|---|---|---|
| A stale step cannot advance a later gate | [Control device](qnx/control.c) | [Manual transcript](evidence/manual.txt) |
| Concurrent requests can both be pending before release | [SEND state check](qnx/main.c#L94) | [Queued trials](evidence/qnx.txt) |
| A repeated ID with a changed payload is rejected | [Device adapters](qnx/adapters.c) | [Conflicting payload trials](evidence/depth4.txt) |
| An interleaved retry prints a label twice under the one-entry cache and once under full history, counted by a consumer outside Double Take | [Outside count](qnx/count-queue.sh) | [QNX transcript](evidence/outside-count.txt), [QNX comparison](evidence/interleaved-labels.json) |
| Twenty failures in the main set have shorter measured examples | [Reduction](doubletake/evidence.py#L154) | [Reduction test](tests/test_evidence.py) |
| An inconsistent count stops scoring | [Parser](doubletake/evidence.py) | [Faulty adapter](tests/faulty.c) and [target output](evidence/faulty.txt) |
| The workbench accepts only its own address | [Request check](doubletake/server.py) | [Loopback and Codespaces tests](tests/test_lab.py) |

On the guest, QNX runs the processes, messaging, restarts and queue files. The duck dispenser is a separate QNX process that owns its count. A label counts when the job enters the queue. The worker reopens the queue after restart. Each comparison starts fresh and accepts up to 24 requests per policy.

## Run it

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/Marc-Dvci/Double-Take?quickstart=1)

The host package needs Python 3.10 or later and nothing else.

```sh
python -m doubletake serve
python -m doubletake demo
python -m doubletake check --session evidence/depth4.txt --out out/deep
python -m doubletake compare --plan examples/labels.json --out out/labels
```

The first command serves the workbench at http://127.0.0.1:8000/lab and the recorded trials at http://127.0.0.1:8000/. The second writes the offline console to `out/index.html`. The third exits 1 because the file contains failing controls. The fourth runs both policies and scores the candidate. `docker compose up --build` serves the same app. The [build guide](docs/guide.md) covers guest setup, live stepping and CI.

To run the tests, install the pinned tools and start pytest.

```sh
python -m pip install -r requirements-dev.txt
python -m pytest
```

[Measurements and audit](docs/results.md) · [Test contract](docs/design.md) · [MIT licence](LICENSE)
