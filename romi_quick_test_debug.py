# -*- coding: utf-8 -*-
"""
romi_quick_test_debug.py — robust sync + logging (Spyder-friendly)
------------------------------------------------------------------
Synchronizes with firmware prompts and prints all lines seen.
Useful when you get "No data received".
"""
from time import sleep, time, strftime
from pathlib import Path
import csv
import matplotlib.pyplot as plt
from math import pi

try:
    from serial import Serial
except Exception:
    raise SystemExit("pyserial required. Install with: pip install pyserial")

# === Serial config ===
PORT = "COM10"      # Change if needed
BAUD = 115200
TIMEOUT = 0.5

# === Geometry/constants (match firmware) ===
WHEEL_DIAMETER_MM = 70.0
GEAR_RATIO_EXACT  = 3952.0/33.0
MOTOR_CPR         = 12
COUNT_TO_MM = (pi * WHEEL_DIAMETER_MM) / (MOTOR_CPR * GEAR_RATIO_EXACT)

# === Test parameters ===
KP = 0.06
KI = 0.03
vL_mm_s = 100.0
vR_mm_s = 100.0
SAMPLES = 500
LABEL = "straight_test"

# === Output folder ===
OUT_DIR = Path("runs") / strftime("%Y%m%d_%H%M%S")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def send_line(ser, s, delay=0.25):
    """Send a full line with CRLF and delay a bit."""
    print(f">>> {s}")
    ser.write((s + "\r\n").encode())
    sleep(delay)

def flush_input(ser):
    try:
        ser.reset_input_buffer()
    except Exception:
        try:
            while ser.in_waiting:
                ser.read(ser.in_waiting)
        except Exception:
            pass

def read_some(ser, dur_s=1.5):
    """Read & print whatever comes for dur_s seconds; return collected lines list."""
    t0 = time(); lines = []
    while time() - t0 < dur_s:
        b = ser.readline()
        if not b:
            continue
        try:
            s = b.decode().strip()
        except Exception:
            s = b.decode('latin-1').strip()
        if s:
            print(s)
            lines.append(s)
    return lines

def wait_for(ser, needle: str, timeout_s=4.0):
    """Wait until a line contains 'needle'. Return True if found, else False."""
    t0 = time()
    while time() - t0 < timeout_s:
        b = ser.readline()
        if not b:
            continue
        try:
            s = b.decode().strip()
        except Exception:
            s = b.decode('latin-1').strip()
        if s:
            print(s)
            if needle in s:
                return True
    return False

def parse_row(line):
    parts = [p.strip() for p in line.split(",")]
    try:
        if len(parts) == 5:
            return int(parts[0]), float(parts[3]), float(parts[4])
        elif len(parts) == 3:
            return int(parts[0]), int(parts[1]), int(parts[2])
    except Exception:
        return None
    return None

def read_rows_until_end(ser, wait_s=25.0):
    """Read until '# END' or timeout; print lines; return parsed rows."""
    rows, t0 = [], time()
    while time() - t0 < wait_s:
        b = ser.readline()
        if not b:
            continue
        try:
            s = b.decode().strip()
        except Exception:
            s = b.decode('latin-1').strip()
        if not s:
            continue
        print(s)
        if s == "# END":
            break
        r = parse_row(s)
        if r:
            rows.append(r)
    return rows

def counts_s_to_mm_s(v_counts_s):
    return v_counts_s * COUNT_TO_MM

def main():
    print(f"Opening {PORT} @ {BAUD}…")
    with Serial(PORT, BAUD, timeout=TIMEOUT) as ser:
        sleep(0.8)
        flush_input(ser)

        # Go to menu; read banner
        send_line(ser, "o")
        read_some(ser, 1.0)

        # Enter closed-loop and wait for LEFT prompt
        send_line(ser, "c")
        if not wait_for(ser, "Enter LEFT velocity", timeout_s=5.0):
            print("Did not see LEFT prompt. Printing a bit more serial...")
            read_some(ser, 3.0)

        # Send setpoints when prompts appear
        send_line(ser, f"{vL_mm_s}")
        if not wait_for(ser, "Enter RIGHT velocity", timeout_s=5.0):
            print("Did not see RIGHT prompt. Continuing anyway...")
        send_line(ser, f"{vR_mm_s}")

        # Gains and samples (synchronize with prompts)
        send_line(ser, "k")
        if not wait_for(ser, "Enter Kp Ki", timeout_s=4.0):
            print("No 'Enter Kp Ki' prompt; sending anyway.")
        send_line(ser, f"{KP} {KI}")

        send_line(ser, "n")
        if not wait_for(ser, "Enter samples per run", timeout_s=4.0):
            print("No 'Enter samples' prompt; sending anyway.")
        send_line(ser, f"{SAMPLES}")

        # Enable and start collection
        send_line(ser, "e")
        send_line(ser, "g")

        print("Reading CSV rows...")
        rows = read_rows_until_end(ser)
        if not rows:
            print("No data received.")
            return

        # Convert and save
        t_ms = [r[0] for r in rows]
        if len(rows[0]) == 3 and isinstance(rows[0][1], int):
            encL = [r[1] for r in rows]
            encR = [r[2] for r in rows]
            vL, vR = [], []
            for i in range(1, len(t_ms)):
                dt = (t_ms[i] - t_ms[i-1]) / 1000.0
                if dt <= 0:
                    continue
                vL.append((encL[i] - encL[i-1]) * COUNT_TO_MM / dt)
                vR.append((encR[i] - encR[i-1]) * COUNT_TO_MM / dt)
            t_ms = [int(0.5 * (t_ms[i] + t_ms[i-1])) for i in range(1, len(t_ms))]
        else:
            vL = [counts_s_to_mm_s(r[1]) for r in rows]
            vR = [counts_s_to_mm_s(r[2]) for r in rows]

        csv_path = OUT_DIR / f"{LABEL}.csv"
        with csv_path.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["t_ms","vL_mm_s","vR_mm_s","set_vL_mm_s","set_vR_mm_s","Kp","Ki"])
            for t, vl, vr in zip(t_ms, vL, vR):
                w.writerow([t, f"{vl:.3f}", f"{vr:.3f}", f"{vL_mm_s:.3f}", f"{vR_mm_s:.3f}", f"{KP:.4f}", f"{KI:.4f}"])
        print("Saved", csv_path)

        # Plot
        plt.figure()
        plt.plot([t/1000.0 for t in t_ms], vL, label="Left velocity (mm/s)")
        plt.plot([t/1000.0 for t in t_ms], vR, label="Right velocity (mm/s)")
        plt.axhline(vL_mm_s, linestyle="--", label=f"Set L {vL_mm_s:.0f} mm/s")
        plt.axhline(vR_mm_s, linestyle="--", label=f"Set R {vR_mm_s:.0f} mm/s")
        plt.xlabel("Time (s)"); plt.ylabel("Velocity (mm/s)")
        plt.title("Closed-loop step response (debug)")
        plt.legend(); plt.tight_layout()
        png_path = OUT_DIR / f"{LABEL}.png"
        plt.savefig(str(png_path))
        plt.close()
        print("Saved", png_path)

if __name__ == "__main__":
    main()
