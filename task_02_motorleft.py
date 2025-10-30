# -*- coding: utf-8 -*-
"""
task_02_motorleft.py — Motor task (works for L/R)
-------------------------------------------------
Key updates:
- Uses Encoder.get_velocity() which is now **counts/s**
- Converts measured counts/s -> mm/s using calibrated constants
- Runs PI in **mm/s** for intuitive tuning
- Passes per-cycle dt to PI.calc()
- Resets integral on disable; keeps original open/closed-loop behavior
- NEW: Responds to runtime Kp/Ki updates via shares
"""

from math import pi

# ---- Kinematic/encoder constants (update if you change hardware) ----
WHEEL_DIAMETER_MM = 70.0               # Romi wheel diameter
GEAR_RATIO_EXACT  = 3952.0/33.0        # 119.757... :1
MOTOR_CPR         = 12                  # mechanical CPR at motor shaft
QUAD_X            = 1                   # Pololu "12 counts/rev" includes both edges already

COUNTS_PER_WHEEL_REV = MOTOR_CPR * QUAD_X * GEAR_RATIO_EXACT  # ~1437.1
CIRCUM_MM             = pi * WHEEL_DIAMETER_MM
COUNT_TO_MM           = CIRCUM_MM / COUNTS_PER_WHEEL_REV      # ~0.153 mm per count

class MOTOR_TASK:
    def __init__(self, motor, encoder, PI_ctrl):
        self.motorObject   = motor
        self.encoderObject = encoder
        self.pi            = PI_ctrl
        self.last_effort   = 0
        self.set_vel_mm_s  = 0.0  # setpoint in mm/s

    def run(self, shares):
        (effort_i, enable_i, disable_i, effortflag_i,
         encoderpos_o, encodervel_o, zeroflag_i,
         pi_enabled_i, setvel_i, setvelflag_i,
         # gains (global)
         kp_i, ki_i, gainflag_i) = shares

        MOTOR_state = 0
        while True:
            yield MOTOR_state

            if MOTOR_state == 0:
                # Init (safe) state
                encoderpos_o.put(0)
                encodervel_o.put(0.0)
                self.motorObject.disable()
                self.motorObject.set_effort(0)
                self.pi.reset()
                MOTOR_state = 1

            elif MOTOR_state == 1:
                # Idle/running state (poll flags; do one control step per pass)
                if enable_i.get() == 1:
                    MOTOR_state = 2
                if disable_i.get() == 1:
                    MOTOR_state = 3
                if zeroflag_i.get() == 1:
                    MOTOR_state = 5

                # Runtime gains update (one-shot when flag set)
                if gainflag_i.get() == 1:
                    try:
                        self.pi.Kp = float(kp_i.get())
                        self.pi.Ki = float(ki_i.get())
                        self.pi.reset()
                    except Exception:
                        pass
                    gainflag_i.put(0)

                # --- Sensing ---
                self.encoderObject.update()
                pos_counts = self.encoderObject.get_position()
                vel_counts_s = self.encoderObject.get_velocity()
                dt = 0.002
                try:
                    _tmp_dt = self.encoderObject.get_dt_s()
                    if _tmp_dt:
                        dt = float(_tmp_dt)
                except AttributeError:
                    pass

                encoderpos_o.put(pos_counts)
                encodervel_o.put(vel_counts_s)   # (still publish counts/s for compatibility)

                # Convert to mm/s for our PI loop
                meas_mm_s = vel_counts_s * COUNT_TO_MM

                # --- Control selection ---
                pi_on = 1 if pi_enabled_i.get() else 0
                if pi_on:
                    # Check for new setpoint (entered in mm/s via UI)
                    if setvelflag_i.get() == 1:
                        try:
                            self.set_vel_mm_s = float(setvel_i.get())
                        except:
                            self.set_vel_mm_s = 0.0
                        setvelflag_i.put(0)

                    # Closed-loop PI (mm/s)
                    u = self.pi.calc(self.set_vel_mm_s, meas_mm_s, dt=dt)
                    self.motorObject.set_effort(u)
                else:
                    # Open-loop effort (percent)
                    if effortflag_i.get() == 1:
                        try:
                            self.last_effort = int(effort_i.get())
                        except:
                            self.last_effort = 0
                        effortflag_i.put(0)
                    self.motorObject.set_effort(self.last_effort)

            elif MOTOR_state == 2:
                # Enable motor (one-shot)
                self.motorObject.enable()
                self.pi.reset()         # avoid integral carryover at start
                enable_i.put(0)
                MOTOR_state = 1

            elif MOTOR_state == 3:
                # Disable motor (one-shot)
                self.motorObject.set_effort(0)
                self.motorObject.disable()
                self.pi.reset()         # clear integral on disable
                disable_i.put(0)
                MOTOR_state = 1

            elif MOTOR_state == 5:
                # Zero encoder (one-shot)
                self.encoderObject.zero()
                zeroflag_i.put(0)
                MOTOR_state = 1
