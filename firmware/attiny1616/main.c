#ifndef F_CPU
#define F_CPU 10000000UL
#endif

#include <avr/interrupt.h>
#include <avr/io.h>
#include <avr/pgmspace.h>
#include <avr/sleep.h>
#include <stdint.h>
#include <util/delay.h>

#define PA1_MASK PIN1_bm
#define PA2_MASK PIN2_bm
#define PA3_MASK PIN3_bm
#define PA5_MASK PIN5_bm
#define PA6_MASK PIN6_bm
#define PA7_MASK PIN7_bm
#define PB5_MASK PIN5_bm
#define PC0_MASK PIN0_bm
#define PC1_MASK PIN1_bm

#define BUTTON_POLL_MS 10
#define BUTTON_DEBOUNCE_SAMPLES 3
#define SHORT_PULSE_MS 150
#define LONG_PRESS_MS 5000
#define POWER_GOOD_TIMEOUT_MS 1000
#define BOOT_SIGNAL_TIMEOUT_MS 15000
#define CLEAN_SHUTDOWN_TIMEOUT_MS 30000
#define FORCED_SHUTDOWN_TIMEOUT_MS 5000
#define APA102_BRIGHTNESS_NORMAL 8
#define APA102_BRIGHTNESS_ERROR 12

typedef enum {
    ERROR_NONE = 0,
    ERROR_PG_BOTH_TIMEOUT = 1,
    ERROR_PG_5V_TIMEOUT = 2,
    ERROR_PG_3V3_TIMEOUT = 3,
    ERROR_BOOT_PLTRST_TIMEOUT = 4,
    ERROR_BOOT_SLS_S3_TIMEOUT = 5,
    ERROR_SHUTDOWN_PLTRST_TIMEOUT = 6,
    ERROR_SHUTDOWN_SLS_S3_TIMEOUT = 7,
    ERROR_POWER_5V_LOST = 8,
    ERROR_POWER_3V3_LOST = 9,
    ERROR_POWER_BOTH_LOST = 10
} ErrorCode;

typedef struct {
    uint8_t red;
    uint8_t green;
    uint8_t blue;
} Rgb;

typedef struct {
    uint8_t stable_pressed;
    uint8_t candidate_pressed;
    uint8_t candidate_samples;
    uint8_t press_event;
} ButtonState;

static const Rgb error_colors[] PROGMEM = {
    {255, 0, 0},
    {255, 64, 0},
    {255, 255, 0},
    {255, 0, 255},
    {0, 255, 255},
    {0, 0, 255},
    {128, 0, 255},
    {255, 255, 255},
    {255, 128, 0},
    {0, 255, 0}
};

static ButtonState button;
static volatile uint8_t wake_pending;

static void delay_ms(uint16_t milliseconds) {
    while (milliseconds >= 10) {
        _delay_ms(10);
        milliseconds -= 10;
    }
    while (milliseconds > 0) {
        _delay_ms(1);
        milliseconds--;
    }
}

static void clock_init(void) {
    CPU_CCP = CCP_IOREG_gc;
    CLKCTRL.MCLKCTRLA = CLKCTRL_CLKSEL_OSC20M_gc;
    CPU_CCP = CCP_IOREG_gc;
    CLKCTRL.MCLKCTRLB = CLKCTRL_PEN_bm | CLKCTRL_PDIV_2X_gc;
}

static void pins_init(void) {
    PORTA.OUTCLR = PA1_MASK | PA5_MASK | PA6_MASK;
    PORTA.DIRCLR = PA1_MASK | PA2_MASK | PA3_MASK | PA6_MASK | PA7_MASK;
    PORTA.DIRSET = PA5_MASK;
    PORTA.PIN1CTRL = PORT_ISC_INTDISABLE_gc;
    PORTA.PIN2CTRL = PORT_ISC_INTDISABLE_gc;
    PORTA.PIN3CTRL = PORT_ISC_INTDISABLE_gc;
    PORTA.PIN5CTRL = PORT_ISC_INTDISABLE_gc;
    PORTA.PIN6CTRL = PORT_PULLUPEN_bm | PORT_ISC_INTDISABLE_gc;
    PORTA.PIN7CTRL = PORT_ISC_INTDISABLE_gc;

    PORTB.DIRCLR = PB5_MASK;
    PORTB.PIN5CTRL = PORT_ISC_INTDISABLE_gc;

    PORTC.OUTCLR = PC0_MASK | PC1_MASK;
    PORTC.DIRSET = PC0_MASK | PC1_MASK;

    PORTA.INTFLAGS = 0xFF;
    PORTB.INTFLAGS = 0xFF;
    PORTC.INTFLAGS = 0xFF;
}

static void power_button_assert(void) {
    PORTA.OUTCLR = PA1_MASK;
    PORTA.DIRSET = PA1_MASK;
}

static void power_button_release(void) {
    PORTA.OUTCLR = PA1_MASK;
    PORTA.DIRCLR = PA1_MASK;
}

static void main_reg_enable(void) {
    PORTA.OUTSET = PA5_MASK;
}

static void main_reg_disable(void) {
    PORTA.OUTCLR = PA5_MASK;
}

static uint8_t power_good_mask(void) {
    uint8_t mask = 0;
    if ((PORTA.IN & PA2_MASK) != 0) {
        mask |= 1;
    }
    if ((PORTA.IN & PA3_MASK) != 0) {
        mask |= 2;
    }
    return mask;
}

static uint8_t pltrst_high(void) {
    return (PORTA.IN & PA7_MASK) != 0;
}

static uint8_t sls_s3_high(void) {
    return (PORTB.IN & PB5_MASK) != 0;
}

static uint8_t button_raw_pressed(void) {
    return (PORTA.IN & PA6_MASK) == 0;
}

static void button_reset(void) {
    uint8_t raw = button_raw_pressed();
    button.stable_pressed = raw;
    button.candidate_pressed = raw;
    button.candidate_samples = BUTTON_DEBOUNCE_SAMPLES;
    button.press_event = 0;
}

static void button_poll(void) {
    uint8_t raw = button_raw_pressed();

    if (raw != button.candidate_pressed) {
        button.candidate_pressed = raw;
        button.candidate_samples = 0;
    } else if (button.candidate_samples < BUTTON_DEBOUNCE_SAMPLES) {
        button.candidate_samples++;
    }

    if (button.candidate_samples >= BUTTON_DEBOUNCE_SAMPLES &&
        button.stable_pressed != button.candidate_pressed) {
        button.stable_pressed = button.candidate_pressed;
        if (button.stable_pressed) {
            button.press_event = 1;
        }
    }
}

static void apa102_write_byte(uint8_t value) {
    uint8_t mask;
    for (mask = 0x80; mask != 0; mask >>= 1) {
        if ((value & mask) != 0) {
            PORTC.OUTSET = PC1_MASK;
        } else {
            PORTC.OUTCLR = PC1_MASK;
        }
        _delay_us(1);
        PORTC.OUTSET = PC0_MASK;
        _delay_us(1);
        PORTC.OUTCLR = PC0_MASK;
    }
}

static void led_set(uint8_t red, uint8_t green, uint8_t blue, uint8_t brightness) {
    apa102_write_byte(0x00);
    apa102_write_byte(0x00);
    apa102_write_byte(0x00);
    apa102_write_byte(0x00);
    apa102_write_byte(0xE0 | (brightness & 0x1F));
    apa102_write_byte(blue);
    apa102_write_byte(green);
    apa102_write_byte(red);
    apa102_write_byte(0xFF);
    apa102_write_byte(0xFF);
}

static void led_off(void) {
    led_set(0, 0, 0, 0);
}

static void force_off(void) {
    power_button_release();
    main_reg_disable();
    led_off();
}

static ErrorCode wait_power_good(void) {
    uint16_t elapsed;
    uint8_t mask = 0;

    for (elapsed = 0; elapsed < POWER_GOOD_TIMEOUT_MS; elapsed += BUTTON_POLL_MS) {
        mask = power_good_mask();
        if (mask == 3) {
            return ERROR_NONE;
        }
        delay_ms(BUTTON_POLL_MS);
    }

    mask = power_good_mask();
    if (mask == 3) {
        return ERROR_NONE;
    }
    if (mask == 0) {
        return ERROR_PG_BOTH_TIMEOUT;
    }
    if ((mask & 1) == 0) {
        return ERROR_PG_5V_TIMEOUT;
    }
    return ERROR_PG_3V3_TIMEOUT;
}

static ErrorCode wait_boot_signals(void) {
    uint16_t elapsed;

    for (elapsed = 0; elapsed < BOOT_SIGNAL_TIMEOUT_MS; elapsed += BUTTON_POLL_MS) {
        if (pltrst_high() && sls_s3_high()) {
            return ERROR_NONE;
        }
        delay_ms(BUTTON_POLL_MS);
    }

    if (pltrst_high() && sls_s3_high()) {
        return ERROR_NONE;
    }
    if (!pltrst_high()) {
        return ERROR_BOOT_PLTRST_TIMEOUT;
    }
    return ERROR_BOOT_SLS_S3_TIMEOUT;
}

static ErrorCode wait_shutdown_signals(uint16_t timeout_ms) {
    uint16_t elapsed;

    for (elapsed = 0; elapsed < timeout_ms; elapsed += BUTTON_POLL_MS) {
        if (!pltrst_high() && !sls_s3_high()) {
            return ERROR_NONE;
        }
        delay_ms(BUTTON_POLL_MS);
    }

    if (!pltrst_high() && !sls_s3_high()) {
        return ERROR_NONE;
    }
    if (pltrst_high()) {
        return ERROR_SHUTDOWN_PLTRST_TIMEOUT;
    }
    return ERROR_SHUTDOWN_SLS_S3_TIMEOUT;
}

static ErrorCode startup_sequence(void) {
    ErrorCode error;

    main_reg_enable();
    led_set(0, 0, 24, APA102_BRIGHTNESS_NORMAL);
    error = wait_power_good();
    if (error != ERROR_NONE) {
        return error;
    }

    led_set(24, 12, 0, APA102_BRIGHTNESS_NORMAL);
    power_button_assert();
    delay_ms(SHORT_PULSE_MS);
    power_button_release();
    led_set(24, 24, 0, APA102_BRIGHTNESS_NORMAL);

    return wait_boot_signals();
}

static ErrorCode power_loss_error(uint8_t mask) {
    if (mask == 0) {
        return ERROR_POWER_BOTH_LOST;
    }
    if ((mask & 1) == 0) {
        return ERROR_POWER_5V_LOST;
    }
    return ERROR_POWER_3V3_LOST;
}

static ErrorCode shutdown_sequence(void) {
    uint16_t low_ms = 0;
    uint8_t forced = 0;
    ErrorCode error;

    led_set(24, 12, 0, APA102_BRIGHTNESS_NORMAL);
    power_button_assert();

    for (;;) {
        if (!pltrst_high() && !sls_s3_high()) {
            forced = 1;
            break;
        }
        if (!button.stable_pressed && low_ms >= SHORT_PULSE_MS) {
            break;
        }
        if (button.stable_pressed && low_ms >= LONG_PRESS_MS) {
            forced = 1;
            break;
        }
        delay_ms(BUTTON_POLL_MS);
        low_ms += BUTTON_POLL_MS;
        button_poll();
    }

    if (!forced) {
        power_button_release();
        led_set(24, 0, 24, APA102_BRIGHTNESS_NORMAL);
        error = wait_shutdown_signals(CLEAN_SHUTDOWN_TIMEOUT_MS);
    } else {
        led_set(24, 0, 0, APA102_BRIGHTNESS_NORMAL);
        error = wait_shutdown_signals(FORCED_SHUTDOWN_TIMEOUT_MS);
        power_button_release();
    }

    main_reg_disable();
    led_off();
    return error;
}

static ErrorCode normal_operation(void) {
    button_reset();

    for (;;) {
        uint8_t mask;

        button_poll();
        mask = power_good_mask();
        if (mask != 3) {
            return power_loss_error(mask);
        }
        if (button.press_event) {
            button.press_event = 0;
            return shutdown_sequence();
        }
        delay_ms(BUTTON_POLL_MS);
    }
}

static uint8_t wait_error_button(uint16_t timeout_ms) {
    uint16_t elapsed;

    for (elapsed = 0; elapsed < timeout_ms; elapsed += BUTTON_POLL_MS) {
        button_poll();
        if (button.press_event) {
            button.press_event = 0;
            return 1;
        }
        delay_ms(BUTTON_POLL_MS);
    }
    return 0;
}

static void error_loop(ErrorCode error) {
    uint8_t blinks = (uint8_t)error;
    const Rgb *color = &error_colors[0];

    button_reset();
    if ((uint8_t)error >= 1 && (uint8_t)error <= 10) {
        color = &error_colors[(uint8_t)error - 1];
    } else {
        blinks = 10;
    }

    for (;;) {
        uint8_t index;
        for (index = 0; index < blinks; index++) {
            led_set(pgm_read_byte(&color->red), pgm_read_byte(&color->green),
                    pgm_read_byte(&color->blue), APA102_BRIGHTNESS_ERROR);
            if (wait_error_button(150)) {
                return;
            }
            led_off();
            if (wait_error_button(150)) {
                return;
            }
        }
        if (wait_error_button(1000)) {
            return;
        }
    }
}

static void enter_sleep(void) {
    power_button_release();
    main_reg_disable();

    wake_pending = 0;
    PORTA.INTFLAGS = PA6_MASK;
    PORTA.PIN6CTRL = PORT_PULLUPEN_bm | PORT_ISC_FALLING_gc;

    led_off();

    set_sleep_mode(SLEEP_MODE_PWR_DOWN);
    sleep_enable();
    sei();
    if (!wake_pending) {
        sleep_cpu();
    }
    sleep_disable();

    PORTA.PIN6CTRL = PORT_PULLUPEN_bm | PORT_ISC_INTDISABLE_gc;
    PORTA.INTFLAGS = PA6_MASK;
    wake_pending = 0;
    button_reset();
    delay_ms(5);
}

ISR(PORTA_PORT_vect) {
    uint8_t flags = PORTA.INTFLAGS;
    PORTA.INTFLAGS = flags;
    if ((flags & PA6_MASK) != 0) {
        wake_pending = 1;
        PORTA.PIN6CTRL = PORT_PULLUPEN_bm | PORT_ISC_INTDISABLE_gc;
        sleep_disable();
    }
}

int main(void) {
    clock_init();
    pins_init();
    button_reset();
    sei();

    led_set(24, 24, 24, APA102_BRIGHTNESS_NORMAL);
    delay_ms(60);
    led_off();

    for (;;) {
        ErrorCode error;

        enter_sleep();
        error = startup_sequence();
        if (error == ERROR_NONE) {
            led_set(0, 24, 0, APA102_BRIGHTNESS_NORMAL);
            error = normal_operation();
        }
        if (error != ERROR_NONE) {
            force_off();
            error_loop(error);
        }
        force_off();
    }
}
