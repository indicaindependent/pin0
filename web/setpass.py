#!/usr/bin/env python3
"""The operator sets the Pin 0 page passphrase here. Prompts twice (nothing echoes, nothing enters shell history); stores only a scrypt hash."""
import os,sys,getpass
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import server
a=getpass.getpass('New passphrase (16+ characters): '); b=getpass.getpass('Again: ')
if a!=b: raise SystemExit('Does not match. Nothing stored.')
server.store_pass(a); print('Stored (hash only):',server.PASSF(),'. All open sessions are logged out.')
