/* Proof-only translation unit. glibc expands isfinite into a GCC builtin
 * without a body in CBMC 6.11. All arguments in chassis.c are doubles.
 * The two bounds reject both infinities. Ordered comparisons reject NaN.
 * Keep the same definition on every proof host. Native tests use libc.
 */
#include <float.h>
#include <math.h>
#include <stdbool.h>

static bool finite_double(double x) {
    return -DBL_MAX <= x && x <= DBL_MAX;
}

#undef isfinite
#define isfinite(x) finite_double((x))
#include "../reference/chassis.c"
