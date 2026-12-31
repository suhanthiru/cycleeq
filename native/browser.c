/* A resettable, allocation-free C interface for the offline trace player. */
#include "fixture.h"
#include "gate.h"
#include <string.h>

static CCController reference;
static Gate rewrite;
static uint32_t tick, window;
static Variant variant;

int begin_trace(uint32_t n, uint32_t kind) {
    window = 0;
    if (n == 0 || n > 100 || kind >= END_VARIANTS) return 0;
    const CCConfig cfg = config(n);
    if (!cc_init(&reference, &cfg, CC_PASSTHROUGH)) return 0;
    memset(&rewrite, 0, sizeof(rewrite));
    tick = 0;
    window = n;
    variant = (Variant)kind;
    return 1;
}

/* Pack four small unsigned fields in one word. Return -1 on invalid input. */
int run_sample(uint32_t seq, uint32_t capture, uint32_t missing) {
    uint32_t now = tick + 4u;
    if (!window || tick >= 1000000u || capture > now ||
        now - capture > 3u || missing > 1u) return -1;
    CCFrame f = fixture_sample(&reference.calibration, seq, capture, missing != 0);
    CCOutput left;
    cc_step(&reference, &f, (double)now * 0.01, &left);
    Observation right = gate_step(&rewrite, seq, capture, missing != 0, window, variant);
    ++tick;
    return (int)(left.health | (left.reject_flags << 8) |
                (right.health << 16) | (right.flags << 24));
}

uint32_t streak(void) { return reference.healthy_frames; }
uint64_t low_bits(void) { return rewrite.low; }
uint64_t high_bits(void) { return rewrite.high; }
