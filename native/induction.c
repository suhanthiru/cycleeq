/* CBMC proof harness. Compile this only with the bounded model checker.
 * Timestamps are uint32 ticks embedded exactly in binary64. Both "now"
 * and "capture" refer to the same tick, so the upstream age check succeeds.
 * The nondeterministic missing bit models sensor validity at this boundary.
 */
#include "chassis.h"
#include "gate.h"
#include <assert.h>

#ifndef CYCLE_VARIANT
#define CYCLE_VARIANT BASE
#endif

static uint32_t any_word(void) {
    uint32_t w;
    __CPROVER_havoc_object(&w);
    return w;
}

static uint64_t any_long(void) {
    uint64_t w;
    __CPROVER_havoc_object(&w);
    return w;
}

static bool any_bit(void) {
    return (any_word() & 1u) != 0;
}

/* The only reachable call is tan(0) in the zero-steer fixture.
   Check this precondition rather than assuming it. */
double tan(double angle) {
    assert(angle == 0.0);
    return 0.0;
}

static uint64_t ones(uint32_t n) {
    return n >= 64u ? UINT64_MAX : ((UINT64_C(1) << n) - UINT64_C(1));
}

static uint64_t upper(uint32_t n) {
    return n <= 64u ? 0 : ones(n-64u);
}

static void related(const Gate *g, const CCController *c, uint32_t window) {
    const uint32_t n = c->healthy_frames;
    assert(n <= window);
    assert((g->low & ones(window)) == ones(n));
    assert((g->high & upper(window)) == upper(n));
    assert(g->seen == (c->has_sample != 0));
    assert(g->seq == c->last_sequence);
    assert((double)g->capture == c->last_sample_s);
    assert(c->health == (n == window ? CC_ACTIVE : g->failed ? CC_DEGRADED : CC_WAITING));
}

int main(void) {
    uint32_t window = any_word();
    __CPROVER_assume(1u <= window && window <= 100u);
    const CCConfig config = {
        0.01, 0.327, 1.6, 1.26, 1.54, 2.0, 1250.0, 9500.0,
        0.095, 2800.0, 7000.0, 0.0, 0.0, 0.68, 0.0025, 0.035, window
    };
    CCController c;
    Gate g = {0};
    const bool valid = cc_init(&c,&config,CC_PASSTHROUGH);
    assert(valid);
    related(&g, &c, window);

    /* Arbitrary pair in the simulation relation. High bits outside the
       selected window are unconstrained, even on the first induction step. */
    const uint32_t n = any_word();
    __CPROVER_assume(n <= window);
    g.failed = any_bit();
    g.seen = any_bit();
    g.seq = any_word();
    g.capture = any_word();
    g.low = ones(n) | (any_long() & ~ones(window));
    g.high = upper(n) | (any_long() & ~upper(window));
    c.health = n == window ? CC_ACTIVE : g.failed ? CC_DEGRADED : CC_WAITING;
    c.healthy_frames = n;
    c.has_sample = g.seen;
    c.last_sequence = g.seq;
    c.last_sample_s = (double)g.capture;
    related(&g, &c, window);

    CCFrame frame = {0};
    const uint32_t capture = any_word();
    const bool missing = any_bit();
    frame.captured_s = (double)capture;
    frame.sequence = any_word();
    frame.wheel_valid_mask = missing ? 0 : CC_ALL_WHEELS;
    CCOutput x;
    cc_step(&c,&frame,frame.captured_s,&x);
    Observation y = gate_step(&g,frame.sequence,capture,missing,window,CYCLE_VARIANT);
    assert(x.health == y.health);
    assert(x.reject_flags == y.flags);
    /* The rest of the controller stays at the zero-demand fixed point.
       Thus the chosen padding of the projected state is closed under a step. */
    assert(c.last_demand_direction == 0);
    for (unsigned i=0; i<CC_WHEELS; ++i) {
        assert(c.prior_torque_nm[i] == 0.0);
        assert(c.integral[i] == 0.0);
        assert(x.torque_nm[i] == 0.0);
    }
    related(&g, &c, window);
    return 0;
}
