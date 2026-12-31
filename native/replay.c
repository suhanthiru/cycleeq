#include "chassis.h"
#include "gate.h"
#include <inttypes.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

/* The base calibration in reference/calibration.json. Synthetic samples
   carry fixed positive demand to make an unexpected enable observable. */
static CCConfig config(uint32_t window) {
    const CCConfig c = {
        0.01, 0.327, 1.6, 1.26, 1.54, 2.0, 1250.0, 9500.0,
        0.095, 2800.0, 7000.0, 0.0, 0.0, 0.68, 0.0025, 0.035, window
    };
    return c;
}

int main(void) {
    CCController ref;
    Gate gate;
    uint32_t window, variant, length;
    int n;
    while ((n = scanf("%" SCNu32 " %" SCNu32 " %" SCNu32,
                      &window, &variant, &length)) != EOF) {
        if (n != 3 || window < 1u || window > 100u ||
            variant >= END_VARIANTS || length > 1000000u) return 2;
        memset(&gate, 0, sizeof(gate));
        CCConfig c = config(window);
        if (!cc_init(&ref, &c, CC_PASSTHROUGH)) return 3;
        for (uint32_t i=0; i<length; ++i) {
            uint32_t seq, capture, missing;
            if (scanf("%" SCNu32 " %" SCNu32 " %" SCNu32,
                      &seq, &capture, &missing) != 3) return 4;
            const uint32_t now = i+4u;
            if (capture > now || now-capture > 3u || missing > 1u) return 5;
            CCFrame f = {0};
            f.sequence = seq;
            f.captured_s = (double)capture * 0.01;
            f.wheel_valid_mask = missing ? 0 : CC_ALL_WHEELS;
            f.demand_nm = 2500;
            f.vx_mps = 6;
            for (int w=0; w<CC_WHEELS; ++w) f.wheel_radps[w] = 6.0/c.radius_m;
            CCOutput out;
            cc_step(&ref, &f, (double)now * 0.01, &out);
            for (int w=0; w<CC_WHEELS; ++w) {
                if (!isfinite(out.torque_nm[w]) ||
                    (out.health == CC_ACTIVE ? out.torque_nm[w] <= 0 : out.torque_nm[w] != 0))
                    return 6;
            }
            Observation right = gate_step(&gate, seq, capture, missing != 0, window, (Variant)variant);
            printf("%" PRIu32 " %" PRIu32 " %" PRIu32 " %" PRIu32 "\n",
                   out.health, out.reject_flags, right.health, right.flags);
        }
    }
    return ferror(stdin) || ferror(stdout);
}
