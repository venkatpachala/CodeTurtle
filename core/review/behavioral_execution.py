"""Opt-in scoped Python checks. No host execution or model-authored commands.

An immutable CheckSpec is a proposal until an owner-configured executor admits
it. A same-process receipt attests actual runner work; hashes alone do not.
"""
from __future__ import annotations
import ast
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import uuid
from typing import Literal

from pydantic import Field, model_validator
from core.domain.review_contracts import DomainRecord, ContentHash, NonBlank
from core.domain.finding_verification import Outcome, RequirementReference
from core.review.evidence_transport import digest
from core.verification.pure_contract import direct_call_inputs
from core.input.snapshot import InputError


class CheckLimits(DomainRecord):
    wall_seconds: float = Field(default=5,gt=0,le=30)
    cpu_seconds: int = Field(default=2,ge=1,le=10)
    memory_mb: int = Field(default=256,ge=128,le=512)
    processes: int = Field(default=64,ge=8,le=64)
    output_bytes: int = Field(default=16384,ge=1024,le=65536)
    repetitions: int = Field(default=2,ge=1,le=2)


class CheckSpec(DomainRecord):
    review_id: NonBlank
    hypothesis_id: NonBlank
    claim_fingerprint: ContentHash
    snapshot_id: ContentHash
    base_revision: NonBlank
    head_revision: NonBlank
    target_path: NonBlank
    symbol: NonBlank
    base_file_sha256: ContentHash
    head_file_sha256: ContentHash
    base_operation: tuple[int,int]
    head_operation: tuple[int,int]
    inputs_json: NonBlank
    environment_id: ContentHash | None = None
    expectation_ref: RequirementReference | None = None
    expected: Outcome | None = None
    method: Literal['isolated_python_invocation_v1'] = 'isolated_python_invocation_v1'
    approved_scope: Literal['one_pure_module'] = 'one_pure_module'
    limits: CheckLimits = CheckLimits()
    observation_format: Literal['scoped_python_outcome_v1'] = 'scoped_python_outcome_v1'

    @model_validator(mode='after')
    def supported_shape(self):
        value=json.loads(self.inputs_json)
        if not isinstance(value,dict) or self.inputs_json!=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False) or not all(_inputs(x) for x in value.values()):raise ValueError('noncanonical/unsupported check inputs')
        if any(a<1 or b<a for a,b in (self.base_operation,self.head_operation)):raise ValueError('invalid check operation')
        if not self.symbol.isidentifier() or (self.expected is None)!=(self.expectation_ref is None):raise ValueError('invalid target/expectation identity')
        if self.expected is not None and (self.expected.kind not in ('return_value','raises') or self.expected.property!='result'):
            raise ValueError('unsupported execution expectation scope')
        if self.target_path.startswith('/') or '..' in self.target_path.split('/') or not self.target_path.endswith('.py'):raise ValueError('invalid target path')
        return self

    @property
    def id(self):return 'CHECK-'+digest(self.model_dump(mode='json'))


@dataclass(frozen=True)
class ExpectationGrant:
    """Trusted caller configuration, never a field accepted from model output."""
    requirement_id: str
    source_hash: str
    path: str
    symbol: str
    inputs_json: str
    expected: Outcome


def eligible_function(text,symbol):
    if len(text)>16000:raise ValueError('pure module exceeds check limit')
    tree=ast.parse(text)
    if sum(1 for _ in ast.walk(tree))>1000:raise ValueError('syntax limit')
    funcs={}
    allowed=(ast.Module,ast.FunctionDef,ast.arguments,ast.arg,ast.Return,ast.If,ast.Expr,ast.Pass,
             ast.Compare,ast.Lt,ast.LtE,ast.Gt,ast.GtE,ast.Eq,ast.NotEq,ast.Is,ast.IsNot,
             ast.Name,ast.Load,ast.Constant,ast.Call,ast.Attribute,ast.UnaryOp,ast.Not,ast.USub,
             ast.BinOp,ast.Add,ast.Sub,ast.List,ast.Tuple)
    for node in tree.body:
        if isinstance(node,ast.Expr) and isinstance(node.value,ast.Constant) and isinstance(node.value.value,str):continue
        if not isinstance(node,ast.FunctionDef) or node.name in funcs or node.name in {'len','str','int','bool','list','bytes'}:raise ValueError('module effects or ambiguous definition')
        a=node.args
        if (node.decorator_list or a.defaults or a.kw_defaults or a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or not 1<=len(a.args)<=3):raise ValueError('unsupported definition/dependency')
        params={x.arg for x in a.args}
        for annotation in (node.returns,*(x.annotation for x in a.args)):
            if annotation is not None and not (isinstance(annotation,ast.Name) and annotation.id in {'str','int','bool','list','bytes'}):raise ValueError('unsafe annotation')
        for item in ast.walk(node):
            if not isinstance(item,allowed):raise ValueError('unsupported Python effect/control flow')
            if isinstance(item,ast.FunctionDef) and item is not node:raise ValueError('nested scope')
            if isinstance(item,ast.Constant) and (type(item.value) not in (str,int,bool,type(None)) or isinstance(item.value,str) and len(item.value)>256 or type(item.value) is int and abs(item.value)>1_000_000):raise ValueError('literal limit')
            if isinstance(item,ast.Name) and isinstance(item.ctx,ast.Load) and item.id not in params|{'len','str','int','bool','list','bytes'}:raise ValueError('external name')
            if isinstance(item,ast.Call):
                safe_len=isinstance(item.func,ast.Name) and item.func.id=='len' and 'len' not in params and len(item.args)==1 and not item.keywords
                safe_encode=(isinstance(item.func,ast.Attribute) and item.func.attr=='encode' and isinstance(item.func.value,ast.Name) and item.func.value.id in params and len(item.args)<=1 and not item.keywords and (not item.args or isinstance(item.args[0],ast.Constant) and item.args[0].value in ('utf-8','utf8','UTF-8')))
                if not (safe_len or safe_encode):raise ValueError('unsupported call/dependency')
            if isinstance(item,ast.Attribute) and item.attr!='encode':raise ValueError('dynamic attribute')
        funcs[node.name]=node
    if symbol not in funcs:raise ValueError('target is not unique supported function')
    return funcs[symbol]


def _inputs(value,depth=0):
    if depth>8:return False
    if value is None or type(value) is bool:return True
    if type(value) is int:return abs(value)<=1_000_000
    if type(value) is str:return len(value)<=256
    return type(value) is list and len(value)<=16 and all(_inputs(x,depth+1) for x in value)


_PROBE = r'''import os,json,resource,sys
s=dict(x.split(':',1) for x in open('/proc/self/status').read().splitlines() if ':' in x)
c={'nonroot':os.geteuid()!=0,'caps':int(s['CapEff'].strip(),16)==0,'nnp':s['NoNewPrivs'].strip()=='1','home':not os.path.exists('/home'),'env':set(os.environ)<= {'HOME','PWD','PATH','LANG','LC_CTYPE'},'network':len(open('/proc/net/route').read().splitlines())==1,'cpu':resource.getrlimit(resource.RLIMIT_CPU)[0]<=10,'memory':resource.getrlimit(resource.RLIMIT_AS)[0]<=536870912,'processes':resource.getrlimit(resource.RLIMIT_NPROC)[0]<=64,'pid_namespace':os.readlink('/proc/self/ns/pid')!=HOST_PID_NS}
try:open('/source/module.py','w');c['source_ro']=False
except OSError:c['source_ro']=True
try:open('/escape','w');c['root_ro']=False
except OSError:c['root_ro']=True
open('/tmp/scratch','w').write('ok');c['scratch']=True
print(json.dumps({'checks':c,'python':sys.version}));raise SystemExit(not all(c.values()))'''

_PROCEDURE = r'''import json,sys,hashlib,resource,time
p=json.loads(sys.argv[1]);raw=open('/source/module.py','rb').read()
if hashlib.sha256(raw).hexdigest()!=p['source_sha256']:raise SystemExit(91)
scope={'__builtins__':{'len':len,'str':str,'int':int,'bool':bool,'list':list,'bytes':bytes}}
exec(compile(raw,'/source/module.py','exec'),scope)
started=time.monotonic()
target=scope[p['symbol']];seen={'function':False,'operation':False}
def trace(frame,event,arg):
 if frame.f_code is target.__code__:
  if event=='call':seen['function']=True
  if event=='line' and p['operation'][0]<=frame.f_lineno<=p['operation'][1]:seen['operation']=True
 return trace
sys.settrace(trace)
try:
 value=target(**p['inputs'])
 if type(value) not in (type(None),bool,int,str,list,tuple,bytes):raise SystemExit(92)
 outcome={'kind':'return_value','property':'result','value':repr(value)}
except MemoryError:raise SystemExit(94)
except Exception as error:outcome={'kind':'raises','property':'result','value':type(error).__name__}
sys.settrace(None)
if len(outcome['value'])>120:raise SystemExit(93)
u=resource.getrusage(resource.RUSAGE_SELF)
print(json.dumps({'nonce':p['nonce'],'source_sha256':p['source_sha256'],'inputs':p['inputs'],'symbol':p['symbol'],'outcome':outcome,'python':sys.version,'cpu_seconds':u.ru_utime+u.ru_stime,'peak_rss_kb':u.ru_maxrss,'target_seconds':time.monotonic()-started,'target_reached':seen['function'],'operation_reached':seen['operation']}))'''


class BubblewrapCheckRunner:
    """Explicit approved Linux boundary, reusing the qualified bwrap profile."""
    def __init__(self,limits=CheckLimits(), *, executable='/usr/bin/bwrap', python='/usr/bin/python3'):
        self.limits=CheckLimits.model_validate(limits.model_dump(mode='json'));self.executable=executable;self.python=python;self.qualification=None

    def environment_id(self):
        return digest({'runner_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'python_sha256':hashlib.sha256(Path(self.python).read_bytes()).hexdigest(),
                       'procedure':hashlib.sha256(_PROCEDURE.encode()).hexdigest(),'profile':self.limits.model_dump(mode='json'),'bwrap_sha256':hashlib.sha256(Path(self.executable).read_bytes()).hexdigest()})

    def _invoke(self,source,code,args=(),cancelled=lambda:False):
        from threading import Thread,Event
        started=time.monotonic();process=None;thread=None;result={'status':'unavailable','output':'','cleanup':True,'target_reached':False}
        try:
            if cancelled():return result|{'status':'cancelled','reason':'cancelled_before_launch'}
            with tempfile.TemporaryDirectory(prefix='ct-check-') as tmp:
                root=Path(tmp)/'source';root.mkdir(mode=0o755);(root/'module.py').write_bytes(source)
                lim=self.limits
                argv=['/usr/bin/prlimit',f'--as={lim.memory_mb*1048576}:{lim.memory_mb*1048576}',f'--cpu={lim.cpu_seconds}:{lim.cpu_seconds}','--nofile=64:64',f'--fsize={lim.output_bytes}:{lim.output_bytes}','--core=0:0',self.executable,
                      '--unshare-all','--unshare-user','--die-with-parent','--new-session','--uid','65534','--gid','65534','--cap-drop','ALL','--disable-userns','--assert-userns-disabled','--clearenv','--ro-bind','/usr','/usr','--symlink','usr/bin','/bin','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--ro-bind',str(root),'/source','--proc','/proc','--remount-ro','/proc','--dev','/dev','--size','16777216','--tmpfs','/tmp','--remount-ro','/','--chdir','/tmp','--setenv','HOME','/tmp','--setenv','PATH','/usr/bin:/bin','--setenv','LANG','C.UTF-8','--','/usr/bin/prlimit',f'--nproc={lim.processes}:{lim.processes}','--',self.python,'-I','-S','-B','-c',code,*args]
                if cancelled():return result|{'status':'cancelled','reason':'cancelled_before_launch'}
                process=subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
                data=bytearray();overflow=Event()
                def capture():
                    while chunk:=process.stdout.read(4096):
                        room=lim.output_bytes-len(data);data.extend(chunk[:max(0,room)])
                        if len(chunk)>room:overflow.set()
                thread=Thread(target=capture,daemon=True);thread.start();status=''
                while process.poll() is None:
                    if cancelled():status='cancelled'
                    elif overflow.is_set():status='output_limit'
                    elif time.monotonic()-started>=lim.wall_seconds:status='timed_out'
                    if status:
                        os.killpg(process.pid,signal.SIGKILL);break
                    time.sleep(.01)
                process.wait(timeout=2);thread.join(timeout=2)
                result.update(status=status or ('completed' if process.returncode==0 and not overflow.is_set() else 'infrastructure_failure'),exit_code=process.returncode,output=data.decode(errors='replace'),cleanup=not thread.is_alive())
        except (OSError,subprocess.SubprocessError,ValueError,RuntimeError) as exc:
            result.update(status='unavailable',reason=type(exc).__name__)
        finally:
            if process is not None:
                if process.poll() is None:
                    try:os.killpg(process.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                try:process.wait(timeout=2)
                except subprocess.TimeoutExpired:result['cleanup']=False
                if thread is not None:thread.join(timeout=2)
                result['cleanup']=process.poll() is not None and (thread is None or not thread.is_alive())
        result['wall_seconds']=time.monotonic()-started
        return result

    def qualify(self,*,cancelled=lambda:False):
        # Only trusted boundary checks run here; no target function is executed.
        raw=self._invoke(b'# boundary sentinel\n','HOST_PID_NS='+repr(os.readlink('/proc/self/ns/pid'))+'\n'+_PROBE,cancelled=cancelled)
        try:
            data=json.loads(raw['output']);ok=raw['status']=='completed' and raw['cleanup'] and set(data['checks'])=={'nonroot','caps','nnp','home','env','network','cpu','memory','processes','pid_namespace','source_ro','root_ro','scratch'} and all(x is True for x in data['checks'].values())
        except (ValueError,KeyError):ok=False;data={}
        self.qualification={'qualified':ok,'boundary':raw,'checks':data.get('checks',{}),'python':data.get('python'), 'environment_id':self.environment_id() if ok else None}
        return self.qualification

    def run(self,source,symbol,inputs,*,operation,cancelled=lambda:False):
        if self.qualification is None or not self.qualification['qualified']:return {'status':'unavailable','reason':'isolation_not_qualified','target_reached':False}
        if self.environment_id()!=self.qualification['environment_id']:return {'status':'unavailable','reason':'environment_changed','target_reached':False}
        nonce=uuid.uuid4().hex;payload={'nonce':nonce,'source_sha256':hashlib.sha256(source).hexdigest(),'symbol':symbol,'inputs':inputs,'operation':operation}
        result=self._invoke(source,_PROCEDURE,(json.dumps(payload,sort_keys=True),),cancelled)
        try:
            data=json.loads(result['output'])
            if (result['status']!='completed' or not result['cleanup'] or data['nonce']!=nonce or data['source_sha256']!=payload['source_sha256'] or data['inputs']!=inputs or data['symbol']!=symbol or data['python']!=self.qualification['python'] or not data['target_reached'] or self.environment_id()!=self.qualification['environment_id']):raise ValueError('invocation/environment mismatch')
            Outcome.model_validate(data['outcome']);result.update(data,environment_id=self.qualification['environment_id'])
        except (ValueError,KeyError):
            if result['status']=='completed':result['status']='inconclusive'
            result['target_reached']=False
        return result


_RECEIPTS={}


def validate_execution_receipt(check,claim=None,snapshot_id=None):
    known=_RECEIPTS.get(check.get('receipt_id'))
    if known is None or known!=json.dumps(check,sort_keys=True):raise ValueError('execution receipt unavailable or altered; reexecution required')
    spec=CheckSpec.model_validate(check['spec'])
    if check['check_id']!=spec.id or snapshot_id is not None and spec.snapshot_id!=snapshot_id or claim is not None and spec.claim_fingerprint!=claim.fingerprint:raise ValueError('execution claim/spec mismatch')
    return spec


class BehavioralExecutor:
    """Owner-enabled service. Only this service admits and attests CheckSpecs."""
    def __init__(self,runner,*,allowed_paths,artifact_root,expectations=(),review_id=None,max_checks=1):
        self.runner=runner;self.allowed_paths=frozenset(allowed_paths);self.artifact_root=Path(artifact_root)
        if not 1<=max_checks<=3:raise ValueError('check quota exceeds review bounds')
        self.max_checks=max_checks;self.executions=0
        self.expectations=tuple(expectations);self.review_id=review_id or uuid.uuid4().hex;self._admitted={};self._claims={}

    def admit(self,candidate,view):
        from core.domain.finding_verification import CLAIM_FIELDS,FindingClaim
        claim=FindingClaim(**{k:getattr(candidate,k) for k in CLAIM_FIELDS})
        path=candidate.file
        if candidate.symbol.startswith('_') or path not in self.allowed_paths or not path.endswith('.py') or candidate.execution_path!=[candidate.symbol]:raise ValueError('execution scope unsupported')
        pair={};nodes={}
        for side in ('base','head'):
            blob=view.provider.read(view.snapshot,path,side);text=blob.content.decode('utf-8')
            nodes[side]=eligible_function(text,candidate.symbol);pair[side]=blob
        parameters=tuple(x.arg for x in nodes['head'].args.args)
        if parameters!=tuple(x.arg for x in nodes['base'].args.args):raise ValueError('cross-signature invocation unsupported')
        inputs=direct_call_inputs(candidate.violating_condition,candidate.symbol,parameters)
        if inputs is None or not all(_inputs(x) for x in inputs.values()) or len(json.dumps(inputs))>1000:raise ValueError('unsupported concrete inputs')
        head=nodes['head'];lines=pair['head'].content.decode().splitlines()
        operations=[n for n in ast.walk(head) if isinstance(n,ast.stmt) and n is not head]
        head_operations=[n for n in operations if n.lineno==candidate.start_line and '\n'.join(lines[n.lineno-1:n.end_lineno]).strip()==candidate.existing_code.strip()]
        if len(head_operations)!=1:raise ValueError('operation does not bind a unique exact source statement')
        head_op=head_operations[0]
        base_lines=pair['base'].content.decode().splitlines()
        base_operations=[n for n in ast.walk(nodes['base']) if isinstance(n,ast.stmt) and n is not nodes['base']]
        matching=[n for n in base_operations if '\n'.join(base_lines[n.lineno-1:n.end_lineno]).strip()==candidate.existing_code.strip()]
        if not matching:matching=[n for n in base_operations if type(n) is type(head_op)]
        if len(matching)!=1:raise ValueError('BASE operation mapping is ambiguous')
        base_op=matching[0]
        context=candidate.evidence_context;expected=None;ref=None
        if context is not None and view.intent is not None and context.snapshot_id==view.snapshot.id:
            for grant in self.expectations:
                matching=next((r for r in context.requirements if r.requirement_id==grant.requirement_id and r.source_hash==grant.source_hash and r.snapshot_id==view.snapshot.id and r.source_id==view.intent.source.id),None)
                req=next((r for r in view.intent.items if r.id==grant.requirement_id and path in r.paths and r.acceptance_criterion==candidate.invariant),None)
                if (matching is not None and req is not None and view.intent.source.authority_level=='authoritative' and grant.requirement_id in view.intent.source.trusted_for and view.intent.source.content_hash==grant.source_hash and grant.path==path and grant.symbol==candidate.symbol and grant.inputs_json==json.dumps(inputs,sort_keys=True,separators=(',',':'),ensure_ascii=False)):
                    expected=grant.expected;ref=matching;break
        try:environment_id=self.runner.environment_id()
        except OSError:environment_id=None
        spec=CheckSpec(review_id=self.review_id,hypothesis_id=candidate.hypothesis_id or candidate.candidate_id or claim.fingerprint,claim_fingerprint=claim.fingerprint,
            snapshot_id=view.snapshot.id,base_revision=view.snapshot.revision('base'),head_revision=view.snapshot.revision('head'),target_path=path,symbol=candidate.symbol,
            base_file_sha256=pair['base'].content_sha256,head_file_sha256=pair['head'].content_sha256,
            base_operation=(base_op.lineno,base_op.end_lineno),head_operation=(head_op.lineno,head_op.end_lineno),
            environment_id=environment_id,inputs_json=json.dumps(inputs,sort_keys=True,separators=(',',':'),ensure_ascii=False),expected=expected,expectation_ref=ref,limits=self.runner.limits)
        self._admitted[spec.id]=spec.model_dump_json();self._claims[spec.id]=claim;return spec

    def execute(self,spec,provider,snapshot,*,deadline=None,cancelled=lambda:False):
        spec=CheckSpec.model_validate(spec.model_dump(mode='json'))
        if self._admitted.get(spec.id)!=spec.model_dump_json():raise ValueError('CheckSpec not admitted by owner service')
        if spec.snapshot_id!=snapshot.id or spec.base_revision!=snapshot.revision('base') or spec.head_revision!=snapshot.revision('head'):raise ValueError('stale check snapshot')
        if self.executions>=self.max_checks:raise ValueError('execution check budget exhausted')
        self.executions+=1
        stop_at=min(deadline if deadline is not None else float('inf'),time.monotonic()+spec.limits.wall_seconds*(2*spec.limits.repetitions+1))
        if not isinstance(self.runner,BubblewrapCheckRunner):raise ValueError('unapproved execution boundary')
        if self.runner.limits!=spec.limits:raise ValueError('execution profile differs from admitted CheckSpec')
        try:current_environment=self.runner.environment_id()
        except OSError:current_environment=None
        if current_environment!=spec.environment_id:raise ValueError('execution environment differs from admitted CheckSpec')
        stopped=cancelled() or time.monotonic()>=stop_at
        if self.runner.qualification is None and not stopped:self.runner.qualify(cancelled=lambda:cancelled() or time.monotonic()>=stop_at)
        result={'receipt_id':uuid.uuid4().hex,'check_id':spec.id,'spec':spec.model_dump(mode='json'),'classification':'unavailable','verdict':'unresolved','sides':{'base':[],'head':[]},'reason':'execution unavailable'}
        for side,expected_sha in (() if stopped else (('base',spec.base_file_sha256),('head',spec.head_file_sha256))):
            blob=provider.read(snapshot,spec.target_path,side)
            if blob.content_sha256!=expected_sha:raise ValueError('stale source for CheckSpec')
            observations=[]
            for repetition in range(spec.limits.repetitions):
                observed=self.runner.run(blob.content,spec.symbol,json.loads(spec.inputs_json),operation=spec.base_operation if side=='base' else spec.head_operation,cancelled=lambda:cancelled() or time.monotonic()>=stop_at);observations.append(observed)
                if observed['status']!='completed':break
            result['sides'][side]=observations
            if any(x['status']!='completed' or not x.get('target_reached') for x in observations):break
        base=result['sides'].get('base',[]);head=result['sides'].get('head',[])
        if len(base)==len(head)==spec.limits.repetitions and all(x['status']=='completed' and x.get('target_reached') for x in (*base,*head)):
            signatures={(x['environment_id'],x['python']) for x in (*base,*head)}
            if len(signatures)!=1:result.update(classification='inconclusive',reason='environment mismatch')
            elif any(x['outcome']!=side[0]['outcome'] for side in (base,head) for x in side):result.update(classification='inconclusive',reason='unstable repeated observation')
            else:
                a,b=base[0]['outcome'],head[0]['outcome'];expected=spec.expected.model_dump(mode='json') if spec.expected else None
                classification='preserved_behavior' if a==b else 'behavioral_difference'
                if expected is not None:
                    classification='introduced_failure' if a==expected and b!=expected else 'intentional_repair' if a!=expected and b==expected else 'preserved_expected' if a==b==expected else 'preexisting_failure' if a==b else 'inconclusive'
                result.update(classification=classification,reason='scoped observed outcome comparison',verdict='supported' if classification=='introduced_failure' else 'refuted' if classification in ('intentional_repair','preserved_expected','preexisting_failure') else 'unresolved')
        if result['verdict']=='supported':
            claim=self._claims[spec.id]
            if spec.expected.value!=claim.expected or head[0]['outcome']['value']!=claim.actual:
                result.update(verdict='unresolved',reason='observed transition does not match the exact candidate outcomes')
        if result['verdict']=='supported' and not all(x.get('operation_reached') for x in head):result.update(verdict='unresolved',reason='claimed HEAD operation not reached')
        result['boundary_qualification']=self.runner.qualification
        if stopped:result.update(classification='deferred',reason='cancelled or deadline expired before execution')
        elif (not head or any(x['status']!='completed' for x in (*base,*head))) and any(x.get('target_reached') for x in (*base,*head)):result.update(classification='inconclusive',reason='execution pair incomplete; inspect side-specific infrastructure status')
        # Only actual qualified boundary receipts enter the runtime attestation registry.
        if self.runner.qualification and self.runner.qualification['qualified']:
            _RECEIPTS[result['receipt_id']]=json.dumps(result,sort_keys=True)
        self.artifact_root.mkdir(parents=True,exist_ok=True)
        target=self.artifact_root/(spec.id+'-'+result['receipt_id']+'.json');target.write_text(json.dumps(result,indent=2)+'\n')
        return result
