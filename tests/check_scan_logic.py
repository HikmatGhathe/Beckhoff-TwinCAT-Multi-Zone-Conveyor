# Lightweight interpreter of the actual ST source for offline scan tests.
# Not a TwinCAT compiler, runtime, or a full IEC 61131 implementation.
from pathlib import Path
import xml.etree.ElementTree as ET
import re, types, copy
r=Path(__file__).resolve().parents[1] / 'PLC'
G=types.SimpleNamespace(); E={}; funcs={}; declarations={}
for p in (r/'DUTs').glob('*.TcDUT'):
    txt=ET.parse(p).find('.//Declaration').text
    E[p.stem]=types.SimpleNamespace(**{k:int(v) for k,v in re.findall(r'(\w+)\s*:=\s*(\d+)',txt)})
def tokenize(s):
    s=re.sub(r'//[^\n]*','',s); s=re.sub(r'\(\*.*?\*\)','',s,flags=re.S)
    return re.findall(r"'(?:[^']|'')*'|(?:T|UDINT)#\w+|:=|<>|>=|<=|[A-Za-z_]\w*|\d+|[^\s]",s)
def val(t):
    if t.upper()=='TRUE': return 'True'
    if t.upper()=='FALSE': return 'False'
    if t.startswith('T#'):
        m=re.fullmatch(r'T#(\d+)(MS|S)',t); return str(int(m[1])*(1000 if m[2]=='S' else 1))
    if t.startswith('UDINT#'):return t.split('#')[1]
    return t
class Parser:
    def __init__(self,s): self.t=tokenize(s); self.i=0; self.lines=[]; self.temp=0
    def peek(self):return self.t[self.i] if self.i<len(self.t) else ''
    def pop(self):v=self.peek();self.i+=1;return v
    def expect(self,x): assert self.pop()==x,(x,self.t[self.i-6:self.i+6])
    def put(self,d,s): self.lines.append('    '*d+s)
    def expr(self,stop):
        out=[]; depth=0; prev=''
        while self.peek() and not (self.peek() in stop and depth==0):
            v=self.pop(); up=v.upper()
            if v in ['(','[']:depth+=1
            if v in [')',']']:depth-=1
            if up in ['AND','OR','NOT','MOD']: x={'AND':'and','OR':'or','NOT':'not','MOD':'%'}[up]
            elif v=='=':x='=='
            elif v=='<>':x='!='
            elif up in ['TRUE','FALSE'] or v.startswith(('T#','UDINT#')):x=val(v)
            elif re.match(r'[A-Za-z_]\w*$',v) and prev!='.':
                x=('G.' if v.startswith('g_') else '' if v in E else 'S.')+v
            else:x=v
            out.append(x);prev=v
        return ' '.join(out)
    def label(self):
        # CASE label is numeric or Enum.Member, followed by colon
        t=self.t[self.i:self.i+4]; return len(t)>=2 and (t[1]==':' or (len(t)>=4 and t[1]=='.' and t[3]==':'))
    def block(self,d,stops=(),case=False):
        while self.peek() and self.peek() not in stops and not(case and self.label()):self.statement(d)
    def statement(self,d):
        v=self.peek()
        if v=='IF':
            self.pop(); e=self.expr({'THEN'});self.expect('THEN');self.put(d,'if '+e+':');self.block(d+1,('ELSIF','ELSE','END_IF'))
            while self.peek()=='ELSIF':
                self.pop();e=self.expr({'THEN'});self.expect('THEN');self.put(d,'elif '+e+':');self.block(d+1,('ELSIF','ELSE','END_IF'))
            if self.peek()=='ELSE':self.pop();self.put(d,'else:');self.block(d+1,('END_IF',))
            self.expect('END_IF');self.expect(';')
        elif v=='CASE':
            self.pop();e=self.expr({'OF'});self.expect('OF');self.temp+=1; name=f'_case{self.temp}';self.put(d,f'{name} = {e}');first=True
            while self.peek() not in ('ELSE','END_CASE'):
                assert self.label(),self.t[self.i:self.i+8]
                e=self.expr({':'});self.expect(':');self.put(d,('if ' if first else 'elif ')+name+' == '+e+':');first=False
                self.block(d+1,('ELSE','END_CASE'),case=True)
            if self.peek()=='ELSE':self.pop();self.put(d,'else:');self.block(d+1,('END_CASE',))
            self.expect('END_CASE');self.expect(';')
        elif v=='FOR':
            self.pop(); var=self.expr({':='});self.expect(':=');a=self.expr({'TO'});self.expect('TO');b=self.expr({'DO'});self.expect('DO');self.put(d,f'for {var} in range({a}, ({b})+1):');self.block(d+1,('END_FOR',));self.expect('END_FOR');self.expect(';')
        else:
            # target variable (possibly array) or FB call
            a=self.expr({':=','('});
            if self.peek()==':=':
                self.pop();e=self.expr({';'});self.expect(';');self.put(d,a+' = '+e)
            else:
                self.expect('(');args=[]
                while self.peek()!=')':
                    name=self.pop();self.expect(':=');e=self.expr({',',')'});args.append(name+'='+e)
                    if self.peek()==',':self.pop()
                    else:break
                self.expect(')');self.expect(';');self.put(d,a+'('+','.join(args)+')')
    def compile(self,name):
        self.block(1); assert self.i==len(self.t),(name,self.t[self.i:]); s='def run(S):\n'+'\n'.join(self.lines)+'\n';ns={'G':G,**E};exec(s,ns);return ns['run']
class TON:
    def __init__(self):self.Q=False;self.ET=0;self.on=False
    def __call__(self,IN,PT):
        if not IN:self.ET=0;self.Q=False;self.on=False
        else:
            if self.on:self.ET=min(self.ET+10,PT)
            self.on=True;self.Q=self.ET>=PT
class FB:
    def __init__(self,name):
        self.name=name;self.run=funcs[name]
        init(self,declarations[name])
    def __call__(self,**kw):
        for k,v in kw.items():assert hasattr(self,k),(self.name,k);setattr(self,k,v)
        self.run(self)
def default(typ):
    if typ=='BOOL':return False
    if typ in ('INT','UDINT','TIME'):return 0
    if typ.startswith('STRING'):return ''
    if typ in E:return 0
    if typ=='TON':return TON()
    if typ in funcs:return FB(typ)
    a=re.fullmatch(r'ARRAY\[(\d+)\.\.(\d+)\] OF (.+)',typ)
    if a:return {i:default(a[3]) for i in range(int(a[1]),int(a[2])+1)}
    raise ValueError(typ)
def init(obj,decl):
    decl=re.sub(r'//[^\n]*','',decl)
    for k,t,i in re.findall(r'^\s*(\w+)\s*:\s*([^;:=]+?)(?:\s*:=\s*([^;]+))?;',decl,re.M):
        t=t.strip(); v=default(t) if not i else eval(val(i.strip()),E); setattr(obj,k,v)
for p in (r/'POUs').glob('*.TcPOU'):
    el=ET.parse(p);declarations[p.stem]=el.find('.//Declaration').text;funcs[p.stem]=Parser(el.find('.//ST').text).compile(p.stem)
gvl=ET.parse(r/'GVLs/GVL_IO.TcGVL').find('.//Declaration').text

def fresh():
    G.__dict__.clear();init(G,gvl);return FB('MAIN')
def scans(m,n):
    for _ in range(n):m(); assert 0<=G.g_nSimActivePackages<=3 and 0<=G.g_nSimPendingPackages<=8

def pulse(m,**kwargs):
    for k,v in kwargs.items():setattr(G,k,v)
    scans(m,2)

def counts():return G.g_uSortedA,G.g_uSortedB,G.g_uSortedReject
m=fresh();pulse(m,g_xStart=True)
for route in ['g_xRouteAButton','g_xRouteBButton','g_xRouteRejectButton']:
    pulse(m,**{route:True,'g_xSimCreateObject':True})
max_active=0
for _ in range(2000):
    scans(m,1);max_active=max(max_active,G.g_nSimActivePackages)
    ids=[v for v in G.g_aSimPackageId.values() if v];assert len(ids)==len(set(ids))
assert counts()==(1,1,1),(counts(),G.g_nSimActivePackages,G.g_nSimPendingPackages)
assert max_active==3,max_active
print('PASS: three active zones; queued A/B/reject -> 1/1/1; unique IDs')
m=fresh();pulse(m,g_xStart=True);G.g_xSimAutoFeed=True
max_active=0
for _ in range(3500):
    scans(m,1);max_active=max(max_active,G.g_nSimActivePackages)
assert max_active==3 and min(counts())>=2,(max_active,counts())
G.g_xSimAutoFeed=False;scans(m,1800);assert G.g_nSimActivePackages==0 and G.g_nSimPendingPackages==0
print('PASS: automatic A/B/reject stream, reaches three active, drains when disabled:',counts())
m=fresh();pulse(m,g_xStart=True);pulse(m,g_xSimCreateObject=True);scans(m,120);pulse(m,g_xStop=True);before=copy.deepcopy(G.g_aSimPackageId);scans(m,700);assert G.g_aSimPackageId==before and counts()==(0,0,0);pulse(m,g_xStart=True);scans(m,1500);assert counts()==(1,0,0)
print('PASS: STOP pauses, START resumes same package')
m=fresh();pulse(m,g_xStart=True);pulse(m,g_xSimCreateObject=True);G.g_xSimJamActive=True;scans(m,800);assert G.g_nSimActivePackages==1 and counts()==(0,0,0) and G.g_xAlarmJam;G.g_xSimJamActive=False;scans(m,1500);assert counts()==(1,0,0)
print('PASS: jam blocks transfer, clearing resumes')
m=fresh();pulse(m,g_xStart=True);G.g_xSimSensorFailureActive=True;pulse(m,g_xSimCreateObject=True);scans(m,600);assert G.g_xSystemFault and not G.g_xSystemRunning;pulse(m,g_xReset=True);assert not G.g_xSystemFault and G.g_nSimActivePackages==0 and not G.g_xSimSensorFailureActive
print('PASS: sensor failure causes timeout; RESET clears fault, packages and counters')
m=fresh();pulse(m,g_xStart=True);G.g_xSimJamActive=True
for _ in range(11):pulse(m,g_xSimCreateObject=True)
assert G.g_nSimPendingPackages==8 and G.g_uSimQueueFull==2,(G.g_nSimPendingPackages,G.g_uSimQueueFull)
print('PASS: bounded queue, excess requests counted')
m=fresh();pulse(m,g_xSelectManualButton=True);G.g_xManualZone2Run=True;scans(m,3);assert G.g_xDO_Zone2Motor and not G.g_xDO_Zone1Motor;G.g_xManualZone2Run=False;scans(m,3);assert not G.g_xDO_Zone2Motor
print('PASS: manual motor jog')
