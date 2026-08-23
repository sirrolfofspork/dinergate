#!/usr/bin/env python3
"""Rail-off DG-020 watchdog validation using real PCA9685 transport."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock

EXPECTED_OFF_WRITES = [
    [0x06, 0, 0, 0, 0x10],
    [0x0A, 0, 0, 0, 0x10],
    [0x0E, 0, 0, 0, 0x10],
    [0x12, 0, 0, 0, 0x10],
]

class FakeTime:
    def __init__(self, nanoseconds): self.nanoseconds=nanoseconds
    def __sub__(self, other): return SimpleNamespace(nanoseconds=self.nanoseconds-other.nanoseconds)

class FakeClock:
    def __init__(self): self.ns=0
    def now(self): return FakeTime(self.ns)
    def advance(self, seconds): self.ns += int(seconds*1e9)

class Param:
    def __init__(self, value): self.value=value

class Logger:
    def __init__(self): self.messages=[]
    def info(self, message): self.messages.append(['info',message])
    def error(self, message): self.messages.append(['error',message])
    def fatal(self, message): self.messages.append(['fatal',message])

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--package-root',default='/tmp/dg020')
    args=parser.parse_args()
    if not args.execute:
        raise SystemExit('refusing PCA timeout-off writes without --execute')
    root=str(Path(args.package_root)); sys.path.insert(0,root)
    sys.modules['rclpy']=MagicMock()
    rclpy_node=ModuleType('rclpy.node'); rclpy_node.Node=object  # type: ignore[attr-defined]
    sensor_msgs=ModuleType('sensor_msgs.msg'); sensor_msgs.JointState=MagicMock()  # type: ignore[attr-defined]
    std_msgs=ModuleType('std_msgs.msg'); std_msgs.String=MagicMock()  # type: ignore[attr-defined]
    sys.modules['rclpy.node']=rclpy_node
    sys.modules['sensor_msgs.msg']=sensor_msgs
    sys.modules['std_msgs.msg']=std_msgs
    from dinergate_robot.servo_controller import ServoController  # type: ignore[import-not-found]

    values={
        'use_mock_hardware':False,'enable_servo_output':True,'update_timeout_s':0.25,
        'channels':[0,1,2,3],'neutral_pulse_us':[1500]*4,
        'min_angle_rad':[-0.25]*4,'max_angle_rad':[0.25]*4,'direction':[1,-1,1,-1],
        'pca9685_address':0x40,'pwm_frequency_hz':50,'i2c_bus':1,
        'write_retries':3,'retry_delay_s':0.05,
    }
    controller=ServoController.__new__(ServoController)
    logger=Logger(); clock=FakeClock(); states=[]
    controller.get_parameter=lambda name: Param(values[name])
    controller.get_logger=lambda: logger
    controller.get_clock=lambda: clock
    controller.publish_state=lambda value: states.append(value)
    controller._timeout_disarmed=False
    controller._fault_disarmed=False
    controller.last_target=clock.now()
    backend=None
    try:
        backend=controller._build_backend()
        controller.backend=backend
        preparation_writes=[payload for _attempt,payload in backend.write_log]
        if preparation_writes:
            raise RuntimeError(f'expected already-ready preparation, got writes {preparation_writes!r}')
        clock.advance(0.30)
        controller.watchdog()
        writes_after_first=[payload for _attempt,payload in backend.write_log]
        controller.watchdog(); controller.watchdog()
        writes_after_third=[payload for _attempt,payload in backend.write_log]
        if writes_after_first != EXPECTED_OFF_WRITES:
            raise RuntimeError(f'unexpected first-timeout writes: {writes_after_first!r}')
        if writes_after_third != EXPECTED_OFF_WRITES:
            raise RuntimeError(f'repeated watchdog writes detected: {writes_after_third!r}')
        if states != ['timeout_disarmed']:
            raise RuntimeError(f'unexpected state publications: {states!r}')
        read=backend.transport.read_register
        controls=[read(0x40,reg) for reg in (0x00,0x01,0xFE)]
        channels={str(c):[read(0x40,0x06+4*c+i) for i in range(4)] for c in range(16)}
        if controls != [0x20,0x04,0x79]: raise RuntimeError(f'control drift: {controls!r}')
        if any(v != [0,0,0,0x10] for v in channels.values()): raise RuntimeError('channel not FULL_OFF')
        report={
            'timestamp_utc':datetime.now(timezone.utc).isoformat(),
            'external_servo_vplus':'operator-confirmed off before test',
            'target_messages_sent':0,'motion_writes':0,
            'preparation_writes':preparation_writes,
            'watchdog_calls':3,'timeout_off_writes':writes_after_third,
            'states':states,'timeout_disarmed':controller._timeout_disarmed,
            'fault_disarmed':controller._fault_disarmed,
            'controls':[f'0x{x:02x}' for x in controls],
            'channels':{k:[f'0x{x:02x}' for x in v] for k,v in channels.items()},
            'logs':logger.messages,
        }
        print(json.dumps(report,indent=2,sort_keys=True))
    finally:
        if backend is not None: backend.transport.close()

if __name__=='__main__': main()
