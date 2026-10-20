#ifndef SWEEP_CHORD_H
#define SWEEP_CHORD_H

#include <stdbool.h>
#include <stdint.h>

#define SWEEP_CHORD_HOLD_MS 1000

struct sweep_chord {
    bool timing;
    bool qualified;
    int64_t started_ms;
};

static inline void sweep_chord_reset(struct sweep_chord *state)
{
    state->timing = false;
    state->qualified = false;
    state->started_ms = 0;
}

static inline bool sweep_chord_update(struct sweep_chord *state,
                                      uint32_t pressed,
                                      uint32_t required,
                                      int64_t now_ms)
{
    if (required == 0 || (pressed & ~required) != 0) {
        sweep_chord_reset(state);
        return false;
    }

    if (state->timing && !state->qualified &&
        now_ms - state->started_ms >= SWEEP_CHORD_HOLD_MS) {
        state->qualified = true;
    }

    if (state->qualified) {
        if (pressed == 0) {
            sweep_chord_reset(state);
            return true;
        }
        return false;
    }

    if (pressed != required) {
        state->timing = false;
        state->started_ms = 0;
        return false;
    }

    if (!state->timing) {
        state->timing = true;
        state->started_ms = now_ms;
        return false;
    }

    return false;
}

#endif
