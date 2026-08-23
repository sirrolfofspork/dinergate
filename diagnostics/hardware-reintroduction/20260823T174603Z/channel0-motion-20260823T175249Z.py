#!/usr/bin/env python3
"""One explicitly authorized, bounded channel-0 servo motion."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

ADDRESS=0x40
MODE1=0x00
MODE2=0x01
LED0_ON_L=0x06
PRE_SCALE=0xFE
CHANNEL=0
PULSE_US=1500
DURATION_S=0.5
EXPECTED_CONTROLS={'MODE1':0x20,'MODE2':0x04,'PRE_SCALE':0x79}

def now(): return datetime.now(timezone.utc).isoformat()

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--execute',action='store_true')
 parser.add_argument('--backend-root',default='/tmp/dg_motion')
 args=parser.parse_args()
 if not args.execute: raise SystemExit('refusing physical motion without --execute')
 sys.path.insert(0,str(Path(args.backend_root)))
 from dinergate_robot.servo_backend import ServoCalibration,Smbus2Pca9685ServoBackend  # type: ignore[import-not-found]
 backend=Smbus2Pca9685ServoBackend([ServoCalibration(channel=CHANNEL)],address=ADDRESS,frequency_hz=50,i2c_bus=1,write_retries=3,retry_delay_s=0.05)
 report={'started_utc':now(),'authorized_scope':{'channel':CHANNEL,'pulse_us':PULSE_US,'maximum_duration_s':DURATION_S},'motion_started':False,'cleanup_attempted':False,'cleanup_verified':False}
 caught=None
 try:
  read=backend.transport.read_register
  controls={'MODE1':read(ADDRESS,MODE1),'MODE2':read(ADDRESS,MODE2),'PRE_SCALE':read(ADDRESS,PRE_SCALE)}
  channels={f'LED{channel}_{suffix}':read(ADDRESS,LED0_ON_L+4*channel+offset) for channel in range(16) for offset,suffix in enumerate(('ON_L','ON_H','OFF_L','OFF_H'))}
  report['before_controls']={k:f'0x{v:02x}' for k,v in controls.items()}
  if controls!=EXPECTED_CONTROLS: raise RuntimeError(f'control precondition mismatch: {controls!r}')
  expected={f'LED{channel}_{suffix}':(0x10 if suffix=='OFF_H' else 0x00) for channel in range(16) for suffix in ('ON_L','ON_H','OFF_L','OFF_H')}
  if channels!=expected: raise RuntimeError('channel precondition mismatch; all channels must be FULL_OFF')
  started=time.monotonic(); report['motion_started']=True; report['motion_started_utc']=now()
  backend.write_pulse_us(CHANNEL,PULSE_US)
  time.sleep(DURATION_S)
  report['commanded_duration_s']=time.monotonic()-started
 except Exception as exc:
  caught=exc; report['error']={'type':type(exc).__name__,'message':str(exc)}
 finally:
  report['cleanup_attempted']=True
  try:
   backend.off_channel(CHANNEL)
   read=backend.transport.read_register
   ch0=[read(ADDRESS,LED0_ON_L+i) for i in range(4)]
   controls_after={'MODE1':read(ADDRESS,MODE1),'MODE2':read(ADDRESS,MODE2),'PRE_SCALE':read(ADDRESS,PRE_SCALE)}
   report['channel0_after_cleanup']=[f'0x{x:02x}' for x in ch0]
   report['after_controls']={k:f'0x{v:02x}' for k,v in controls_after.items()}
   report['cleanup_verified']=ch0==[0x00,0x00,0x00,0x10]
   report['controls_unchanged']=controls_after==EXPECTED_CONTROLS
   if not report['cleanup_verified']: raise RuntimeError('channel 0 FULL_OFF verification failed')
   if not report['controls_unchanged']: raise RuntimeError('PCA control state changed during motion')
  except Exception as cleanup_exc:
   report['cleanup_error']={'type':type(cleanup_exc).__name__,'message':str(cleanup_exc)}
   if caught is None: caught=cleanup_exc
  finally:
   report['write_log']=[{'attempt':a,'payload':[f'0x{x:02x}' for x in payload]} for a,payload in backend.write_log]
   report['finished_utc']=now(); backend.transport.close(); print(json.dumps(report,indent=2,sort_keys=True))
 if caught is not None: raise caught

if __name__=='__main__': main()
