#include <assert.h>
#include <stdint.h>

#include "../../src/sweep_wake.h"

static const uint32_t chord = 0x1e0;

/* Sample raw GPIO masks; times are inclusive. Tests exercise the public
 * entry point used by firmware, including its debounce, not just the FSM. */
static void wait_for(struct sweep_wake *s, uint32_t raw, int64_t first, int64_t last)
{
    for (int64_t t = first; t <= last; t++) {
        assert(sweep_wake_update(s, raw, chord, t) == SWEEP_WAKE_WAIT);
    }
}

static void release_and_accept(struct sweep_wake *s, int64_t at)
{
    wait_for(s, 0, at, at + SWEEP_WAKE_DEBOUNCE_MS);
    assert(sweep_wake_update(s, 0, chord, at + SWEEP_WAKE_DEBOUNCE_MS + 1) ==
           SWEEP_WAKE_ACCEPT);
    /* Terminal results cannot be undone by more key events. */
    assert(sweep_wake_update(s, chord, chord, at + 100) == SWEEP_WAKE_ACCEPT);
}

int main(void)
{
    struct sweep_wake s = {0};
    assert(SWEEP_CHORD_HOLD_MS == 1000);
    assert(SWEEP_WAKE_DEBOUNCE_MS == 30);

    /* One second qualifies, but all four keys must then be released. */
    wait_for(&s, chord, 0, 999);
    assert(s.holding && !s.qualified);
    wait_for(&s, chord, 1000, 1200);
    assert(s.qualified);
    wait_for(&s, chord & ~0x20u, 1201, 1250);
    release_and_accept(&s, 1251);

    /* Release exactly at one second works without a timer-tick update. */
    s = (struct sweep_wake){0};
    wait_for(&s, chord, 0, 999);
    release_and_accept(&s, 1000);

    /* Debounce delay must NOT promote a 999 ms hold to a full second. */
    s = (struct sweep_wake){0};
    wait_for(&s, chord, 0, 998);
    wait_for(&s, 0, 999, 1028);
    assert(sweep_wake_update(&s, 0, chord, 1029) == SWEEP_WAKE_REJECT);
    assert(sweep_wake_update(&s, chord, chord, 2000) == SWEEP_WAKE_REJECT);

    /* Every chord key can initiate assembly, but no singleton unlocks. */
    for (uint32_t key = 0x20; key <= 0x100; key <<= 1) {
        s = (struct sweep_wake){0};
        wait_for(&s, key, 0, 1000);
        assert(sweep_wake_update(&s, key, chord, 1001) == SWEEP_WAKE_REJECT);
        s = (struct sweep_wake){0};
        wait_for(&s, key, 0, 499);
        wait_for(&s, chord, 500, 1499);
        release_and_accept(&s, 1500);
    }

    /* Assembly at the one-second bound is accepted even though the stable
     * full chord is confirmed 30 ms later. A genuinely late chord is not. */
    s = (struct sweep_wake){0};
    wait_for(&s, chord & ~0x20u, 0, 999);
    wait_for(&s, chord, 1000, 1999);
    release_and_accept(&s, 2000);
    s = (struct sweep_wake){0};
    wait_for(&s, chord & ~0x20u, 0, 1000);
    wait_for(&s, chord, 1001, 1030);
    assert(sweep_wake_update(&s, chord, chord, 1031) == SWEEP_WAKE_REJECT);

    /* Boot on release: a stable empty matrix re-arms sleep, not normal boot. */
    s = (struct sweep_wake){0};
    wait_for(&s, 0, 0, 29);
    assert(sweep_wake_update(&s, 0, chord, 30) == SWEEP_WAKE_REJECT);

    /* Initial contact bounce (including an empty scan) is tolerated. */
    s = (struct sweep_wake){0};
    wait_for(&s, 0, 0, 9);
    wait_for(&s, chord & ~0x20u, 10, 19);
    wait_for(&s, chord, 20, 29);
    wait_for(&s, chord & ~0x20u, 30, 39);
    wait_for(&s, chord, 40, 1039);
    release_and_accept(&s, 1040);

    /* The reported failure: one missed raw reading no longer rejects a hold.
     * Check each chord key and a completely empty transient scan. */
    for (uint32_t key = 0x20; key <= 0x200; key <<= 1) {
        uint32_t transient = key == 0x200 ? 0 : chord & ~key;
        s = (struct sweep_wake){0};
        wait_for(&s, chord, 0, 199);
        wait_for(&s, transient, 200, 209);
        wait_for(&s, chord, 210, 999);
        release_and_accept(&s, 1000);

        /* A real release lasting the full debounce window still rejects. */
        s = (struct sweep_wake){0};
        wait_for(&s, chord, 0, 199);
        wait_for(&s, transient, 200, 229);
        assert(sweep_wake_update(&s, transient, chord, 230) == SWEEP_WAKE_REJECT);
    }

    /* Every extra matrix key rejects, including at the qualification
     * boundary and after qualification. Transient noise is filtered. */
    for (uint32_t key = 1; key < (1u << 20); key <<= 1) {
        if (key & chord) {
            continue;
        }
        s = (struct sweep_wake){0};
        wait_for(&s, chord | key, 0, 29);
        assert(sweep_wake_update(&s, chord | key, chord, 30) == SWEEP_WAKE_REJECT);
        s = (struct sweep_wake){0};
        wait_for(&s, chord, 0, 999);
        wait_for(&s, chord | key, 1000, 1029);
        assert(sweep_wake_update(&s, chord | key, chord, 1030) == SWEEP_WAKE_REJECT);
        s = (struct sweep_wake){0};
        wait_for(&s, chord, 0, 1099);
        wait_for(&s, chord | key, 1100, 1129);
        assert(sweep_wake_update(&s, chord | key, chord, 1130) == SWEEP_WAKE_REJECT);
        s = (struct sweep_wake){0};
        wait_for(&s, chord, 0, 199);
        wait_for(&s, chord | key, 200, 209);
        wait_for(&s, chord, 210, 999);
        release_and_accept(&s, 1000);
    }

    /* Release bounce cannot type/unlock until the matrix is stably empty. */
    s = (struct sweep_wake){0};
    wait_for(&s, chord, 0, 1000);
    wait_for(&s, 0, 1001, 1010);
    wait_for(&s, chord & ~0x20u, 1011, 1020);
    release_and_accept(&s, 1021);

    /* A persistent re-press while settling must reject rather than accept
     * the old stable empty mask. */
    s = (struct sweep_wake){0};
    wait_for(&s, chord, 0, 1000);
    wait_for(&s, 0, 1001, 1031);
    wait_for(&s, chord, 1032, 1061);
    assert(sweep_wake_update(&s, chord, chord, 1062) == SWEEP_WAKE_REJECT);

    /* Short false full-chord pulses never start the one-second hold. */
    s = (struct sweep_wake){0};
    for (int64_t t = 0; t < 10000; t++) {
        assert(sweep_wake_update(&s, t % 20 < 10 ? chord : chord & ~0x20u,
                                 chord, t) == SWEEP_WAKE_WAIT);
        assert(!s.holding);
    }
    /* Noise must not reset/extend the hard deadline. */
    assert(sweep_wake_update(&s, chord, chord, 10000) == SWEEP_WAKE_REJECT);

    /* Even a qualified chord held indefinitely has a bounded attempt. */
    s = (struct sweep_wake){0};
    wait_for(&s, chord, 0, 9999);
    assert(sweep_wake_update(&s, chord, chord, 10000) == SWEEP_WAKE_REJECT);
    assert(sweep_wake_update(&s, 0, chord, 10001) == SWEEP_WAKE_REJECT);
    s = (struct sweep_wake){0};
    assert(sweep_wake_update(&s, 0, 0, 0) == SWEEP_WAKE_REJECT);

    /* Firmware polls every 10 ms, and timestamps need not start at zero. */
    s = (struct sweep_wake){0};
    const int64_t boot = 123456;
    for (int64_t t = 0; t < 1000; t += 10) {
        uint32_t raw = t == 200 ? chord & ~0x20u : chord;
        assert(sweep_wake_update(&s, raw, chord, boot + t) == SWEEP_WAKE_WAIT);
    }
    for (int64_t t = 1000; t <= 1030; t += 10) {
        assert(sweep_wake_update(&s, 0, chord, boot + t) == SWEEP_WAKE_WAIT);
    }
    assert(sweep_wake_update(&s, 0, chord, boot + 1040) == SWEEP_WAKE_ACCEPT);
    return 0;
}
