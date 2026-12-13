# Test a QNX service restart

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

Read one command at a time. Wait for the next numbered stop before writing. The device accepts the current number followed by `step` or `crash`. A stale number fails. Each gate allows 45 seconds. The worker exits itself on a crash decision. HAM starts a fresh worker. The director permits up to four losses per order.

## Integrate a test build

There are two integration points. For a device test, use the [adapter interface](../qnx/dt.h). For an existing request handler, use [the reference service and client](../qnx/fixtures.c) as the transport contract. Both integrations need a test build.

1. Copy [adapters.c](../qnx/adapters.c) to a separate file. Replace the relevant adapter with a call to a disposable device fixture. The device process survives a service restart. Give each trial an empty device. Keep observed effects separate from the client's acknowledgement.
2. Handle `APPLY` with the supplied command ID and payload. `COUNT` must read a device-side record without changing it. `QUIT` closes the fixture. The keyed variant rejects reuse of an ID with a different payload by returning -1. Return the observed count otherwise.
3. Build with `make -B -C qnx ADAPTERS=/absolute/path/to/adapters.c`. Install the resulting binary in the test guest. Choose `--fixture duck` for the dispenser interface or `--fixture print` for the spooler. The illustrations refer to these two roles.
4. To exercise your own service logic, keep its registration with the director and the direct client connection in `fixtures.c`. Link `libdt.a`. Call `dt_checkpoint(director, BEFORE, m.id)` just before the device operation and `dt_checkpoint(director, AFTER, m.id)` after it returns, before replying. Adapt the client retry decision in `client()`. Preserve the command ID across reconnects. A worker under test must be allowed to exit at either checkpoint.
5. Check `none`, `before`, `after`, then `after+after`. The `concurrent` probe sends two requests directly to the device while it is parked. It tests queue admission and duplicate handling. It bypasses the service.

The reference director handles one order, one client and one single-threaded service. It inspects TID 1. Additional workers or commands require adapting the message protocol, parser and observer. A device that loses its own command record can still repeat an effect. Use independent reconciliation for that case.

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
qcc -Vgcc_ntox86_64 -Wall -Wextra -Werror -I. main.c fixtures.c control.c ../tests/faulty.c ../build/libdt.a -lham -o ../build/faulty
scp -O ../build/faulty lab:/tmp/
ssh lab 'chmod +x /tmp/faulty; /tmp/faulty duck blind none; /tmp/faulty print blind none'
```

Compare the two traces with [the observer test](../tests/test_evidence.py). A missing effect and contradictory evidence require different responses.
