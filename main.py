# -*- coding: utf-8 -*-
"""
main_fixed.py — scheduler wiring for Romi (UI + motors + data)
--------------------------------------------------------------
Creates and schedules:
- User Interface Task (100 ms)
- Left Motor Task (2 ms)
- Right Motor Task (2 ms)
- Data Task (10 ms)

This matches your uploaded modules and ensures the Data Task is active.
"""

import gc, pyb, cotask, task_share
from motor import Motor
from encoder import Encoder
from controller import PIController
from task_01_UI import UI_TASK
from task_02_motorleft import MOTOR_TASK
from task_04_datacollect import DATA_TASK
import task_registry

def start():
    # --- Timers & Motors ---
    timer3 = pyb.Timer(3, freq=20000)
    motorLeft  = Motor(pyb.Pin.cpu.B5,  pyb.Pin.cpu.C10, pyb.Pin.cpu.C12, timer3, 2)  # PWM PB5, DIR PC10, nSLP PC12, CH2
    motorRight = Motor(pyb.Pin.cpu.B4,  pyb.Pin.cpu.B12, pyb.Pin.cpu.B11, timer3, 1)  # PWM PB4, DIR PB12, nSLP PB11, CH1

    # --- Encoders --- (16-bit timers)
    timer1 = pyb.Timer(1, prescaler=0, period=0xFFFF)
    timer2 = pyb.Timer(2, prescaler=0, period=0xFFFF)
    encoderLeft  = Encoder(timer1, pyb.Pin.cpu.A8, pyb.Pin.cpu.A9,  0xFFFF, 12)
    encoderRight = Encoder(timer2, pyb.Pin.cpu.A0, pyb.Pin.cpu.A1,  0xFFFF, 12)

    # --- Controllers ---
    PICL = PIController(Kp=0.06, Ki=0.03, dt=None, output_limits=(-100, 100), anti_windup=True)
    PICR = PIController(Kp=0.06, Ki=0.03, dt=None, output_limits=(-100, 100), anti_windup=True)

    # --- Shares & Queues ---
    s_effortLeft  = task_share.Share('h', thread_protect=False, name="Left Effort")
    s_effortRight = task_share.Share('h', thread_protect=False, name="Right Effort")
    s_enableFlagLeft  = task_share.Share('h', thread_protect=False, name="Left Enable Flag")
    s_disableFlagLeft = task_share.Share('h', thread_protect=False, name="Left Disable Flag")
    s_effortFlagLeft  = task_share.Share('h', thread_protect=False, name="Left Effort Flag")
    s_enableFlagRight  = task_share.Share('h', thread_protect=False, name="Right Enable Flag")
    s_disableFlagRight = task_share.Share('h', thread_protect=False, name="Right Disable Flag")
    s_effortFlagRight  = task_share.Share('h', thread_protect=False, name="Right Effort Flag")

    s_encoderPosLeft  = task_share.Share('l', thread_protect=False, name="Left Encoder Position")
    s_encoderVelLeft  = task_share.Share('f', thread_protect=False, name="Left Encoder Velocity (counts/s)")
    s_encoderPosRight = task_share.Share('l', thread_protect=False, name="Right Encoder Position")
    s_encoderVelRight = task_share.Share('f', thread_protect=False, name="Right Encoder Velocity (counts/s)")

    s_startDataCollect = task_share.Share('h', thread_protect=False, name="Data Collection Start Flag")
    s_endDataCollect   = task_share.Share('h', thread_protect=False, name="Data Collection End Flag")
    q_processorData    = task_share.Queue('l', 100, thread_protect=False, overwrite=False, name="Data Processor Output")

    s_zeroEncoder = task_share.Share('h', thread_protect=False, name="Encoder Zero Flag")

    s_piEnabled = task_share.Share('h', thread_protect=False, name="PI Enabled")
    s_setVelLeft  = task_share.Share('f', thread_protect=False, name="Left Vel SP (mm/s)")
    s_setVelRight = task_share.Share('f', thread_protect=False, name="Right Vel SP (mm/s)")
    s_setVelFlagLeft  = task_share.Share('h', thread_protect=False, name="Left Vel Flag")
    s_setVelFlagRight = task_share.Share('h', thread_protect=False, name="Right Vel Flag")

    # Runtime gains & samples
    s_kp = task_share.Share('f', thread_protect=False, name="PI Kp (global)")
    s_ki = task_share.Share('f', thread_protect=False, name="PI Ki (global)")
    s_gainFlag = task_share.Share('h', thread_protect=False, name="PI Gain Flag")
    s_samples = task_share.Share('l', thread_protect=False, name="Samples Per Run")

    # Defaults
    s_kp.put(0.06); s_ki.put(0.03); s_gainFlag.put(0)
    s_samples.put(100)

    # --- Task objects ---
    t_UI_obj   = UI_TASK()
    t_ML_obj   = MOTOR_TASK(motorLeft,  encoderLeft,  PICL)
    t_MR_obj   = MOTOR_TASK(motorRight, encoderRight, PICR)
    t_DATA_obj = DATA_TASK(samples=100)

    # --- Tasks (periods in ms) ---
    task1_UI = cotask.Task(
        t_UI_obj.run, name="User Interface Task", priority=3, period=100, profile=True, trace=False,
        shares=(s_effortLeft, s_effortRight,
                s_enableFlagLeft, s_enableFlagRight,
                s_disableFlagLeft, s_disableFlagRight,
                s_effortFlagLeft, s_effortFlagRight,
                s_startDataCollect, s_endDataCollect,
                q_processorData, s_zeroEncoder,
                s_piEnabled, s_setVelLeft, s_setVelRight, s_setVelFlagLeft, s_setVelFlagRight,
                # new
                s_kp, s_ki, s_gainFlag, s_samples)
    )

    task2_motorleft = cotask.Task(
        t_ML_obj.run, name="Left Motor Task", priority=2, period=2, profile=True, trace=False,
        shares=(s_effortLeft, s_enableFlagLeft, s_disableFlagLeft, s_effortFlagLeft,
                s_encoderPosLeft, s_encoderVelLeft, s_zeroEncoder,
                s_piEnabled, s_setVelLeft, s_setVelFlagLeft,
                s_kp, s_ki, s_gainFlag)
    )

    task3_motorright = cotask.Task(
        t_MR_obj.run, name="Right Motor Task", priority=2, period=2, profile=True, trace=False,
        shares=(s_effortRight, s_enableFlagRight, s_disableFlagRight, s_effortFlagRight,
                s_encoderPosRight, s_encoderVelRight, s_zeroEncoder,
                s_piEnabled, s_setVelRight, s_setVelFlagRight,
                s_kp, s_ki, s_gainFlag)
    )

    task4_data = cotask.Task(
        t_DATA_obj.run, name="Data Task", priority=1, period=10, profile=True, trace=False,
        shares=(s_encoderPosLeft, s_encoderPosRight, s_encoderVelLeft, s_encoderVelRight,
                s_startDataCollect, q_processorData, s_endDataCollect,
                s_samples)
    )

    # --- Register tasks ---
    for t in (task1_UI, task2_motorleft, task3_motorright, task4_data):
        cotask.task_list.append(t)
    try:
        task_registry.TASKS.extend([task1_UI, task2_motorleft, task3_motorright, task4_data])
    except Exception:
        pass

    gc.collect()

    try:
        print('Romi main starting; scheduler up (USB 115200).')
    except Exception:
        pass

    while True:
        cotask.task_list.pri_sched()

if __name__ == "__main__":
    start()
