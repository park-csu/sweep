// SPDX-License-Identifier: GPL-2.0-or-later
// Local ASDF / JKL; travel sleep. The four-key test runs only while awake;
// the nRF52840 stays in SYSTEM OFF between wake attempts.
#define DT_DRV_COMPAT zmk_kscan_sweep_power

#include <errno.h>
#include <string.h>
#include <hal/nrf_power.h>
#include <zephyr/device.h>
#include <zephyr/devicetree.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/kscan.h>
#include <zephyr/init.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/pm/device.h>
#include <zephyr/settings/settings.h>
#include <zephyr/sys/poweroff.h>
#include <zmk/pm.h>

#include "sweep_chord.h"
#include "sweep_wake.h"

LOG_MODULE_REGISTER(sweep_power, CONFIG_ZMK_LOG_LEVEL);

#define MATRIX DT_INST_PHANDLE(0, kscan)
#define ROW_COUNT DT_PROP_LEN(MATRIX, row_gpios)
#define COL_COUNT DT_PROP_LEN(MATRIX, col_gpios)
#define CHORD_MASK (BIT(5) | BIT(6) | BIT(7) | BIT(8))
#define WAKE_ROW 1
#define LOCK_SETTING "sweep_power/locked"

BUILD_ASSERT(DT_NUM_INST_STATUS_OKAY(DT_DRV_COMPAT) == 1);
BUILD_ASSERT(ROW_COUNT == 4 && COL_COUNT == 5, "This feature is for the Sweeq matrix");
BUILD_ASSERT(CONFIG_APPLICATION_INIT_PRIORITY > 1 && CONFIG_ZMK_BLE_INIT_PRIORITY > 1);
BUILD_ASSERT(CONFIG_ZMK_USB_INIT_PRIORITY > 1);

#define GPIO_SPEC(node, prop, idx) GPIO_DT_SPEC_GET_BY_IDX(node, prop, idx),
static const struct gpio_dt_spec rows[] = {DT_FOREACH_PROP_ELEM(MATRIX, row_gpios, GPIO_SPEC)};
static const struct gpio_dt_spec cols[] = {DT_FOREACH_PROP_ELEM(MATRIX, col_gpios, GPIO_SPEC)};

static uint8_t travel_locked;
static bool settings_ready;

static bool usb_powered(void) { return nrf_power_usbregstatus_vbusdet_get(NRF_POWER); }

static int lock_set(const char *name, size_t len, settings_read_cb read_cb, void *arg) {
    if (strcmp(name, "locked") != 0) {
        return -ENOENT;
    }
    // Corrupt lock data fails closed; USB power is the recovery bypass.
    travel_locked = 1;
    if (len != sizeof(travel_locked)) {
        return -EINVAL;
    }
    uint8_t value;
    int ret = read_cb(arg, &value, sizeof(value));
    if (ret != sizeof(value) || value > 1) {
        return ret < 0 ? ret : -EINVAL;
    }
    travel_locked = value;
    return 0;
}

SETTINGS_STATIC_HANDLER_DEFINE(sweep_power, "sweep_power", NULL, lock_set, NULL, NULL);

static int save_lock(uint8_t value) {
    int ret = settings_save_one(LOCK_SETTING, &value, sizeof(value));
    if (ret == 0) {
        travel_locked = value;
    }
    return ret;
}

static int matrix_disconnect(void) {
    for (int r = 0; r < ROW_COUNT; r++) {
        int ret = gpio_pin_interrupt_configure_dt(&rows[r], GPIO_INT_DISABLE);
        if (ret < 0) {
            return ret;
        }
        ret = gpio_pin_configure_dt(&rows[r], GPIO_DISCONNECTED);
        if (ret < 0) {
            return ret;
        }
    }
    for (int c = 0; c < COL_COUNT; c++) {
        int ret = gpio_pin_configure_dt(&cols[c], GPIO_DISCONNECTED);
        if (ret < 0) {
            return ret;
        }
    }
    return 0;
}

static int matrix_prepare(void) {
    for (int r = 0; r < ROW_COUNT; r++) {
        if (!gpio_is_ready_dt(&rows[r])) {
            return -ENODEV;
        }
        int ret = gpio_pin_interrupt_configure_dt(&rows[r], GPIO_INT_DISABLE);
        if (ret < 0) {
            return ret;
        }
        ret = gpio_pin_configure_dt(&rows[r], GPIO_INPUT);
        if (ret < 0) {
            return ret;
        }
    }
    for (int c = 0; c < COL_COUNT; c++) {
        if (!gpio_is_ready_dt(&cols[c])) {
            return -ENODEV;
        }
        int ret = gpio_pin_configure_dt(&cols[c], GPIO_OUTPUT_INACTIVE);
        if (ret < 0) {
            return ret;
        }
    }
    return 0;
}

static int matrix_read(uint32_t *pressed) {
    *pressed = 0;
    for (int c = 0; c < COL_COUNT; c++) {
        int ret = gpio_pin_set_dt(&cols[c], 1);
        if (ret < 0) {
            return ret;
        }
        k_busy_wait(5);
        for (int r = 0; r < ROW_COUNT; r++) {
            ret = gpio_pin_get_dt(&rows[r]);
            if (ret < 0) {
                gpio_pin_set_dt(&cols[c], 0);
                return ret;
            }
            if (ret) {
                *pressed |= BIT(r * COL_COUNT + c);
            }
        }
        ret = gpio_pin_set_dt(&cols[c], 0);
        if (ret < 0) {
            return ret;
        }
    }
    return 0;
}

// Runs before Bluetooth, USB and ZMK's matrix callbacks are initialized.
static int rejected_wake_poweroff(void) {
    int ret = zmk_pm_suspend_devices();
    if (ret < 0) {
        zmk_pm_resume_devices();
        return ret;
    }
    ret = matrix_disconnect();
    if (ret < 0) {
        goto restore;
    }
    ret = gpio_pin_configure_dt(&rows[WAKE_ROW], GPIO_INPUT);
    if (ret < 0) {
        goto restore;
    }
    // Drive every chord column: any one of the four home-row keys may
    // initiate validation, just as when entering travel sleep normally.
    for (int c = 0; c < COL_COUNT; c++) {
        if (CHORD_MASK & BIT(WAKE_ROW * COL_COUNT + c)) {
            ret = gpio_pin_configure_dt(&cols[c], GPIO_OUTPUT_ACTIVE);
            if (ret < 0) {
                goto restore;
            }
        }
    }
    k_busy_wait(5);
    int pressed = gpio_pin_get_dt(&rows[WAKE_ROW]);
    if (pressed < 0) {
        ret = pressed;
        goto restore;
    }
    // A bag-held chord key must not cause an endless reboot loop. The row
    // stays active until ALL held chord keys release; that release-only
    // boot re-arms all four keys for the next press.
    ret = gpio_pin_interrupt_configure_dt(
        &rows[WAKE_ROW], pressed ? GPIO_INT_LEVEL_INACTIVE : GPIO_INT_LEVEL_ACTIVE);
    if (ret < 0) {
        goto restore;
    }
    sys_poweroff();

restore:
    // A GPIO failure must not let normal startup inherit suspended devices
    // or partially driven matrix pins.
    matrix_disconnect();
    zmk_pm_resume_devices();
    LOG_ERR("Cannot re-arm travel wake (%d); recovering normal startup", ret);
    return ret;
}

static int wake_guard_init(void) {
    int ret = settings_subsys_init();
    if (ret < 0) {
        return ret;
    }
    ret = settings_load_subtree("sweep_power");
    if (ret < 0 && !travel_locked) {
        return ret;
    }
    settings_ready = true;
    if (!travel_locked) {
        return 0;
    }
    if (usb_powered()) {
        return save_lock(0);
    }
    ret = matrix_prepare();
    if (ret < 0) {
        return ret;
    }
    struct sweep_wake guard = {0};
    for (;;) {
        // USB + reset (or reflashing) always remains a recovery route.
        if (usb_powered()) {
            matrix_disconnect();
            return save_lock(0);
        }
        uint32_t pressed;
        ret = matrix_read(&pressed);
        if (ret < 0) {
            break;
        }
        // sweep_wake_update debounces these raw samples before evaluating
        // the one-second hold; normal kscan debounce is not running yet.
        enum sweep_wake_result result =
            sweep_wake_update(&guard, pressed, CHORD_MASK, k_uptime_get());
        if (result == SWEEP_WAKE_ACCEPT) {
            ret = save_lock(0);
            if (ret == 0) {
                return matrix_disconnect();
            }
            break;
        }
        if (result == SWEEP_WAKE_REJECT) {
            break;
        }
        k_msleep(10);
    }
    return rejected_wake_poweroff();
}

// GPIO/flash drivers have completed POST_KERNEL initialization, but no BLE,
// USB, keyboard callbacks or battery-reporting timers have started yet.
SYS_INIT(wake_guard_init, APPLICATION, 1);

struct power_data {
    kscan_callback_t callback;
    struct sweep_chord chord;
    uint32_t pressed;
    bool enabled;
    bool pending_sleep;
    struct k_work_delayable hold_work;
    struct k_work_delayable sleep_work;
};

static const struct device *const power_dev = DEVICE_DT_INST_GET(0);
static const struct device *const matrix_dev = DEVICE_DT_GET(MATRIX);

static void update_sleep_chord(struct power_data *data) {
    if (data->pending_sleep && data->pressed) {
        data->pending_sleep = false;
        k_work_cancel_delayable(&data->sleep_work);
    }
    int64_t now = k_uptime_get();
    if (sweep_chord_update(&data->chord, data->pressed, CHORD_MASK, now)) {
        data->pending_sleep = true;
        // Let local/split release events reach the HID endpoint first.
        k_work_reschedule(&data->sleep_work, K_MSEC(150));
    }
    if (data->chord.timing && !data->chord.qualified) {
        int64_t remaining = SWEEP_CHORD_HOLD_MS - (now - data->chord.started_ms);
        k_work_reschedule(&data->hold_work, K_MSEC(MAX(remaining, 1)));
    } else {
        k_work_cancel_delayable(&data->hold_work);
    }
}

static void hold_work_handler(struct k_work *work) {
    struct power_data *data = CONTAINER_OF(k_work_delayable_from_work(work),
                                         struct power_data, hold_work);
    if (data->enabled) {
        update_sleep_chord(data);
    }
}

static void sleep_work_handler(struct k_work *work) {
    struct power_data *data = CONTAINER_OF(k_work_delayable_from_work(work),
                                         struct power_data, sleep_work);
    if (!data->enabled || !data->pending_sleep || data->pressed) {
        return;
    }
    data->pending_sleep = false;
    // Match normal ZMK inactivity sleep: USB power keeps the device awake.
    if (usb_powered() || !settings_ready) {
        return;
    }
    int ret = save_lock(1);
    if (ret < 0) {
        LOG_ERR("Not sleeping: cannot persist travel lock (%d)", ret);
        return;
    }
    ret = zmk_pm_soft_off();
    LOG_ERR("Travel power-off failed (%d)", ret);
    save_lock(0);
}

static void inner_callback(const struct device *dev, uint32_t row, uint32_t col, bool pressed) {
    struct power_data *data = power_dev->data;
    if (row >= ROW_COUNT || col >= COL_COUNT) {
        return;
    }
    uint32_t bit = BIT(row * COL_COUNT + col);
    if (pressed) {
        data->pressed |= bit;
    } else {
        data->pressed &= ~bit;
    }
    if (data->enabled) {
        // Child matrix events already use the configured press/release
        // debounce. Only the early-boot wake guard needs its own filter.
        update_sleep_chord(data);
        if (data->callback) {
            data->callback(power_dev, row, col, pressed);
        }
    }
}

static int power_configure(const struct device *dev, kscan_callback_t callback) {
    struct power_data *data = dev->data;
    if (!callback) {
        return -EINVAL;
    }
    data->callback = callback;
    return kscan_config(matrix_dev, inner_callback);
}

static int power_enable(const struct device *dev) {
    struct power_data *data = dev->data;
    if (data->enabled) {
        return 0;
    }
    int ret = kscan_config(matrix_dev, inner_callback);
    if (ret < 0) {
        return ret;
    }
    pm_device_wakeup_enable(matrix_dev, true);
    ret = pm_device_action_run(matrix_dev, PM_DEVICE_ACTION_RESUME);
    if (ret < 0 && ret != -EALREADY) {
        return ret;
    }
    ret = kscan_enable_callback(matrix_dev);
    if (ret < 0) {
        return ret;
    }
    // ZMK resumes a scanner before installing its consumer callback.
    // Defer forwarding until the subsequent configure + enable calls.
    if (!data->callback) {
        return 0;
    }
    data->enabled = true;
    // Preserve keys already down during initialization without duplicating
    // events from the initial child scan.
    if (data->callback) {
        for (int r = 0; r < ROW_COUNT; r++) {
            for (int c = 0; c < COL_COUNT; c++) {
                if (data->pressed & BIT(r * COL_COUNT + c)) {
                    data->callback(dev, r, c, true);
                }
            }
        }
    }
    update_sleep_chord(data);
    return 0;
}

static int power_disable(const struct device *dev) {
    struct power_data *data = dev->data;
    data->enabled = false;
    data->pending_sleep = false;
    sweep_chord_reset(&data->chord);
    k_work_cancel_delayable(&data->hold_work);
    k_work_cancel_delayable(&data->sleep_work);
    kscan_disable_callback(matrix_dev);
    if (!pm_device_wakeup_is_enabled(dev)) {
        pm_device_wakeup_enable(matrix_dev, false);
    }
    int ret = pm_device_action_run(matrix_dev, PM_DEVICE_ACTION_SUSPEND);
    return ret == -EALREADY ? 0 : ret;
}

static int power_pm_action(const struct device *dev, enum pm_device_action action) {
    switch (action) {
    case PM_DEVICE_ACTION_SUSPEND:
        return power_disable(dev);
    case PM_DEVICE_ACTION_RESUME:
        return power_enable(dev);
    default:
        return -ENOTSUP;
    }
}

static int power_init(const struct device *dev) {
    struct power_data *data = dev->data;
    if (!device_is_ready(matrix_dev)) {
        return -ENODEV;
    }
    k_work_init_delayable(&data->hold_work, hold_work_handler);
    k_work_init_delayable(&data->sleep_work, sleep_work_handler);
    pm_device_init_suspended(dev);
    return 0;
}

static const struct kscan_driver_api power_api = {
    .config = power_configure,
    .enable_callback = power_enable,
    .disable_callback = power_disable,
};
static struct power_data power_data;
PM_DEVICE_DT_INST_DEFINE(0, power_pm_action);
DEVICE_DT_INST_DEFINE(0, power_init, PM_DEVICE_DT_INST_GET(0), &power_data, NULL,
                      POST_KERNEL, 91, &power_api);
