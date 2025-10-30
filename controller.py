# -*- coding: utf-8 -*-
"""
controller.py — PI controller with optional conditional anti-windup
-------------------------------------------------------------------
- Allows per-call dt (so you can run motor task fast without re-instantiating)
- Output clamping to motor PWM range (-100..100 by default)
- Conditional integration (integrate only when not saturated or when error would drive out of saturation)
"""

class PIController:
    def __init__(self, Kp, Ki, dt=None, output_limits=(-100, 100), anti_windup=True):
        self.Kp = float(Kp)
        self.Ki = float(Ki)
        self.dt_default = dt if (dt is None or dt > 0) else None
        self.output_limits = output_limits
        self.anti_windup = bool(anti_windup)
        self.integral = 0.0

    def reset(self):
        self.integral = 0.0

    def calc(self, setpoint, measurement, dt=None):
        """
        Compute PI output.
        :param setpoint:   desired value (same units as measurement)
        :param measurement:measured value
        :param dt:         seconds since last call (if None, uses dt_default or falls back to 0.01)
        """
        err = float(setpoint) - float(measurement)
        dt_use = (dt if (dt and dt > 0) else (self.dt_default if self.dt_default else 0.01))

        # Proportional
        P = self.Kp * err

        # Propose integral update
        integ_next = self.integral + self.Ki * err * dt_use

        # Combine P + I (tentative)
        u_unsat = P + integ_next

        # Saturate
        u_min, u_max = self.output_limits
        u_sat = max(u_min, min(u_max, u_unsat))

        # Conditional integration (anti-windup)
        if self.anti_windup:
            # If not saturated, accept integral. If saturated, only integrate
            # if it helps drive the actuator back within limits.
            if u_unsat == u_sat:
                self.integral = integ_next - 0.0  # accept
            else:
                # If output is at upper limit, integrate only if error < 0 (will pull down)
                # If at lower limit, integrate only if error > 0 (will pull up)
                if (u_sat >= u_max and err < 0) or (u_sat <= u_min and err > 0):
                    self.integral = integ_next
                # else: don't change integral (prevents windup)
        else:
            self.integral = integ_next

        return u_sat
