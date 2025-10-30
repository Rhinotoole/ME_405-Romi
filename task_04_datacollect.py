# -*- coding: utf-8 -*-
"""
task_04_datacollect.py — Deep debug
-----------------------------------
- Forces Bluetooth/USB dual-port output via UI's _out()
- Prints object IDs of the shares it receives so we can confirm wiring
- Logs polling of startcollect flag
"""

import utime as time

# --- Force data prints through the same dual-port writer as the UI ---
try:
    from task_01_UI import _out as _UI_WRITE
except Exception:
    _UI_WRITE = None  # Fallback to print() if import fails

def _out(s):
    data = s if isinstance(s, (bytes, bytearray)) else s.encode()
    if _UI_WRITE is not None:
        try:
            _UI_WRITE(data)   # UI's _out writes to both UART (BT) and USB VCP
            return
        except Exception:
            pass
    try:
        if isinstance(s, (bytes, bytearray)):
            s = s.decode('latin-1')
        print(s, end="")
    except Exception:
        pass

def _safe_clear_queue(q):
    """Safely clear ME405 queue regardless of implementation."""
    try:
        q.clear()
    except AttributeError:
        try:
            while hasattr(q, "empty") and not q.empty():
                _ = q.get()
        except Exception:
            pass

# ---- DEBUG banner at import time
try:
    _out(b"[DATA_TASK] Deep debug loaded (BT writer forced)\\r\\n")
except Exception:
    pass

class DATA_TASK:
    def __init__(self, samples=100):
        self.samples = int(samples)
        self._poll_count = 0

    def run(self, shares):
        (posleft_i, posright_i, velleft_i, velright_i, startcollect_i,
         data_o, endcollect_o, samples_i) = shares

        # Print object IDs once so we can compare against UI
        try:
            _out(f"[DATA_TASK] ids: startcollect={id(startcollect_i)} samples={id(samples_i)} posL={id(posleft_i)}\\r\\n")
        except Exception:
            pass

        DATA_state = 0
        index = 0
        t0 = 0
        buf = []

        while True:
            yield DATA_state

            if DATA_state == 0:
                _safe_clear_queue(data_o)
                index = 0
                buf = []
                DATA_state = 1
                self._poll_count = 0

            elif DATA_state == 1:
                # Poll the start flag; log occasionally so we can see values
                val = 0
                try:
                    val = int(startcollect_i.get())
                except Exception:
                    val = 0
                self._poll_count += 1
                if self._poll_count % 50 == 0:  # every ~0.5s at 10ms period
                    try:
                        _out(f"[DATA_TASK] polling: startcollect={val}\\r\\n")
                    except Exception:
                        pass

                if val == 1:
                    _out(b"[DATA_TASK] startcollect=1 (handshake OK)\\r\\n")
                    try:
                        startcollect_i.put(0)
                    except Exception:
                        pass
                    # adopt latest samples if provided (>0)
                    try:
                        n = int(samples_i.get())
                        if n > 0:
                            self.samples = n
                    except Exception:
                        pass
                    index = 0
                    buf = []
                    t0 = time.ticks_ms()
                    _out(b"Collection started\\r\\n")
                    DATA_state = 2

            elif DATA_state == 2:
                # Sample once per call (task period defines the rate, e.g., 10 ms)
                t_ms = time.ticks_diff(time.ticks_ms(), t0)
                pL = int(posleft_i.get())
                pR = int(posright_i.get())

                # Optional velocities (counts/s); may be zeros if not yet updated
                try:
                    vL = float(velleft_i.get())
                    vR = float(velright_i.get())
                except Exception:
                    vL = 0.0
                    vR = 0.0

                # Push minimal data to queue
                data_o.put(pL)

                # Store full row in buffer
                buf.append((t_ms, pL, pR, vL, vR))
                index += 1

                if index >= self.samples:
                    # Signal completion *before* printing to help UI timing
                    endcollect_o.put(1)
                    _out(b"[DATA_TASK] printing CSV...\\r\\n")

                    # Print CSV (3-column legacy + optional 5-column if velocities available)
                    try:
                        for (t, pL, pR, _, _) in buf:
                            _out(f"{t},{pL},{pR}\\r\\n")
                    except Exception:
                        pass
                    try:
                        for (t, pL, pR, vL, vR) in buf:
                            _out(f"{t},{pL},{pR},{vL},{vR}\\r\\n")
                    except Exception:
                        pass

                    _out(b"# END\\r\\n")
                    _out(b"[DATA_TASK] done.\\r\\n")
                    DATA_state = 0
