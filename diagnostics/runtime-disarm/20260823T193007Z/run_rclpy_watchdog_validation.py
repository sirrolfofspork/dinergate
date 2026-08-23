#!/usr/bin/env python3
"""Rail-off DG-020 validation through a real rclpy executor."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

EXPECTED_OFF_WRITES=[
    [0x06,0,0,0,0x10], [0x0A,0,0,0,0x10],
    [0x0E,0,0,0,0x10], [0x12,0,0,0,0x10],
]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--package-root',default='/tmp/dg020-ros')
    args=parser.parse_args()
    if not args.execute:
        raise SystemExit('refusing real ROS watchdog writes without --execute')
    sys.path.insert(0,str(Path(args.package_root)))
    import rclpy  # type: ignore[import-not-found]
    from rclpy.executors import SingleThreadedExecutor  # type: ignore[import-not-found]
    from rclpy.node import Node  # type: ignore[import-not-found]
    from std_msgs.msg import String  # type: ignore[import-not-found]
    from dinergate_robot.servo_controller import ServoController  # type: ignore[import-not-found]

    ros_args=[
        '--ros-args',
        '-p','use_mock_hardware:=false',
        '-p','enable_servo_output:=true',
        '-p','update_timeout_s:=0.25',
        '-p','channels:=[0,1,2,3]',
        '-p','neutral_pulse_us:=[1500,1500,1500,1500]',
        '-p','min_angle_rad:=[-0.25,-0.25,-0.25,-0.25]',
        '-p','max_angle_rad:=[0.25,0.25,0.25,0.25]',
        '-p','direction:=[1,-1,1,-1]',
        '-p','pca9685_address:=64',
        '-p','pwm_frequency_hz:=50',
        '-p','i2c_bus:=1',
    ]
    rclpy.init(args=ros_args)
    controller=None; monitor=None; executor=None
    states=[]
    try:
        controller=ServoController()
        monitor=Node('dg020_state_monitor')
        monitor.create_subscription(String,'/dinergate/servo_state',lambda msg: states.append(msg.data),10)
        executor=SingleThreadedExecutor(); executor.add_node(controller); executor.add_node(monitor)
        started=time.monotonic()
        while time.monotonic()-started < 0.8:
            executor.spin_once(timeout_sec=0.05)
        writes=[payload for _attempt,payload in controller.backend.write_log]
        if writes != EXPECTED_OFF_WRITES:
            raise RuntimeError(f'unexpected ROS watchdog writes: {writes!r}')
        if states.count('timeout_disarmed') != 1:
            raise RuntimeError(f'expected one timeout_disarmed, got {states!r}')
        if 'tracking_hardware' in states or 'tracking_mock' in states:
            raise RuntimeError(f'unexpected target tracking state: {states!r}')
        read=controller.backend.transport.read_register
        controls=[read(0x40,r) for r in (0x00,0x01,0xFE)]
        channels={str(c):[read(0x40,0x06+4*c+i) for i in range(4)] for c in range(16)}
        if controls != [0x20,0x04,0x79]: raise RuntimeError(f'control drift: {controls!r}')
        if any(v != [0,0,0,0x10] for v in channels.values()): raise RuntimeError('channel not FULL_OFF')
        print(json.dumps({
            'timestamp_utc':datetime.now(timezone.utc).isoformat(),
            'external_servo_vplus':'operator-confirmed off before test',
            'spin_duration_s':time.monotonic()-started,
            'target_messages_sent':0,'motion_writes':0,
            'states':states,'timeout_disarmed_count':states.count('timeout_disarmed'),
            'write_log':writes,'timeout_disarmed':controller._timeout_disarmed,
            'fault_disarmed':controller._fault_disarmed,
            'controls':[f'0x{x:02x}' for x in controls],
            'channels':{k:[f'0x{x:02x}' for x in v] for k,v in channels.items()},
        },indent=2,sort_keys=True))
    finally:
        if executor is not None:
            if controller is not None: executor.remove_node(controller)
            if monitor is not None: executor.remove_node(monitor)
        if controller is not None: controller.backend.deinit(); controller.destroy_node()
        if monitor is not None: monitor.destroy_node()
        rclpy.shutdown()

if __name__=='__main__': main()
