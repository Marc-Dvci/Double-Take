# Test a QNX service restart

## Run an experiment

Run `python -m doubletake serve` and visit the workbench at http://127.0.0.1:8000/lab, or open it in [GitHub Codespaces](https://codespaces.new/Marc-Dvci/Double-Take?quickstart=1). The local backend spawns processes. The dispenser commits to SQLite. The queue writes job files. Workers exit before or after applying the request. The page labels a lost local reply as NO REPLY. To run on QNX use `python -m doubletake serve --host lab` after the install below. Only the server operator can choose the target.

The editor accepts one to 24 requests. Each row has an order ID, integer payload and crash choice. Both numbers range from 1 to 999999. Each row is an explicit send. Repeat an ID to retry it. A policy can ignore earlier receipts, remember only the last one or consult all accepted jobs in the stream. The scorer uses the first submitted payload as intent. It checks the count after each request and flags duplicate effects, changed payloads, unexpected rejection, false success, missing effects and unresolved orders.

Open the matrix at http://127.0.0.1:8000/matrix and click any count. The editor loads that recorded schedule, ready to run on the chosen backend. The belt shows the latest five effects. The counter covers the full stream. The ledger reports counts per order ID. Save a plan to repeat it from a shell. Export evidence to keep the worker IDs, requests, outcomes and raw target messages.

```sh
python -m doubletake compare --plan examples/interleaved.json --out out/local
python -m doubletake compare --plan examples/labels.json --host lab --out out/native
python -m doubletake matrix --host lab --out out/matrix
```

`compare` scores the right-hand policy. `matrix` scores full history. Both return 1 for any candidate violation. A failing baseline alone leaves exit 0. Review `comparison.json` or `matrix.json` respectively. Each QNX run uses an isolated fixture. The local backend provides a second implementation for checking plans on a workstation. Its process IDs and exit semantics differ from QNX.

## Inspect an existing run

From the repository root, run `python -m doubletake demo` with Python 3.10 or later. Open `out/index.html`. You can copy that one file to another machine. It contains the event data, controls and artwork.

Use **Compare at error** to align the matching client failures. The lane that arrives first holds its previous event until both lanes can show the same failure together. Select a row to inspect one event. Open **Raw evidence** for the selected commands and their records. **Export JSON** saves the full batch. **All trials** includes the seeded comparison runs.

## Build a target

Use QNX SDP 8.0 on Linux or WSL with the x86-64 target, QNX image tools, HAM and OpenSSH installed. The build host needs Bash and make. Use an isolated development guest. The example image runs without a security policy and needs root access for the process inspections. The supplied launcher restricts networking and forwards SSH on loopback. Keep the disk, boot image and private key outside source control.

I built under WSL and booted on Windows with QEMU 11.1 and Windows Hypervisor Platform enabled. Start at the repository root in WSL. Use an SSH public key whose matching private key is available to the Windows SSH client.

```sh
source ~/qnx800/qnxsdp-env.sh
make -C qnx
mkdir -p build/vm
STARTUP_OPTS="-f 0,0,200M" COPY_TO="$PWD/build/vm" bash qnx/image.sh ~/.ssh/id_ed25519.pub
```

`build/dt` is the guest executable. `build/libdt.a` contains the C checkpoint client. The script creates a fresh image directory under the user's Linux home and prints its path. The timer option is specific to WHPX. The boot script uses the host CPU and masks AVX-512 features. On an existing QNX 8.0 x86-64 development target with HAM running, skip image creation and boot.

From Windows PowerShell, in the same project folder, run the launcher with QEMU on PATH or pass its executable path to `-Qemu`.

```powershell
.\qnx\boot.ps1
Get-Content build/vm/console-2262.log -Tail 15
```

The launcher prints the VM process ID and uses a temporary disk overlay. Close only this VM when finished. On my SDP installation the first SSH startup logged a missing `sshd-auth` helper. The post-start script links the helper and starts SSH again. Wait for startup to finish before connecting. I had to allow up to 20 seconds for the first SSH banner after boot.

Configure the SSH client on the host. This example uses a key in the host user's SSH directory. I used the OpenSSH programs bundled with Git for Windows, including for the Python commands.

```text
Host lab
    HostName 127.0.0.1
    Port 2262
    User root
    IdentityFile ~/.ssh/id_ed25519
    UserKnownHostsFile ~/.ssh/doubletake_hosts
```

Save the entry in the SSH config or pass a separate file with `-F` to SSH and SCP and `--config` to Double Take. Verify the guest key on first connection. Batch mode needs a working noninteractive login.

```sh
ssh lab 'uname -a; pidin | grep ham'
scp -O build/dt qnx/manual.sh lab:/tmp/
ssh lab 'chmod +x /tmp/dt; /tmp/dt duck blind after'
```

A normal duplicate trace ends with `result 2 0 2` and `end 2`. The middle zero is the client's success status. The final two is the count.

## Verify a native build

Run the [native regression check](../tests/target.py) from a trusted checkout on a machine with QNX SDP 8.0, Python 3.10 or later and SSH access to a dedicated idle test guest. This replaces `dt`, `dt-threaded`, `manual.sh` and `inspect-queue.sh` in the guest's `/tmp`. Choose a fresh output directory each time.

```sh
source ~/qnx800/qnxsdp-env.sh
python -m tests.target --host lab --out out/target
```

On Windows, run the Python command with `--wsl` to build with the SDP in WSL under `~/qnx800`. Pass `--config path/to/ssh-config` for a separate SSH configuration. The command forces both builds, installs them, checks two worker layouts with pidin, reads the job files and compares 134 recovery and control trials and 96 matrix runs to the recorded observations. It returns nonzero on any mismatch. The report includes deliberately failing controls. Use the command's exit status for this regression check. The public workflow runs the host and Docker checks without any guest credentials.

## Gate a change in CI

```sh
python -m doubletake explore --host lab --policy keyed --depth 4 --out out/keyed
python -m doubletake explore --host lab --fixture print --policy blind --cut after+before --out out/print
python -m doubletake replay --host lab --trial 4 --out out/replay
```

The first command should exit 0. The other two should exit 1 on the reference build. Replay defaults to [the recorded session](../evidence/qnx.txt). Pass `--session out/print/session.txt --trial 1` to select a trial in another capture. Use a fresh output directory for each run.

| Command | Behaviour |
|---|---|
| `demo` | Build an offline report, including known failures. |
| `check` | Score a session from disk. |
| `explore` | Launch fresh guest processes for each selected case. Depth 1 through 4 sets the maximum number of service losses. |
| `replay` | Repeat a recorded schedule. Compare gate choices, observed counts, return codes and verdict across launches. A changed result is reported as divergence. Use `explore --cut` to score an intended repair. |
| `record` | Run the standard 150 trials and produce a report including controls. |

`check`, `explore` and `replay` exit 0 for pass, 1 for a contract violation and 2 for invalid input or inconclusive evidence. `demo` and `record` return 0 after a complete export even when controls fail. All successful exports include `session.txt`, `report.json`, `junit.xml` and `index.html`. Publish JUnit for completed runs only. Treat exit 2 as an infrastructure failure. The target binary itself returns zero when the experiment completes. The host scores its output.

## Choose a gate live

Run `ssh lab 'sh /tmp/manual.sh'` for the scripted version. To choose the stops yourself, connect to the guest and use its shell.

```sh
/tmp/dt duck blind manual &
p=$!
node=/dev/doubletake-$p
cat "$node"
pidin | grep -w dt
echo "1 step" > "$node"
cat "$node"
echo "2 crash" > "$node"
cat "$node"
echo "3 step" > "$node"
cat "$node"
echo "4 step" > "$node"
wait "$p"
```

Read one command at a time. Wait for the next numbered stop before writing. The device accepts the current number followed by `step` or `crash`. A stale number fails. Each gate allows 45 seconds. The worker exits itself on a crash decision. HAM starts a fresh worker. In a single-order run the director permits up to four losses.

## Read the job files

The [shell check](../qnx/inspect-queue.sh) uses the reference label queue in a development guest. It pauses the service after the first write, reads the files, requests a restart and inspects the spool again after the retry. It checks the number of files and reads the two unsigned integers in each file with `od`. The queue removes its own files when the session finishes.

```sh
scp -O qnx/inspect-queue.sh lab:/tmp/
ssh lab 'sh /tmp/inspect-queue.sh'
```

In the [transcript](../evidence/spool.txt), look for filenames ending in `000000.job` and `000001.job`. Both contain order 481 and payload 1. In the keyed run the first file stays in place and there is no second file. The PID in each filename belongs to the observer, which stays up across the service restart.

## Count the queue from outside

The [outside count](../qnx/count-queue.sh) checks the label queue without trusting any Double Take process. It runs
orders 481, 482 and 481 again under the one-entry cache and under full key history, with the first reply lost after the
job was written. `DT_KEEP_QUEUE=1` leaves the job files in place when the run ends. After every Double Take process has
exited, the script drains the spool as a print consumer would: it decodes each file with `od`, prints it as a label,
deletes it and counts the labels per order.

```sh
scp -O build/dt qnx/count-queue.sh lab:/tmp/
ssh lab 'sh /tmp/count-queue.sh'
```

In the [transcript](../evidence/outside-count.txt) both policies give the client ESRCH, OK and OK. The consumer printed
481 twice after the one-entry cache and once after full history. `python -m doubletake compare --plan
examples/interleaved-labels.json` runs the same plan on the host, and CI publishes that pair on every push.

## Integrate a test build

The [queue API](../qnx/queue.h) connects a C service to the harness. [The example](../examples/label_queue.c) uses only POSIX calls. The service worker writes a file. A separate observer opens the files and counts accepted jobs by ID. Both use a session number supplied by the director. HAM starts the replacement with the same observer. The replacement rebuilds its view from the job files.

1. Copy `examples/label_queue.c` to your test directory. Implement `queue_submit` in the worker, `queue_count` in the observer and `queue_close` for cleanup. Keep the queue separate from production data. Supply a fresh queue for each session. Return 0 for acceptance or a matching retry and -1 for a payload conflict. Make storage errors terminate the test.
2. Keep the observer independent of the worker's return code. For example, count job records in a disposable spool directory. Only the worker should decide whether a retry creates a job. The observer needs a count for each ID. The runner permits one writer at a time.
3. Build with `make -B -C qnx SERVICE=/absolute/path/to/queue.c`. The director and browser need no edits. Install `build/dt` on the guest. Choose **Label queue** and run **Label conflict**. Inspect the records for 971 and 455. A correct candidate accepts one job per ID and rejects the changed payload.
4. Save your regression plan. Run `python -m doubletake compare --host lab --plan examples/labels.json` in CI. For a different workflow replace the plan path. Keep the baseline intentionally weaker to establish that the experiment can expose the error.
5. For a device-side adapter, the alternative interface is `make -B -C qnx ADAPTERS=/absolute/path/to/adapters.c`. See [the dispenser](../qnx/adapters.c). The device process owns the counter. The separate `concurrent` probe queues two direct device requests while that process is parked. It bypasses the service.

The [checkpoint library](../qnx/dt.h) can also instrument a disposable request handler. The [reference service](../qnx/fixtures.c) registers its channel, calls `dt_checkpoint` around the effect and replies to the original client. The director reads the sender TID from the kernel's message metadata. Keep both calls on the thread doing the work and keep each request on that worker until it replies. The [threaded test](../evidence/threaded.txt) shows TID 1 waiting in JOIN and TID 2 blocked in REPLY before and after the service restart. Build this variant with `make -C qnx ../build/dt-threaded`. The runner dispatches one service request at a time. The two boundaries exercise whole operations.

## Inspect the kernel trace

Run this in an otherwise idle development guest with the instrumented kernel. The logger runs for two seconds.

```sh
tracelogger -n 0 -s 2 -F 2 -f /dev/shmem/dt.kev &
t=$!
sleep 1
/tmp/dt duck blind after
wait "$t"
```

On the SDP host, run `scp -O lab:/dev/shmem/dt.kev .` and `traceprinter -f dt.kev > dt.trace`. Look for `USREVENT` with event 481 and the service PIDs from the target output. The [checkpoint client](../qnx/dt.c) inserts a [QNX user event](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.sat/topic/events_User_class.html) at each boundary. The first field is the command ID. The second is 2 before or 3 after. Keep full kernel traces private.

## Exercise the observer

Build the [faulty adapter](../tests/faulty.c) as a separate binary so it cannot replace the reference build.

```sh
cd qnx
qcc -Vgcc_ntox86_64 -Wall -Wextra -Werror -I. main.c fixtures.c control.c ../tests/faulty.c ../examples/label_queue.c ../build/libdt.a -lham -o ../build/faulty
scp -O ../build/faulty lab:/tmp/
ssh lab 'chmod +x /tmp/faulty; /tmp/faulty duck blind none; /tmp/faulty print blind none'
```

Compare the two traces with [the observer test](../tests/test_evidence.py). A missing effect and contradictory evidence require different responses.
