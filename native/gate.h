#ifndef CYCLEEQ_GATE_H
#define CYCLEEQ_GATE_H
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint64_t low, high;
    uint32_t seq, capture;
    bool seen, failed;
} Gate;

typedef struct {
    uint32_t health, flags;
} Observation;

typedef enum {
    BASE, EARLY, LATE, WARM_RESET, HOLD, REBASE, UNSIGNED_ORDER, DUPLICATE,
    HALF_RANGE, EQUAL_TIME, MASK_ORDER, END_VARIANTS
} Variant;

/* Inputs have passed upstream timing and range checks. Window in [1,100]. */
Observation gate_step(Gate *g, uint32_t seq, uint32_t capture,
                      bool missing, uint32_t window, Variant variant);
#endif
