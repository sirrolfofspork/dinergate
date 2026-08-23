#!/usr/bin/env python3
"""Restore PCA9685 to 50 Hz without enabling or changing any channel."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

PCA_ADDRESS=0x40
MODE1=0x00
MODE2=0x01
LED0_ON_L=0x06
PRE_SCALE=0xFE
CHANNEL_COUNT=16
EXPECTED_BEFORE={'MODE1':0x11,'MODE2':0x04,'PRE_SCALE':0x1E}
WRITE_PLAN=(
 ('MODE1_SLEEP_FOR_PRESCALE',[MODE1,0x10]),
 ('PRESCALE_50HZ',[PRE_SCALE,0x79]),
 ('MODE2_TOTEM_POLE',[MODE2,0x04]),
 ('MODE1_WAKE_AUTO_INCREMENT',[MODE1,0x20]),
)
EXPECTED_AFTER={'MODE1':0x20,'MODE2':0x04,'PRE_SCALE':0x79}

def utc_now():
 return datetime.now(timezone.utc).isoformat()

def read_controls(transport):
 return {'MODE1':transport.read_register(PCA_ADDRESS,MODE1),'MODE2':transport.read_register(PCA_ADDRESS,MODE2),'PRE_SCALE':transport.read_register(PCA_ADDRESS,PRE_SCALE)}

def read_channels(transport):
 return {f'LED{channel}_{suffix}':transport.read_register(PCA_ADDRESS,LED0_ON_L+4*channel+offset) for channel in range(CHANNEL_COUNT) for offset,suffix in enumerate(('ON_L','ON_H','OFF_L','OFF_H'))}

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--execute',action='store_true',help='required explicit write gate')
 parser.add_argument('--backend-root',default='/tmp/dg_no_motion')
 args=parser.parse_args()
 if not args.execute:
  raise SystemExit('refusing hardware writes without --execute')
 sys.path.insert(0,str(Path(args.backend_root)))
 from dinergate_robot.servo_backend import Smbus2Pca9685Transport  # type: ignore[import-not-found]
 report={'started_utc':utc_now(),'address':'0x40','authorized_register_writes':['MODE1','MODE2','PRE_SCALE'],'channel_writes':0,'write_log':[]}
 transport=Smbus2Pca9685Transport(1)
 try:
  before_controls=read_controls(transport)
  before_channels=read_channels(transport)
  report['before_controls']={k:f'0x{v:02x}' for k,v in before_controls.items()}
  report['before_channels']={k:f'0x{v:02x}' for k,v in before_channels.items()}
  if before_controls!=EXPECTED_BEFORE:
   raise RuntimeError(f'control precondition mismatch: {before_controls!r}')
  expected_channel_values={f'LED{channel}_{suffix}':(0x10 if suffix=='OFF_H' else 0x00) for channel in range(CHANNEL_COUNT) for suffix in ('ON_L','ON_H','OFF_L','OFF_H')}
  if before_channels!=expected_channel_values:
   raise RuntimeError('channel precondition mismatch; every channel must be exactly FULL_OFF before frequency restore')
  for label,payload in WRITE_PLAN:
   transport.write(PCA_ADDRESS,payload)
   report['write_log'].append({'timestamp_utc':utc_now(),'label':label,'payload':[f'0x{x:02x}' for x in payload]})
   if label in ('MODE1_SLEEP_FOR_PRESCALE','MODE1_WAKE_AUTO_INCREMENT'):
    time.sleep(0.005)
  after_controls=read_controls(transport)
  after_channels=read_channels(transport)
  report['after_controls']={k:f'0x{v:02x}' for k,v in after_controls.items()}
  report['after_channels']={k:f'0x{v:02x}' for k,v in after_channels.items()}
  report['controls_match_expected']=after_controls==EXPECTED_AFTER
  report['channels_unchanged']=after_channels==before_channels
  report['estimated_frequency_hz']=25_000_000/(4096*(after_controls['PRE_SCALE']+1))
  if not report['controls_match_expected']:
   raise RuntimeError(f'control verification failed: {after_controls!r}')
  if not report['channels_unchanged']:
   raise RuntimeError('channel registers changed during no-motion frequency restore')
  report['status']='success'
  report['finished_utc']=utc_now()
  print(json.dumps(report,indent=2,sort_keys=True))
 finally:
  transport.close()

if __name__=='__main__':
 main()
