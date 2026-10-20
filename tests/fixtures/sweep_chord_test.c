#include <assert.h>
#include <stdint.h>

#include "sweep_chord.h"

int main(void)
{
    const uint32_t chord = 0x1e0;
    struct sweep_chord s = {0};
    assert(SWEEP_CHORD_HOLD_MS == 1000);

    /* One second qualifies, but sleep waits for all four to release. */
    assert(!sweep_chord_update(&s, chord, chord, 100));
    assert(s.timing && !s.qualified && s.started_ms == 100);
    assert(!sweep_chord_update(&s, chord, chord, 1099));
    assert(!s.qualified);
    assert(!sweep_chord_update(&s, chord, chord, 1100));
    assert(s.qualified);
    assert(!sweep_chord_update(&s, chord & ~0x20u, chord, 1101));
    assert(sweep_chord_update(&s, 0, chord, 1102));
    assert(!s.timing && !s.qualified);
    assert(!sweep_chord_update(&s, 0, chord, 1104));

    /* A delayed release event must distinguish 999 from 1000 ms. */
    assert(!sweep_chord_update(&s, chord, chord, 2000));
    assert(!sweep_chord_update(&s, 0, chord, 2999));
    assert(!s.timing && !s.qualified);
    assert(!sweep_chord_update(&s, chord, chord, 3000));
    assert(!sweep_chord_update(&s, chord & ~0x20u, chord, 3999));
    assert(!s.qualified);
    assert(!sweep_chord_update(&s, chord, chord, 4000));
    assert(s.timing && s.started_ms == 4000 && !s.qualified);

    /* Release exactly at the threshold: partial or complete. */
    sweep_chord_reset(&s);
    assert(!sweep_chord_update(&s, chord, chord, 5000));
    assert(!sweep_chord_update(&s, chord & ~0x20u, chord, 6000));
    assert(s.qualified);
    assert(sweep_chord_update(&s, 0, chord, 6001));
    assert(!sweep_chord_update(&s, chord, chord, 7000));
    assert(sweep_chord_update(&s, 0, chord, 8000));

    /* Every extra key cancels at the threshold, and during qualified release. */
    for (uint32_t key = 1; key < (1u << 20); key <<= 1) {
        if (key & chord) {
            continue;
        }
        s = (struct sweep_chord){0};
        assert(!sweep_chord_update(&s, chord, chord, 0));
        assert(!sweep_chord_update(&s, chord | key, chord, 1000));
        assert(!s.timing && !s.qualified);
        assert(!sweep_chord_update(&s, 0, chord, 1100));

        assert(!sweep_chord_update(&s, chord, chord, 2000));
        assert(!sweep_chord_update(&s, chord, chord, 3000));
        assert(s.qualified);
        assert(!sweep_chord_update(&s, chord & ~0x20u, chord, 3001));
        assert(!sweep_chord_update(&s, (chord & ~0x20u) | key, chord, 3002));
        assert(!s.timing && !s.qualified);
        assert(!sweep_chord_update(&s, 0, chord, 3003));
    }

    /* Every missing chord key prevents qualification; assembly restarts it. */
    for (uint32_t key = 0x20; key <= 0x100; key <<= 1) {
        s = (struct sweep_chord){0};
        assert(!sweep_chord_update(&s, chord & ~key, chord, 0));
        assert(!sweep_chord_update(&s, chord & ~key, chord, 2000));
        assert(!s.timing);
        assert(!sweep_chord_update(&s, chord, chord, 2100));
        assert(s.timing && s.started_ms == 2100);
        assert(!sweep_chord_update(&s, chord, chord, 3099));
        assert(!s.qualified);
        assert(sweep_chord_update(&s, 0, chord, 3100));
    }

    sweep_chord_reset(&s);
    assert(!s.timing && !s.qualified && s.started_ms == 0);
    assert(!sweep_chord_update(&s, 0, 0, 0));
    return 0;
}
