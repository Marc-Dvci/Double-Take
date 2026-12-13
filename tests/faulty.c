/* Negative control. A device that loses every increment acknowledges
 * an operation with zero observable effects. A second mode retracts a
 * recorded increment between two consecutive queries. */
#include "dt.h"

int dt_dispenser(message m, int keyed) {
    (void)m;
    (void)keyed;
    return 0;
}

int dt_spooler(message m, int keyed) {
    static int queries;
    (void)keyed;
    if (m.op == COUNT && ++queries == 3) {
        return 1;
    }
    return 0;
}
