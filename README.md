# Double Take

![QNX 8.0](https://img.shields.io/badge/QNX-8.0-176ea3)
![Host tests](https://img.shields.io/badge/host_tests-61_passed-26775a)
![Keyed trials](https://img.shields.io/badge/keyed_trials-64%2F64-26775a)
[![MIT](https://img.shields.io/badge/license-MIT-555)](LICENSE)

![The same order produces two ducks after a blind retry. A keyed retry keeps one.](docs/console.png)

**Double Take helps QNX developers reproduce a service crash that makes one successful order dispense twice.**

I worked on payment systems audits. For this test I wanted a way to count a duplicate by eye. I used rubber ducks.

| | |
|---|---|
| Try it | Run `python -m doubletake demo` and open `out/index.html`. Python 3.10 or later is enough. |
| Category | Developer Tooling & Host Tools |
| Bonus | Best Use of QNX-specific Technologies |
| Target | QNX OS 8.0.0, x86-64, QEMU with WHPX. C on the target, Python and JavaScript on the host. |
| Result | On the [same 64 schedules](evidence/depth4.txt), blind retry produced 56 duplicates. The keyed device produced one effect each time. |

## For judges

| Criterion | Where to look |
|---|---|
| Implementation | [The director](qnx/main.c#L115) checks two blocked threads, controls the reply and waits for HAM to restart the service. [Live session](evidence/manual.txt). |
| Design | [Compare two runs](docs/compare.png) at the same client error. Change the recovery policy. Select a longer failure and shorten it to a measured example. |
| Potential impact | [Test a reconnect change](docs/guide.md) in CI. The command returns a failure even if the client reports success. |
| Innovation | [Match client histories](doubletake/evidence.py#L128) and look for a difference in the device records. [Test against an independent search](tests/test_evidence.py). |
| QNX technologies | [Message gates](qnx/dt.c#L26), [HAM](qnx/main.c#L32), [thread status](qnx/main.c#L58), [resource manager](qnx/control.c#L91), [kernel trace](evidence/kernel.txt). |

## Reproduce the duplicate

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

## Evidence and scope

| Claim | Code | Check |
|---|---|---|
| A stale step cannot advance a later gate | [Control device](qnx/control.c) | [Manual transcript](evidence/manual.txt) |
| Concurrent requests can both be pending before release | [SEND state check](qnx/main.c#L97) | [Queued trials](evidence/qnx.txt) |
| A repeated ID with a changed payload is rejected | [Device adapters](qnx/adapters.c) | [Conflicting payload trials](evidence/depth4.txt) |
| Twenty failures in the main set have shorter measured examples | [Reduction](doubletake/evidence.py#L154) | [Reduction test](tests/test_evidence.py) |
| An inconsistent count stops scoring | [Parser](doubletake/evidence.py) | [Faulty adapter](tests/faulty.c) and [target output](evidence/faulty.txt) |

QNX runs the processes, messaging, restarts and queue files. The dispenser is a software model. A label counts when the job enters the queue. Both devices stay up during service loss. The key covers one command in a fresh fixture. Power loss, device restart and physical delivery need separate evidence.

## Run it

```sh
python -m doubletake demo
python -m doubletake check --session evidence/depth4.txt --out out/deep
```

The second command exits 1 because the file contains failing controls. For a live run use the [build and integration guide](docs/guide.md). For the browser alone, `docker compose up --build` serves the report on [localhost](http://127.0.0.1:8000).

[Measurements and audit](docs/results.md) · [Test contract](docs/design.md) · [MIT licence](LICENSE)
