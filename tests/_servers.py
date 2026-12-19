"""Start and stop a fresh pair of llama-server processes (20b + embedder) for the test runners.
Uses the exact command lines from web/server.py so tests and page run the same model setup."""
import os,sys,time,subprocess,importlib.util,urllib.request
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _server_cfg():
    sp=importlib.util.spec_from_file_location('pin0_server_cfg',os.path.join(ROOT,'web','server.py')); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
def _ok(port):
    try: return urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=2).status==200
    except Exception: return False
def start():
    if _ok(8091) or _ok(8092): sys.exit('Ports 8091/8092 are already serving (is the Pin 0 page loaded?). Stop it or wait for idle unload, then rerun.')
    cfg=_server_cfg()
    try:
        free=int(subprocess.run(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits'],capture_output=True,text=True).stdout.split()[0])
        if free<cfg.MINFREE: sys.exit(f'Free VRAM {free} MiB is below PIN0_MIN_FREE_MIB={cfg.MINFREE}.')
    except (FileNotFoundError,IndexError,ValueError): pass
    os.makedirs(os.path.join(ROOT,'logs'),exist_ok=True)
    procs=[subprocess.Popen(c,stdout=open(os.path.join(ROOT,'logs',f'test-{n}.log'),'w'),stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL) for c,n in ((cfg.EMB,'embed'),(cfg.LM,'20b'))]
    t=time.time()
    while time.time()-t<240 and not (_ok(8091) and _ok(8092)): time.sleep(1)
    if not (_ok(8091) and _ok(8092)): stop(procs); sys.exit('Model servers did not come up; see logs/test-*.log')
    return procs
def stop(procs):
    for p in procs: p.terminate()
    for p in procs:
        try: p.wait(20)
        except subprocess.TimeoutExpired: p.kill()
def load_host(path):
    sp=importlib.util.spec_from_file_location('pin0_host',path); h=importlib.util.module_from_spec(sp); sp.loader.exec_module(h); return h
