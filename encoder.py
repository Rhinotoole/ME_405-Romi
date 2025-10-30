# -*- coding: utf-8 -*-
"""
encoder.py — Fixed & commented
--------------------------------
Changes from your original:
- Proper 16-bit rollover handling
- Clean zero() semantics (no hidden offsets)
- Direction handled consistently (flip sign in getters if needed)
- Velocity now returned in **counts/second** (not counts/microsecond)
- dt tracked in microseconds for good precision
"""

from time import ticks_us, ticks_diff
from pyb import Timer

class Encoder:
    """Quadrature encoder interface using a hardware Timer in ENC_AB mode."""

    def __init__(self, tim: Timer, chA_pin, chB_pin, auto_reload=0xFFFF, ppr=12):
        """
        :param tim:      Timer configured for encoder mode
        :param chA_pin:  Channel A pin
        :param chB_pin:  Channel B pin
        :param auto_reload: Timer period (e.g., 0xFFFF for 16-bit)
        :param ppr:      Encoder pulses per motor shaft revolution (mechanical CPR). For Romi encoders this is 12.
        """
        # HW setup (ENC_AB mode on both channels)
        self.tim = tim
        
        self.tim.channel(1, mode=Timer.ENC_AB, pin=chA_pin)
        self.tim.channel(2, mode=Timer.ENC_AB, pin=chB_pin)

        # Config/metadata
        self.AR  = int(auto_reload)
        self.PPR = int(ppr)

        # State
        self.position   = 0          # Accumulated counts
        self.prev_count = self.tim.counter()
        self.delta      = 0          # Counts since last update
        self.dt_us      = 1          # Microseconds since last update (avoid div-by-zero)
        self.prev_ticks = ticks_us()

    def update(self):
        """Refresh delta, position, and dt using current timer count and ticks."""
        # --- Position/Delta with rollover handling ---
        cnt = self.tim.counter()
        d   = cnt - self.prev_count

        # 16-bit rollover correction (assumes signed half-range threshold)
        half = (self.AR + 1) // 2
        if d >  half: d -= (self.AR + 1)
        if d < -half: d += (self.AR + 1)

        self.delta       = d
        self.position   += d
        self.prev_count  = cnt

        # --- Timing ---
        now = ticks_us()
        self.dt_us      = ticks_diff(now, self.prev_ticks)
        if self.dt_us <= 0:
            self.dt_us = 1
        self.prev_ticks = now

    # -------------- Getters --------------
    def get_position(self) -> int:
        """Return most recent position in **counts**."""
        return self.position

    def get_velocity(self) -> float:
        """Return most recent velocity in **counts per second**."""
        return (self.delta * 1_000_000.0) / float(self.dt_us)

    def get_dt_s(self) -> float:
        """Return the last update period in **seconds**."""
        return self.dt_us / 1_000_000.0

    def zero(self):
        """Zero the accumulated position cleanly; preserve timer phase."""
        self.position    = 0
        self.prev_count  = self.tim.counter()
        self.prev_ticks  = ticks_us()
        self.delta       = 0
        self.dt_us       = 1
