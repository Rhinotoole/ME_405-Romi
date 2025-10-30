# -*- coding: utf-8 -*-
"""
motor.py — DRV8838 motor driver wrapper
---------------------------------------
- Keeps your original interface (set_effort/enable/disable) for minimal churn
- Comments clarify PH (DIR) polarity and PWM range
"""

from pyb import Pin, Timer

class Motor:
    def __init__(self, PWM_pin, DIR, nSLP, timInput, timChannel):
        # nSLP: active-HIGH enable/sleep pin
        self.nSLP_pin = Pin(nSLP, mode=Pin.OUT_PP, value=0)
        # PH/DIR: logic level sets direction
        self.PH_pin   = Pin(DIR,  mode=Pin.OUT_PP, value=0)
        # PWM channel for effort percentage
        self.timerchannel = timInput.channel(timChannel, pin=PWM_pin,
                                             mode=Timer.PWM, pulse_width_percent=0)

    def set_effort(self, effort):
        """Set motor effort in percent [-100, +100]. Sign sets direction."""
        if effort > 100: effort = 100
        elif effort < -100: effort = -100

        try: pwm = int(abs(effort))
        except: pwm = 0

        # PWM duty
        self.timerchannel.pulse_width_percent(pwm)

        # PH polarity: adjust if forward/backward feels inverted
        if effort < 0:
            self.PH_pin.high()
        else:
            self.PH_pin.low()

    def enable(self):
        self.nSLP_pin.high()

    def disable(self):
        self.nSLP_pin.low()
