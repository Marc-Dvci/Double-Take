# Double Take

![QNX 8.0](https://img.shields.io/badge/QNX-8.0-176ea3)
![Host tests](https://img.shields.io/badge/host_tests-87_passed-26775a)
![Keyed trials](https://img.shields.io/badge/keyed_trials-64%2F64-26775a)
[![MIT](https://img.shields.io/badge/license-MIT-555)](LICENSE)

![Order 481 arrives again after 482. The device that remembers only its last order dispenses a second 481.](docs/workbench.png)

**Double Take helps QNX developers reproduce a service crash that makes one successful order dispense twice.**

I worked on payment systems audits. For this test I wanted a way to count a duplicate by eye. I used rubber ducks.

The [label queue](examples/label_queue.c) makes the same problem visible in a directory. A [shell inspection on QNX](evidence/spool.txt) found two separate eight-byte files for order 481 after a blind retry. Keeping the original receipt left one file. [Repeat the inspection](docs/guide.md#read-the-job-files).

| | |
|---|---|
| Try it | Run `python -m doubletake serve` and open the [workbench](http://127.0.0.1:8000/lab). Python 3.10 or later is enough. |
| Category | Developer Tooling & Host Tools |
| Bonus | Best Use of QNX-specific Technologies |
| Target | QNX OS 8.0.0, x86-64, QEMU with WHPX. C on the target, Python and JavaScript on the host. |
| Result | A one-entry cache failed [16 of 48 schedules](evidence/matrix.txt). Full key history passed all 48. |

## For judges

| Criterion | Where to look |
|---|---|
| Implementation | [The director](qnx/main.c#L138) checks two blocked threads, controls the reply and waits for HAM to restart the service. [Live session](evidence/manual.txt). |
| Design | [Compare two runs](docs/compare.png) at the same client error. Change the recovery policy. Select a longer failure and shorten it to a measured example. |
| Potential impact | [Test a reconnect change](docs/guide.md) in CI. The command returns a failure even if the client reports success. |
| Innovation | [Match client histories](doubletake/evidence.py#L128) and look for a difference in the device records. [Test against an independent search](tests/test_evidence.py). |
| QNX technologies | [Message gates](qnx/dt.c#L26), [HAM](qnx/main.c#L33), [thread status](qnx/main.c#L60), [resource manager](qnx/control.c#L91), [kernel trace](evidence/kernel.txt). |

## Run a new experiment

Select **Interleaved retry** in the [workbench](http://127.0.0.1:8000/lab). Run the comparison. The first worker accepts 481 and exits before replying. Order 482 arrives. When 481 returns, a cache holding only 482 lets a duplicate through.

Change the second order to 481 with payload 1. Run it again. The same cache works when the requests are consecutive. Try **Label conflict**, edit the values or generate a new workload. Save a plan to use as a regression test. The [matrix](http://127.0.0.1:8000/matrix) opens any recorded two-order schedule in the editor.

By default the host runs disposable worker processes against SQLite or job files. Run `python -m doubletake serve --host lab` to send those plans to a [QNX guest](docs/guide.md#build-a-target). The header identifies the backend. [Native dispenser run](evidence/interleaved.json) · [Native queue run](evidence/labels.json) · [Integrate a queue](docs/guide.md#integrate-a-test-build).

## Reproduce the duplicate

Choose **Recorded QNX trials** or run `python -m doubletake demo` and open `out/index.html`.

![Playback of the recorded QNX trials and the change to keyed retry](docs/replay.gif)

1. Select **Compare at error**. Both clients have received `ESRCH`. In A the chute is empty. In B one duck has already passed the counter.
2. Select **Replay** to continue. Both clients retry order 481. Both receive success. B now has two ducks.
3. Switch **Recovery** to **Keyed retry**. The device remembers the request across service restarts. Each run ends with one duck.
4. Switch **Fixture** to **Label queue**. The second adapter counts accepted job files. The same test applies to a print service.

The console reads a recording. The native director can also [stop at each gate on a running target](docs/guide.md#choose-a-gate-live). Each lane starts a separate order in a fresh fixture. The slider follows event order and aligns the shared error. It carries no timing scale.

## How it works

A maintainer has changed the recovery loop for a dispenser service. A health check can confirm the service came back. A count at the chute answers the next question. How many items left the machine?

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant D as Director
    participant F as Device
    participant H as QNX HAM
    C->>S: MsgSend order 481
    S->>D: BEFORE
    D-->>S: MsgReply to worker
    S->>F: Apply 481
    F-->>S: Recorded
    S->>D: AFTER
    D->>F: Read count
    D-->>S: Terminate at checkpoint
    S--xC: MsgSend returns ESRCH
    H->>S: Restart
    C->>S: Retry 481
    D->>F: Check final count
```

The service is a separate process. Its worker sends a second synchronous message while the original client waits. The director holds the receive ID. At each gate it reads both wait states through `DCMD_PROC_TIDSTATUS`. It can release the worker or ask that worker to terminate itself. The test service is disposable.

The [QNX MsgSend reference](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html) describes what happens when the server dies. Both examples above lose the server while waiting for a reply. Only the device can distinguish them. [HAM](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/h/ham.html) starts the replacement. The client reconnects to its new channel.

The director identifies the worker from the kernel's message metadata. In a [threaded service](evidence/threaded.txt), the main thread waits in JOIN while thread 2 handles the order. The director checks thread 2 on both sides of the operation, including after the restart. [Run both service layouts and the native test suites](docs/guide.md#verify-a-native-build).

## Evidence and scope

| Claim | Code | Check |
|---|---|---|
| A stale step cannot advance a later gate | [Control device](qnx/control.c) | [Manual transcript](evidence/manual.txt) |
| Concurrent requests can both be pending before release | [SEND state check](qnx/main.c#L94) | [Queued trials](evidence/qnx.txt) |
| A repeated ID with a changed payload is rejected | [Device adapters](qnx/adapters.c) | [Conflicting payload trials](evidence/depth4.txt) |
| Twenty failures in the main set have shorter measured examples | [Reduction](doubletake/evidence.py#L154) | [Reduction test](tests/test_evidence.py) |
| An inconsistent count stops scoring | [Parser](doubletake/evidence.py) | [Faulty adapter](tests/faulty.c) and [target output](evidence/faulty.txt) |

On the guest, QNX runs the processes, messaging, restarts and queue files. The dispenser is a software model. A label counts when the job enters the queue. The worker reopens the queue after restart. Each comparison starts fresh and accepts up to 24 requests per policy. The observer remains up. Power loss, mid-write interruption and physical delivery need separate evidence.

## Run it

```sh
python -m doubletake demo
python -m doubletake check --session evidence/depth4.txt --out out/deep
python -m doubletake compare --plan examples/labels.json --out out/labels
```

The second command exits 1 because the file contains failing controls. The third runs both policies and scores the candidate. For the workbench, `docker compose up --build` serves the [local app](http://127.0.0.1:8000/lab). The [build guide](docs/guide.md) covers guest setup, live stepping and CI.

[Measurements and audit](docs/results.md) · [Test contract](docs/design.md) · [MIT licence](LICENSE)
