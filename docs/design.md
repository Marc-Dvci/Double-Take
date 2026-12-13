# Double Take

A maintainer changing the reconnect loop in a QNX 8.0 device client needs to know whether a successful retry can dispense a second item. Compare client results with an independent record of effects. Run the same command against a label spooler as a second check.

1. Park a service worker with a synchronous message to the director. Inspect the blocked client and worker on the target.
2. Interrupt the service on either side of the effect. Let HAM restart it. Capture the client error and the device history separately.
3. Group runs by the fields visible to the client at failure. Show the first difference in effects. Replay a shorter failing schedule and repeat with a stable request key.
4. Score the same cases in both fixtures against [the contract](../tests/contracts.csv). Missing evidence invalidates a run. Show both histories in the browser.

A retry can complete twice. Stopping leaves either a missing item or an item without confirmation. A key works when the device can remember the result across a service restart. The test boundary is a service crash with the device still running.
