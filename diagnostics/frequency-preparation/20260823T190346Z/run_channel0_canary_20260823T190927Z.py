#!/usr/bin/env python3
"""One explicitly authorized DG-019 channel-0 canary."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

CHANNEL=0
PULSE_US=1500
DURATION_S=0.5

def now(): return datetime.now(timezone.utc).isoformat()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--backend-root', default='/tmp/dg019-canary')
    args=parser.parse_args()
    if not args.execute:
        raise SystemExit('refusing physical motion without --execute')
    sys.path.insert(0, str(Path(args.backend_root)))
    from dinergate_robot.servo_backend import (  # type: ignore[import-not-found]
        ServoBackendConfig,
        Smbus2Pca9685ServoBackend,
    )
    config=ServoBackendConfig(
        use_mock_hardware=False, enable_servo_output=True,
        channels=(CHANNEL,), neutral_pulse_us=(PULSE_US,),
        min_angle_rad=(-0.25,), max_angle_rad=(0.25,), direction=(1,),
        pca9685_address=0x40, pwm_frequency_hz=50, i2c_bus=1,
        write_retries=3, retry_delay_s=0.05,
    )
    backend=Smbus2Pca9685ServoBackend(
        config.calibrations(), address=config.pca9685_address,
        frequency_hz=config.pwm_frequency_hz, i2c_bus=config.i2c_bus,
        write_retries=config.write_retries, retry_delay_s=config.retry_delay_s,
    )
    report={
        'started_utc': now(),
        'authorized_scope': {'channel':CHANNEL,'pulse_us':PULSE_US,'maximum_duration_s':DURATION_S},
        'motion_started': False,
        'cleanup_attempted': False,
        'cleanup_verified': False,
    }
    caught=None
    try:
        prep=backend.prepare_for_output()
        report['preparation']={
            'controls_written':prep.controls_written,
            'already_ready':prep.already_ready,
            'mode1':f'0x{prep.mode1:02x}', 'mode2':f'0x{prep.mode2:02x}',
            'prescale':f'0x{prep.prescale:02x}',
            'effective_frequency_hz':prep.effective_frequency_hz,
        }
        if prep.controls_written or not prep.already_ready:
            raise RuntimeError('canary requires already-ready controls with zero preparation writes')
        started=time.monotonic()
        backend.write_pulse_us(CHANNEL,PULSE_US)
        report['motion_started']=True
        report['motion_started_utc']=now()
        time.sleep(DURATION_S)
        report['commanded_duration_s']=time.monotonic()-started
    except Exception as exc:
        caught=exc
        report['error']={'type':type(exc).__name__,'message':str(exc)}
    finally:
        report['cleanup_attempted']=True
        try:
            backend.off_channel(CHANNEL)
            read=backend.transport.read_register
            ch0=[read(0x40,0x06+i) for i in range(4)]
            controls=[read(0x40,reg) for reg in (0x00,0x01,0xFE)]
            report['channel0_after_cleanup']=[f'0x{x:02x}' for x in ch0]
            report['controls_after']=[f'0x{x:02x}' for x in controls]
            report['cleanup_verified']=ch0==[0,0,0,0x10]
            report['controls_verified']=controls==[0x20,0x04,0x79]
            if not report['cleanup_verified'] or not report['controls_verified']:
                raise RuntimeError('post-canary register verification failed')
        except Exception as cleanup_exc:
            report['cleanup_error']={'type':type(cleanup_exc).__name__,'message':str(cleanup_exc)}
            if caught is None: caught=cleanup_exc
        finally:
            report['write_log']=[
                {'attempt':attempt,'payload':[f'0x{x:02x}' for x in payload]}
                for attempt,payload in backend.write_log
            ]
            report['finished_utc']=now()
            backend.transport.close()
            print(json.dumps(report,indent=2,sort_keys=True))
    if caught is not None:
        raise caught

if __name__=='__main__': main()
