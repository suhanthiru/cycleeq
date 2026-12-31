#include "gate.h"
#include "chassis.h"

static bool full(const Gate *g, uint32_t n) {
    if (n == 0u) return true;
    const uint32_t index = n - 1u;
    const uint64_t word = index < 64u ? g->low : g->high;
    return ((word >> (index % 64u)) & 1u) != 0;
}

/* Only BASE is the proposed implementation. The other branches inject
   one fault each, so a distinguishing trace can be run through C as well. */
Observation gate_step(Gate *g, uint32_t seq, uint32_t capture,
                      bool missing, uint32_t window, Variant variant) {
    const uint32_t distance = seq - g->seq;
    const uint32_t half = UINT32_C(0x80000000);
    bool newer = distance != 0 && (distance & half) == 0;
    if (variant == UNSIGNED_ORDER) newer = seq > g->seq;
    if (variant == DUPLICATE) newer = (distance & half) == 0;
    if (variant == HALF_RANGE) newer = distance != 0 && distance <= half;
    const bool fresh = variant == EQUAL_TIME ? capture >= g->capture : capture > g->capture;
    const bool unordered = g->seen && !(newer && fresh);
    uint32_t flags = missing ? CC_MISSING : 0;
    if (unordered && !(variant == MASK_ORDER && missing)) flags |= CC_ORDER;
    if (!flags || variant == REBASE) {
        g->seen = true;
        g->seq = seq;
        g->capture = capture;
    }
    if (flags) {
        if (variant != HOLD) {
            g->high = 0;
            g->low = variant == WARM_RESET ? 1u : 0u;
        }
        g->failed = true;
        const Observation off = {CC_DEGRADED, flags};
        return off;
    }
    const bool was_full = full(g, window);
    g->high = (g->high << 1) | (g->low >> 63);
    g->low = (g->low << 1) | UINT64_C(1);
    const bool ready = variant == LATE ? was_full :
        full(g, window - (variant == EARLY ? 1u : 0u));
    const Observation result = {
        ready ? CC_ACTIVE : (g->failed ? CC_DEGRADED : CC_WAITING), 0
    };
    return result;
}
