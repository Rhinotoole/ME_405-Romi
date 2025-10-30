# -*- coding: utf-8 -*-
# UI with diagnostics: press 'I' to print Share IDs and current values.

try:
    from machine import UART as _M_UART, Pin as _M_Pin
    _BT_UART = _M_UART(1, baudrate=115200, tx=_M_Pin('PB6'), rx=_M_Pin('PB7'))
except Exception:
    try:
        from pyb import UART as _P_UART, Pin as _P_Pin
        try:
            _P_Pin('PB6', mode=_P_Pin.AF_PP, af=7)
            _P_Pin('PB7', mode=_P_Pin.AF_PP, af=7)
        except Exception:
            pass
        _BT_UART = _P_UART(1, 115200)
    except Exception:
        _BT_UART = None

from pyb import USB_VCP, UART
_vcp = USB_VCP()
_uart = _BT_UART

def _out(s):
    data = s if isinstance(s, (bytes, bytearray)) else s.encode()
    try: 
        if _uart: _uart.write(data)
    except: pass
    try:
        _vcp.write(data)
    except: pass

def _any():
    total = 0
    try:
        if _uart: total += _uart.any()
    except: pass
    try:
        total += _vcp.any()
    except: pass
    return total

def _read1():
    try:
        if _uart and _uart.any(): return _uart.read(1)
    except: pass
    try:
        if _vcp.any(): return _vcp.read(1)
    except: pass
    return None

def _safe_clear_queue(q):
    try:
        q.clear()
    except AttributeError:
        try:
            while hasattr(q, "empty") and not q.empty():
                _ = q.get()
        except Exception:
            pass

def _put(x, v):
    try:
        x.put(v)
    except Exception:
        pass

def _get(x, default=None):
    try:
        return x.get()
    except Exception:
        return default

class UI_TASK:
    def __init__(self):
        self._line = bytearray()
        self._edit = False

    def _start(self, prompt):
        self._line = bytearray()
        self._edit = True
        _out(prompt)

    def _edit_step(self):
        b = _read1()
        if not b: return (False, None)
        if b in (b'\r', b'\n'):
            if not self._line: return (False, None)
            try: s = self._line.decode()
            except: s = self._line.decode('latin-1')
            self._line = bytearray(); self._edit = False
            return (True, s)
        if b in (b'\x08', b'\x7f'):
            if self._line:
                self._line = self._line[:-1]
                try: _out(b'\x08 \x08')
                except: pass
            return (False, None)
        self._line += b
        try: _out(b)
        except: pass
        return (False, None)

    def run(self, shares):
        # Common first 17
        le_o, ri_o, leE_o, riE_o, leD_o, riD_o, leF_o, riF_o, start_o, end_i, data_i,\
        zero_o, piE_o, setL_o, setR_o, setLF_o, setRF_o = shares[:17]
        # Optional extras
        kp_o = ki_o = gainflag_o = samples_o = None
        if len(shares) >= 21:
            kp_o, ki_o, gainflag_o, samples_o = shares[17:21]

        UI_state = 0
        while True:
            yield UI_state
            if UI_state == 0:
                _put(le_o, 0); _put(ri_o, 0); _put(leE_o, 0); _put(riE_o, 0)
                _put(leD_o, 0); _put(riD_o, 0); _put(leF_o, 0); _put(riF_o, 0)
                _put(start_o, 0); _put(piE_o, 0)
                _out(b"\r\nRomi Controller\r\nPress 'o' for OPEN-LOOP or 'c' for CLOSED-LOOP\r\n> ")
                UI_state = 10
            elif UI_state == 10:
                if _any():
                    ch = (_read1() or b' ').decode('latin-1')
                    if ch == 'c':
                        _put(piE_o, 1)
                        self._start(b"\r\nCLOSED-LOOP mode.\r\nEnter LEFT velocity in mm/s (then Enter): ")
                        UI_state = 30
                    elif ch == 'o':
                        _put(piE_o, 0)
                        _out(b"\r\nOPEN-LOOP mode.\r\n> ")
                        UI_state = 20
                    elif ch == 'I':
                        # Diagnostics: print IDs/values of key shares
                        try:
                            _out(f"\r\n[UI] ids: startcollect={id(start_o)} samples={id(samples_o)} kp={id(kp_o)} ki={id(ki_o)}\r\n".encode())
                            _out(f"[UI] vals: startcollect={_get(start_o, -1)} samples={_get(samples_o, -1)}\r\n> ".encode())
                        except Exception:
                            _out(b"\r\n[UI] ids: (error)\r\n> ")
                    elif ch in ('\r','\n'):
                        _out(b"> ")
            elif UI_state == 30:
                done, s = self._edit_step()
                if done:
                    try:
                        v = float(s); _put(setL_o, v); _put(setLF_o, 1)
                        self._start(b"\r\nEnter RIGHT velocity in mm/s: ")
                        UI_state = 31
                    except:
                        self._start(b"\r\nInvalid. Enter LEFT velocity in mm/s: ")
            elif UI_state == 31:
                done, s = self._edit_step()
                if done:
                    try:
                        v = float(s); _put(setR_o, v); _put(setRF_o, 1)
                        _out(b"\r\nVelocities set (mm/s). Keys: e=enable, d=disable, g=collect+CSV, k=set Kp Ki, n=set samples, o/c=change mode\r\n> ")
                        UI_state = 32
                    except:
                        self._start(b"\r\nInvalid. Enter RIGHT velocity in mm/s: ")
            elif UI_state == 32:
                if _any():
                    ch = (_read1() or b' ').decode('latin-1')
                    if ch == 'e':
                        _put(leE_o, 1); _put(riE_o, 1)
                        _out(b"Motors enabled (closed-loop). Holding 0 velocity until setpoints entered.\r\n> ")
                    elif ch == 'g':
                        _out(b"[UI] g pressed (closed-loop): startcollect set\r\n")
                        _put(start_o, 1)
                        _out(b"Collecting samples...\r\n> ")
                    elif ch == 'k' and kp_o is not None:
                        self._start(b"\r\nEnter Kp Ki (e.g., 0.06 0.03): ")
                        UI_state = 33
                    elif ch == 'n' and samples_o is not None:
                        self._start(b"\r\nEnter samples per run (e.g., 500): ")
                        UI_state = 34
                    elif ch in ('o','c'):
                        _out(b"\r\nReturning to mode select...\r\n> ")
                        UI_state = 0
                if _get(end_i, 0) == 1:
                    _out(b"(CSV sent)\r\n> ")
                    _put(end_i, 0)
            elif UI_state == 33:
                done, s = self._edit_step()
                if done:
                    try:
                        p = s.strip().replace(',', ' ').split()
                        if len(p) >= 2:
                            _put(kp_o, float(p[0])); _put(ki_o, float(p[1]))
                            _out(b"\r\nGains updated.\r\n> ")
                            UI_state = 32
                        else:
                            self._start(b"\r\nNeed two numbers. Try again: ")
                    except:
                        self._start(b"\r\nInvalid. Try again: ")
            elif UI_state == 34:
                done, s = self._edit_step()
                if done:
                    try:
                        n = int(float(s))
                        if n > 0:
                            _put(samples_o, n)
                            _out(b"\r\nSamples updated.\r\n> ")
                            UI_state = 32
                        else:
                            self._start(b"\r\nEnter a positive integer: ")
                    except:
                        self._start(b"\r\nInvalid number. Try again: ")
# boot banner
try:
    _out(b"Romi UI task loaded. Open USB serial (115200) or Bluetooth COM.\r\n")
    _out(b"Romi UI task loaded. Waiting for scheduler...\r\n")
except Exception:
    pass
