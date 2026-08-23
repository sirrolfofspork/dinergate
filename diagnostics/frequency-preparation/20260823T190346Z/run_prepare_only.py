#!/usr/bin/env python3
"""Rail-off validation of DG-019 frequency preparation; never commands motion."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

EXPECTED_WRITES = [
    [0x00, 0x10],
    [0xFE, 0x79],
    [0x01, 0x04],
    [0x00, 0x20],
]

def encode(state):
    return {
        'mode1': f'0x{state.mode1:02x}',
        'mode2': f'0x{state.mode2:02x}',
        'prescale': f'0x{state.prescale:02x}',
        'requested_frequency_hz': state.requested_frequency_hz,
        'effective_frequency_hz': state.effective_frequency_hz,
        'controls_written': state.controls_written,
        'already_ready': state.already_ready,
    }

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--backend-root', default='/tmp/dg019')
    args=parser.parse_args()
    if not args.execute:
        raise SystemExit('refusing PCA control writes without --execute')
    sys.path.insert(0, str(Path(args.backend_root)))
    from dinergate_robot.servo_backend import (  # type: ignore[import-not-found]
        ServoBackendConfig,
        Smbus2Pca9685ServoBackend,
    )
    config=ServoBackendConfig(
        use_mock_hardware=False,
        enable_servo_output=True,
        channels=(0,1,2,3),
        neutral_pulse_us=(1500,1500,1500,1500),
        min_angle_rad=(-0.25,-0.25,-0.25,-0.25),
        max_angle_rad=(0.25,0.25,0.25,0.25),
        direction=(1,-1,1,-1),
        pca9685_address=0x40,
        pwm_frequency_hz=50,
        i2c_bus=1,
        write_retries=3,
        retry_delay_s=0.05,
    )
    backend=Smbus2Pca9685ServoBackend(
        config.calibrations(), address=config.pca9685_address,
        frequency_hz=config.pwm_frequency_hz, i2c_bus=config.i2c_bus,
        write_retries=config.write_retries, retry_delay_s=config.retry_delay_s,
    )
    failed=True
    try:
        first=backend.prepare_for_output()
        writes_after_first=[payload for _attempt,payload in backend.write_log]
        if writes_after_first != EXPECTED_WRITES:
            raise RuntimeError(f'unexpected first preparation writes: {writes_after_first!r}')
        second=backend.prepare_for_output()
        writes_after_second=[payload for _attempt,payload in backend.write_log]
        if writes_after_second != EXPECTED_WRITES:
            raise RuntimeError(f'idempotence failure; additional writes: {writes_after_second!r}')
        report={
            'started_utc': datetime.now(timezone.utc).isoformat(),
            'motion_methods_called': 0,
            'channel_writes': 0,
            'first': encode(first),
            'second': encode(second),
            'write_log': [
                {'attempt': attempt, 'payload': [f'0x{x:02x}' for x in payload]}
                for attempt,payload in backend.write_log
            ],
        }
        print(json.dumps(report, indent=2, sort_keys=True))
        failed=False
    finally:
        if failed:
            try:
                backend.all_off()
            finally:
                backend.transport.close()
        else:
            backend.transport.close()

if __name__=='__main__': main()
