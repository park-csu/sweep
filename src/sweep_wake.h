#ifndef SWEEP_WAKE_H
#define SWEEP_WAKE_H

#include <stdbool.h>
#include <stdint.h>

#include "sweep_chord.h"

#define SWEEP_WAKE_ASSEMBLE_MS 1000
#define SWEEP_WAKE_DEBOUNCE_MS 30
#define SWEEP_WAKE_RELEASE_MS 30
#define SWEEP_WAKE_ATTEMPT_MS 10000

enum sweep_wake_result {
    SWEEP_WAKE_WAIT,
    SWEEP_WAKE_ACCEPT,
    SWEEP_WAKE_REJECT
};

struct sweep_wake {
    bool started;
    bool sample_started;
    bool stable_valid;
    bool holding;
    bool qualified;
    bool releasing;
    int64_t started_ms;
    int64_t sample_started_ms;
    int64_t hold_started_ms;
    int64_t release_started_ms;
    uint32_t candidate;
    uint32_t stable;
    enum sweep_wake_result result;
};

static inline enum sweep_wake_result
sweep_wake_update(struct sweep_wake *state, uint32_t pressed,
                  uint32_t required, int64_t now_ms)
{
    if (state->result != SWEEP_WAKE_WAIT) {
        return state->result;
    }

    if (!state->started) {
        state->started = true;
        state->started_ms = now_ms;
    }

    // The attempt deadline uses real time even while contacts are bouncing.
    if (required == 0 ||
        now_ms - state->started_ms >= SWEEP_WAKE_ATTEMPT_MS) {
        state->result = SWEEP_WAKE_REJECT;
        return state->result;
    }

    // This path reads raw GPIOs before the normal debounced scanner exists.
    // Require an unchanged whole-matrix sample for 30 ms. While unsettled,
    // do not qualify a hold or accept release based on the old stable mask.
    if (!state->sample_started || pressed != state->candidate) {
        state->sample_started = true;
        state->candidate = pressed;
        state->sample_started_ms = now_ms;
        return state->result;
    }
    if (now_ms - state->sample_started_ms < SWEEP_WAKE_DEBOUNCE_MS) {
        return state->result;
    }
    if (!state->stable_valid || pressed != state->stable) {
        state->stable_valid = true;
        state->stable = pressed;
        // Timestamp a confirmed transition at its first observed sample.
        // A release at 999 ms must not qualify just because its debounce
        // finishes after the one-second threshold.
        now_ms = state->sample_started_ms;
    }

    if ((pressed & ~required) != 0) {
        state->result = SWEEP_WAKE_REJECT;
        return state->result;
    }

    if (state->qualified) {
        if (pressed != 0) {
            if (state->releasing) {
                state->result = SWEEP_WAKE_REJECT;
            }
        } else if (!state->releasing) {
            state->releasing = true;
            state->release_started_ms = now_ms;
        } else if (now_ms - state->release_started_ms >= SWEEP_WAKE_RELEASE_MS) {
            state->result = SWEEP_WAKE_ACCEPT;
        }
        return state->result;
    }

    if (!state->holding) {
        if (pressed == 0 ||
            now_ms - state->started_ms > SWEEP_WAKE_ASSEMBLE_MS) {
            state->result = SWEEP_WAKE_REJECT;
            return state->result;
        }
        if (pressed != required) {
            return state->result;
        }
        state->holding = true;
        state->hold_started_ms = now_ms;
        return state->result;
    }

    if (now_ms - state->hold_started_ms >= SWEEP_CHORD_HOLD_MS) {
        state->qualified = true;
        if (pressed == 0) {
            state->releasing = true;
            state->release_started_ms = now_ms;
        }
    } else if (pressed != required) {
        state->result = SWEEP_WAKE_REJECT;
    }
    return state->result;
}

#endif
