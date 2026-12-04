"""Run with python3 -I observe.py RT BASE_WORKTREE HEAD_WORKTREE. RT must have fresh base/head runtime dirs. Set CHROME to a headless Chromium executable."""
import concurrent.futures, contextlib, datetime as dt, json, os, re, secrets, shutil, socket, sqlite3, subprocess, sys, time, urllib.request
from pathlib import Path
from threading import Lock

rt, wb, wh = map(lambda p: Path(p).resolve(), sys.argv[1:4]); out = Path(__file__).resolve().parent
assert rt != Path.home() and rt != out and wb != wh
now = time.time
iso = lambda t: dt.datetime.fromtimestamp(t,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
lock = Lock(); processes = []; used_ports = set()
def log(line):
    with lock:
        with (out/'transcript.txt').open('a') as f: print(line, file=f)
    print(line, flush=True)
def port():
    while True:
        with socket.socket() as s: s.bind(('127.0.0.1',0)); p=s.getsockname()[1]
        if p not in used_ports and p != 3773: used_ports.add(p); return p
def until(f, timeout, delay=.15):
    end=now()+timeout
    while now()<end:
        x=f()
        if x: return x
        time.sleep(delay)
    raise TimeoutError(getattr(f,'__name__','check'))
def parallel(fn):
    with concurrent.futures.ThreadPoolExecutor(2) as x: return list(x.map(fn,sides))
def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try: proc.wait(20)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait(10)
    log(f'{iso(now())} stopped PID {proc.pid}, exit {proc.returncode}')
class Side:
    def __init__(self,name,w):
        self.name=name; self.w=w; self.r=rt/name; self.home=self.r/'home'; self.b=self.r/'state'; self.db=self.b/'userdata/statev2.sqlite'; self.workflow=self.r/'workflows'; self.repo=self.r/'slot-project'; self.port=port(); self.webport=port(); self.origin=f'http://127.0.0.1:{self.port}'; self.web=f'http://127.0.0.1:{self.webport}'; self.clipath=str(w/'apps/server/src/bin.ts'); self.node=shutil.which('node'); self.token=secrets.token_hex(28)
        assert self.r.parent==rt and not self.b.exists() and not self.repo.exists()
        self.home.mkdir(parents=True,exist_ok=True); self.workflow.mkdir(); self.b.mkdir(); self.db.parent.mkdir(); self.repo.mkdir(); (self.r/'tmp').mkdir()
        self.env={'HOME':str(self.home),'TMPDIR':str(self.r/'tmp'),'PATH':os.pathsep.join([str(Path(self.node).parent),'/usr/bin','/bin','/usr/sbin','/sbin']), 'TZ':'UTC','LANG':'en_US.UTF-8','LC_ALL':'en_US.UTF-8','CI':'1','DO_NOT_TRACK':'1','E2E_TELEMETRY_DISABLED':'1','T3CODE_ENVIRONMENT_LABEL':'Schedule fixture','T3CODE_ENVIRONMENT_MACHINE_KIND':'laptop','T3CODE_AUTO_BOOTSTRAP_PROJECT_FROM_CWD':'0','T3CODE_WORKFLOWS':str(self.workflow),'T3CODE_DEV_ALLOWED_ORIGINS':self.web,'T3CODE_DEV_AUTH_TOKEN':self.token,'NODE_OPTIONS':'--dns-result-order=ipv4first','CHROME':os.environ['CHROME'],'PLAYWRIGHT_BROWSERS_PATH':os.environ['PLAYWRIGHT_BROWSERS_PATH']}
        providers={a:{'driver':a,'enabled':False} for a in ['codex','claudeAgent','cursor','muse','pi','opencode','antigravity']}; providers['codex']['config']={'binaryPath':'/usr/bin/false'}
        (self.db.parent/'settings.json').write_text(json.dumps({'workflowsEnabled':True,'defaultModelSelection':{'instanceId':'devReplay','model':'command-output'},'providerInstances':providers})); shutil.copy(out/'create-tasks.mjs',w/'scripts/ev48502-create.mjs')
    def msg(self,s): log(f'{iso(now())} {self.name} {s}')
    def run(self,args,cwd=None,timeout=70):
        r=subprocess.run(args,cwd=cwd or self.w,env=self.env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout)
        if r.returncode: raise RuntimeError(self.name+' command failed: '+r.stdout.replace(self.token,'[redacted]')[-1700:])
        return r.stdout
    def spawn(self,args,cwd,env,label):
        with (self.r/(label+'.log')).open('a') as f: p=subprocess.Popen(args,cwd=cwd,env=env,stdout=f,stderr=f,stdin=subprocess.DEVNULL)
        processes.append(p); self.msg(f'spawn {label} PID {p.pid}'); return p
    def start(self,label):
        self.server=self.spawn([self.node,self.clipath,'serve','--base-dir',str(self.b),'--host','127.0.0.1','--port',str(self.port),'--dev-url',self.web,'--no-browser'],self.w,self.env,label)
        def ready():
            if self.server.poll() is not None: raise RuntimeError(f'{label} exited {self.server.returncode}')
            try:
                with urllib.request.urlopen(self.origin+'/.well-known/t3/environment',timeout=1) as resp: return resp.status==200
            except OSError: return False
        until(ready,70); paths=subprocess.check_output(['/usr/sbin/lsof','-a','-p',str(self.server.pid),'-Fn',str(self.db)],text=True); assert 'n'+str(self.db) in paths
        self.msg(f'listening at {self.origin}; lsof verified PID {self.server.pid} has $RT/{self.name}/state/userdata/statev2.sqlite open')
    def prepare(self):
        self.start('initial'); webenv={**self.env,'T3CODE_SINGLE_ORIGIN_DEV':'1','HOST':'127.0.0.1','PORT':str(self.webport),'T3CODE_PORT':str(self.port)}
        self.front=self.spawn([self.node,'--input-type=module','-e',"import {createServer} from 'vite'; const app=await createServer(); await app.listen(); const close=async()=>{await app.close();process.exit(0)}; process.on('SIGTERM',close);"],self.w/'apps/web',webenv,'web')
        self.run(['git','init','-q','-b','main'],self.repo); self.run(['git','-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-q','--allow-empty','-m','Initial fixture'],self.repo)
        result=self.run([self.node,self.clipath,'project','add',str(self.repo),'--title','Slot project','--base-dir',str(self.b)]); self.project=re.search(r'Added project (\S+)',result)[1]; self.msg('created git project via source CLI: '+self.project)
    def connect(self,mode='ro'):
        assert self.db.parent==self.b/'userdata' and self.db.is_file() and not self.db.is_symlink(); c=sqlite3.connect(self.db.as_uri()+'?mode='+mode,uri=True); c.row_factory=sqlite3.Row; return c
    def snapshot(self,label):
        queries={'tasks':'SELECT task_id,title,enabled,model_selection_json,schedule_json,run_count,last_run_at,last_run_status,last_run_error,next_run_at FROM scheduled_tasks ORDER BY title','triggers':'SELECT trigger_id,next_at FROM workflow_triggers ORDER BY trigger_id','workflow_runs':'SELECT run_id,workflow,idempotency_key,status,input_json,result_json,started_at FROM workflow_runs ORDER BY started_at','threads':'SELECT thread_id,title,provider_instance_id,created_at FROM orchestration_v2_projection_threads ORDER BY created_at','dispatch':'SELECT thread_id,run_id,provider_instance_id,status,requested_at,completed_at FROM orchestration_v2_projection_runs ORDER BY requested_at','messages':'SELECT thread_id,role,count(*) AS count FROM orchestration_v2_projection_messages GROUP BY thread_id,role ORDER BY thread_id,role'}
        with contextlib.closing(self.connect()) as c:
            c.execute('BEGIN'); result={k:[dict(r) for r in c.execute(q)] for k,q in queries.items()}
        with (out/(self.name+'-rows.txt')).open('a') as f:
            print(f'\n{iso(now())} {label}',file=f)
            for k,q in queries.items(): print(q+';\n'+json.dumps(result[k],ensure_ascii=False),file=f)
        return result
    def seed(self):
        td=iso(slot)[11:16]; (self.workflow/'record-tick.ts').write_text(f'export default T3.workflow("record-tick", {{ version: 1, payload: T3.Tick, returns: T3.Tick, triggers: [T3.daily("{td}")] }}, input => Effect.succeed(input));\n'); self.run([self.node,'scripts/ev48502-create.mjs',str(self.b),self.origin,self.project,td]);
        def trigger():
            with contextlib.closing(self.connect()) as c: return c.execute('SELECT count(*) FROM workflow_triggers').fetchone()[0]==1
        until(trigger,40); state=self.snapshot('as written by server, before stop'); assert len(state['tasks'])==2 and all(v['next_run_at']==iso(slot) for v in state['tasks']); assert state['triggers'][0]['next_at']==iso(slot) and now()<slot
        stop(self.server); assert now()<slot; self.msg('server stopped before T; simulating downtime only now'); trig=state['triggers'][0]['trigger_id']; yesterday=iso(slot-86400)
        with contextlib.closing(self.connect('rw')) as c, c:
            assert c.execute('UPDATE scheduled_tasks SET next_run_at=?',(yesterday,)).rowcount==2
            assert c.execute("UPDATE scheduled_tasks SET last_run_status='running',last_run_at=? WHERE title='Interrupted check'",(yesterday,)).rowcount==1
            assert c.execute('UPDATE workflow_triggers SET next_at=? WHERE trigger_id=?',(yesterday,trig)).rowcount==1
        self.snapshot('committed offline edits; no other direct database writes')
    def resume(self):
        # Observe recovery in read-only mode. Never block the writer or force a poll.
        def observe():
            with contextlib.closing(self.connect()) as c, (out/(self.name+'-transitions.txt')).open('w') as f:
                prev=None; end=now()+40
                while now()<end:
                    cur=[tuple(x) for x in c.execute('SELECT title,run_count,last_run_status,last_run_error,next_run_at FROM scheduled_tasks ORDER BY title')];
                    if cur!=prev: print(iso(now()),json.dumps(cur),file=f,flush=True); prev=cur
                    time.sleep(.005)
        with concurrent.futures.ThreadPoolExecutor(1) as x:
            monitor=x.submit(observe); assert 180<=now()-slot<300; self.start('restart'); assert now()-slot<300; self.msg(f'restart ready T+{now()-slot:.1f}s'); monitor.result()
        self.snapshot('first post-restart observation'); time.sleep(21); self.snapshot('second observation, 21s later; task poll 5s and workflow sweep 15s'); self.msg('SQL snapshots collected')
    def capture(self):
        for attempt in range(3):
            try:
                text=self.run([self.node,str(out/'capture.mjs'),str(self.w),self.web,str(out),self.name],timeout=175); self.msg(text.strip()); break
            except Exception as e:
                print(str(e).replace(str(rt),'$RT').replace(str(Path.home()),'~')[-1600:],flush=True)
                if attempt==2: raise
                time.sleep(12)
if __name__=='__main__':
    sides=[Side('base',wb),Side('head',wh)]
    try:
        parallel(lambda s:s.prepare()); slot=(int(now())//60+3)*60; log('Real-clock slot T = '+iso(slot)); parallel(lambda s:s.seed()); target=slot+185; log('Holding both stopped until '+iso(target)); time.sleep(max(0,target-now())); parallel(lambda s:s.resume()); parallel(lambda s:s.capture())
    finally:
        for p in reversed(processes):
            if p.poll() is None: stop(p)
        for s in sides:
            for p in (s.port,s.webport):
                with socket.socket() as sock: assert sock.connect_ex(('127.0.0.1',p)) != 0
            s.msg('both loopback ports closed')
