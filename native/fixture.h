#ifndef CYCLEEQ_FIXTURE_H
#define CYCLEEQ_FIXTURE_H
#include "chassis.h"

/* Synthetic positive-demand fixture shared by native and browser replay.
   It fixes all inputs except sequence, capture tick and missing wheels. */
static CCConfig config(uint32_t window) {
    const CCConfig c = {
        0.01, 0.327, 1.6, 1.26, 1.54, 2.0, 1250.0, 9500.0,
        0.095, 2800.0, 7000.0, 0.0, 0.0, 0.68, 0.0025, 0.035, window
    };
    return c;
}

static CCFrame fixture_sample(const CCConfig *c, uint32_t seq, uint32_t capture, bool missing) {
    CCFrame f = {0};
    f.sequence = seq;
    f.captured_s = (double)capture * 0.01;
    f.wheel_valid_mask = missing ? 0 : CC_ALL_WHEELS;
    f.demand_nm = 2500;
    f.vx_mps = 6;
    for (int w=0; w<CC_WHEELS; ++w) f.wheel_radps[w] = 6.0/c->radius_m;
    return f;
}
#endif
