"""Advanced diagnostics: no changes to routing, wireless, modem state or fan control."""
import os, re, time, json, stat, math, ipaddress, csv, subprocess, shutil, fcntl
from pathlib import Path
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import bpi_health_core as h

CONFIG=Path('/etc/bpi-health-advanced.json')
SECRETS=Path('/etc/bpi-health-notify.json')
AT_CONFIG=Path('/etc/bpi-health-at.json')
DEFAULT=dict(probe_wans=[],probe_targets=['1.1.1.1','9.9.9.9'],probe_interval=60,
             loss_warn=50,latency_warn_ms=150,probe_alarm_samples=3,
             nvme_mount='',wifi_detail=True,mm_detail=True)
DEFAULT_NOTIFY=dict(telegram_token='',telegram_chat='',email_to='',minimum_level='critical',recoveries=True)
DEFAULT_AT=dict(port='',interval=120)
def validate(c):
    if not isinstance(c,dict) or set(c)!=set(DEFAULT):raise ValueError('Configurazione avanzata incompleta')
    w=c['probe_wans'];t=c['probe_targets']
    if not isinstance(w,list) or len(w)>4 or not all(h.ifname(x) for x in w) or len(set(w))!=len(w):raise ValueError('Massimo 4 WAN logiche distinte')
    if not isinstance(t,list) or not 1<=len(t)<=3 or not all(isinstance(x,str) for x in t):raise ValueError('Da 1 a 3 indirizzi IPv4')
    try:
        ips=[ipaddress.IPv4Address(x) for x in t]
        if len(set(ips))!=len(ips) or any(x.is_multicast or x.is_loopback or x.is_unspecified or x.is_link_local or x.is_reserved or int(x)==0xffffffff for x in ips):raise ValueError()
    except ValueError:raise ValueError('Target IPv4 unicast distinti richiesti')
    for k,lo,hi in [('probe_interval',30,300),('loss_warn',1,100),('latency_warn_ms',10,5000),('probe_alarm_samples',2,10)]:
        if type(c[k]) is not int or not lo<=c[k]<=hi:raise ValueError(k+': valore fuori intervallo')
    for k in ('wifi_detail','mm_detail'):
        if type(c[k]) is not bool:raise ValueError(k+': booleano richiesto')
    m=c['nvme_mount']
    if not isinstance(m,str) or (m and (not re.fullmatch(r'/(?:mnt|media)/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*',m) or len(m)>120)):raise ValueError('Mount NVMe: percorso assoluto sotto /mnt o /media')
    return dict(c)
def config():return validate(h.read_json(CONFIG,16384))
def read_private(path,default):
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    except FileNotFoundError:return dict(default)
    with os.fdopen(fd) as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.geteuid() or s.st_mode&0o077:raise ValueError('Configurazione privata non sicura')
        raw=f.read(16385)
    if len(raw)>16384:raise ValueError('Configurazione privata troppo grande')
    v=json.loads(raw)
    if not isinstance(v,dict) or set(v)!=set(default):raise ValueError('Configurazione privata incompleta')
    return v
def notify_config():
    c=read_private(SECRETS,DEFAULT_NOTIFY)
    tok,chat,mail=c['telegram_token'],c['telegram_chat'],c['email_to']
    if not all(isinstance(x,str) for x in (tok,chat,mail)):raise ValueError('Credenziali non valide')
    if bool(tok)!=bool(chat) or (tok and not re.fullmatch(r'\d{5,20}:[A-Za-z0-9_-]{20,100}',tok)) or (chat and not re.fullmatch(r'-?\d{1,20}|@[A-Za-z0-9_]{5,64}',chat)):raise ValueError('Telegram non configurato correttamente')
    if mail and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+%-]{0,80}@[A-Za-z0-9.-]{1,120}\.[A-Za-z]{2,20}',mail):raise ValueError('Email non valida')
    if c['minimum_level'] not in ('critical','warning') or type(c['recoveries']) is not bool:raise ValueError('Politica notifiche non valida')
    return c
def at_config():
    c=read_private(AT_CONFIG,DEFAULT_AT)
    if not isinstance(c['port'],str) or (c['port'] and not re.fullmatch(r'/dev/tty(?:USB|ACM)\d{1,3}',c['port'])):raise ValueError('Porta AT non valida')
    if type(c['interval']) is not int or not 120<=c['interval']<=1800:raise ValueError('Intervallo AT 120–1800 secondi')
    return c

def parse_ping(raw):
    a=re.search(r'(\d+) packets transmitted,\s*(\d+) (?:packets )?received',raw)
    if not a:return None
    sent,recv=map(int,a.groups())
    if not 1<=sent<=3 or not 0<=recv<=sent:return None
    times=[float(x) for x in re.findall(r'\btime[=<]([0-9.]+)\s*ms',raw) if h.finite(float(x),0,10000)]
    avg=round(sum(times)/len(times),2) if times else None
    # Mean consecutive RTT difference, not one-way delay variation.
    jitter=round(sum(abs(a-b) for a,b in zip(times,times[1:]))/(len(times)-1),2) if len(times)>1 else None
    return dict(sent=sent,received=recv,loss_pct=round(100*(sent-recv)/sent,1),rtt_ms=avg,jitter_ms=jitter)
def probe_one(dev,target):
    if not h.ifname(dev) or not shutil.which('ping') or not shutil.which('ip'):return dict(target=target,state='non disponibile')
    route=h.command('ip','-4','route','get',target,'oif',dev,timeout=3)
    if not re.search(r'(?:^|\s)dev\s+'+re.escape(dev)+r'(?:\s|$)',route):return dict(target=target,state='nessuna route verificata')
    try:
        p=subprocess.run(['ping','-I',dev,'-c','3','-W','2',target],capture_output=True,text=True,errors='replace',timeout=10)
        d=parse_ping(p.stdout)
        if d:return dict(d,target=target,state='misurato')
    except (OSError,subprocess.SubprocessError):pass
    return dict(target=target,state='errore ping')
def wan_probe(item,targets):
    name=item['name'];dev=item.get('device','')
    out=dict(name=name,device=dev,state='non disponibile',targets=[],loss_pct=None,rtt_ms=None,jitter_ms=None)
    if not item.get('up') or not dev:out['state']='interfaccia non attiva';return out
    # Concurrent targets, bounded by configured max; never fallback to an unbound probe.
    with ThreadPoolExecutor(max_workers=3) as pool:
        out['targets']=list(pool.map(lambda target:probe_one(dev,target),targets))
    data=[x for x in out['targets'] if x.get('state')=='misurato']
    if not data:return out
    sent=sum(x['sent'] for x in data);received=sum(x['received'] for x in data)
    out.update(loss_pct=round(100*(sent-received)/sent,1),state='risponde' if received else 'nessuna risposta ICMP')
    for k in ('rtt_ms','jitter_ms'):
        vals=[x[k] for x in data if h.finite(x.get(k))]
        if vals:out[k]=round(sum(vals)/len(vals),2)
    if len(data)<len(targets):out['state']+=' (parziale)'
    return out
def routes():
    raw=h.command('ip','-4','route','show','default',timeout=3)
    return [h.txt(x,180) for x in raw.splitlines()[:12] if x.startswith('default ')]
def mwan():
    if not shutil.which('mwan3'):return {'available':False,'interfaces':[],'policies':[]}
    raw=h.command('mwan3','status',timeout=5);out=[];policies=[];section=''
    for line in raw.splitlines()[:200]:
        s=line.strip()
        if 'Interface status:' in s:section='if';continue
        if 'policies:' in s.lower() and 'ipv4' in s.lower():section='policy';continue
        if s.endswith(':') and not line.startswith((' ','\t')):section='';continue
        if section=='if' and s.startswith('interface '):out.append(h.txt(s,180))
        if section=='policy' and s:policies.append(h.txt(s,160))
    return dict(available=bool(raw),interfaces=out[:16],policies=policies[:30])
def wan(c):
    nd=h.network();items={x['name']:x for x in nd['interfaces']}
    def job(name):
        if not nd['available']:return dict(name=name,device='',state='netifd indisponibile',targets=[])
        item=items.get(name,dict(name=name,up=False));dev=item.get('device','')
        if dev and sum(items.get(n,{}).get('device')==dev for n in c['probe_wans'])>1:
            return dict(name=name,device=dev,state='device condiviso: WAN non distinguibili',targets=[])
        return wan_probe(item,c['probe_targets'])
    with ThreadPoolExecutor(max_workers=4) as pool:
        p=list(pool.map(job,c['probe_wans']))
    return dict(probes=p,default_routes=routes(),mwan3=mwan(),interval=c['probe_interval'],targets=c['probe_targets'])

def parse_iw(info,sta):
    links=sorted(set(int(x) for x in re.findall(r'^\s*(?:link(?:\s+ID)?\s+)(\d+)\s*:',info+'\n'+sta,re.M|re.I) if int(x)<16))
    widths=[int(x) for x in re.findall(r'width:\s*(\d+)\s*MHz',info)]
    blocks=re.split(r'^Station\s+[^\n]+',sta,flags=re.M)[1:]
    def avg(pattern):
        vals=[float(x) for x in re.findall(pattern,sta,re.M) if h.finite(float(x),-140,100000)]
        return round(sum(vals)/len(vals),1) if vals else None
    def total(label):
        vals=[int(x) for x in re.findall(r'^\s*'+label+r':\s*(\d+)\s*$',sta,re.M)]
        return sum(vals) if vals else None
    return dict(link_ids=links,channel_widths=widths[:16],eht_reported=bool(re.search(r'\bEHT\b|EHT-MCS',info+'\n'+sta)),
        station_records=len(blocks),mean_signal_dbm=avg(r'^\s*signal:\s*(-?\d+)\s*dBm'),
        mean_tx_phy_mbps=avg(r'^\s*tx bitrate:\s*([0-9.]+)\s*MBit/s'),
        mean_rx_phy_mbps=avg(r'^\s*rx bitrate:\s*([0-9.]+)\s*MBit/s'),
        tx_retries=total('tx retries'),tx_failed=total('tx failed'))
def wifi_detail():
    raw=h.command('iw','dev',timeout=3)
    devs=list(dict.fromkeys(x for x in re.findall(r'^\s*Interface\s+(\S+)',raw,re.M) if h.ifname(x)))[:12]
    def get(dev):
        info=h.command('iw','dev',dev,'info',timeout=3)
        sta=h.command('iw','dev',dev,'station','dump',timeout=4)
        return dict(device=dev,available=bool(info),**parse_iw(info,sta))
    with ThreadPoolExecutor(max_workers=3) as pool:out=list(pool.map(get,devs))
    return dict(available=bool(raw),interfaces=out)
def mm_details(cfg):
    ids=re.findall(r'/Modem/(\d+)',h.command('mmcli','-L',timeout=3))
    mid=ids[0] if len(ids)==1 and cfg['mm_id']=='auto' else cfg['mm_id']
    if mid not in ids:return dict(available=False)
    m=h.decode(h.command('mmcli','-m',mid,'-J',timeout=4))
    if not isinstance(m,dict):return dict(available=False)
    g=m.get('modem',{}).get('generic',{})
    def val(k):
        x=g.get(k)
        if isinstance(x,list):return ', '.join(h.txt(v,40) for v in x[:20])
        if isinstance(x,dict):return ', '.join(h.txt(v,50) for v in x.values() if isinstance(v,(str,int)) )[:200]
        return h.txt(x,160)
    return dict(available=True,**{k.replace('-','_'):val(k) for k in ('manufacturer','model','revision','state','access-technologies','current-bands','current-modes')})

def rows_at(raw,tag):
    for line in raw.splitlines():
        if line.strip().startswith(tag+':'):
            try:yield [h.txt(x.strip().strip('"'),60) for x in next(csv.reader([line.split(':',1)[1]],skipinitialspace=True))][:32]
            except (csv.Error,StopIteration):continue
def parse_at(qeng,qca,ims):
    cells=[];state='';ca=[]
    # Quectel RM5xxQ manual: layout depends on RAT; retain only whitelisted fields.
    for p in rows_at(qeng,'+QENG'):
        if not p:continue
        if p[0]=='servingcell':
            state=p[1] if len(p)>1 else ''
            p=p[2:]
        if not p:continue
        rat=p[0];v=p[1:]
        names={'NR5G-SA':('duplex','mcc','mnc','cell_id','pci','tac','arfcn','band','bandwidth_code','rsrp','rsrq','sinr'),
               'LTE':('duplex','mcc','mnc','cell_id','pci','arfcn','band','ul_bw_code','dl_bw_code','tac','rsrp','rsrq','rssi','sinr_code'),
               'NR5G-NSA':('mcc','mnc','pci','rsrp','sinr','rsrq','arfcn','band')}.get(rat)
        if names and len(v)>=len(names):cells.append(dict(rat=rat,**dict(zip(names,v))))
    for p in rows_at(qca,'+QCAINFO'):
        if len(p)>=4 and p[0] in ('PCC','SCC','SCC1','SCC2','SCC3','SCC4','SCC5','SCC6','SCC7','SCC8'):
            ca.append(dict(role=p[0],arfcn=p[1],bandwidth_code=p[2],band=p[3]))
    im=next((x for x in rows_at(ims,'+QCFG') if len(x)>=3 and x[0]=='ims'),[])
    return dict(available=bool(cells or ca or im),state=state,cells=cells[:4],carriers=ca[:12],
                ims_enabled=im[1] if im else '',ims_status_code=im[2] if im else '')
def port_owned(port):
    # Best-effort ownership guard. No guarantee against a third-party opener after this check.
    target=os.stat(port).st_rdev
    for p in Path('/proc').glob('[0-9]*/fd'):
        try:
            for fd in p.iterdir():
                try:
                    s=fd.stat()
                    if stat.S_ISCHR(s.st_mode) and s.st_rdev==target:return True
                except OSError:continue
        except OSError:continue
    return False
def at_details():
    c=at_config();port=c['port']
    if not port:return {'available':False,'reason':'AT disattivato','interval':c['interval']}
    if not shutil.which('sms_tool') or not Path(port).is_char_device():return {'available':False,'reason':'Porta o sms_tool assente','interval':c['interval']}
    # Check MM independent of mmcli availability; do not touch ports if it owns modem.
    for proc in Path('/proc').glob('[0-9]*/comm'):
        if h.read(proc,64).lower()=='modemmanager':return {'available':False,'reason':'ModemManager attivo','interval':c['interval']}
    with open(h.RUN/'at.lock','a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:return {'available':False,'reason':'Diagnostica AT occupata','interval':c['interval']}
        data=[]
        for cmd in ('AT+QENG="servingcell"','AT+QCAINFO','AT+QCFG="ims"'):
            if port_owned(port):return {'available':False,'reason':'Porta AT in uso','interval':c['interval']}
            data.append(h.command('sms_tool','-d',port,'at',cmd,timeout=8))
    return dict(parse_at(*data),interval=c['interval'],reason='Dati AT opzionali; formato dipendente dal firmware')

# Persistent store: open the exact mounted filesystem before any mkdir/write, then use
# directory descriptors. An unmount cannot redirect subsequent writes to the SD.
DAY_RE=re.compile(r'\d{4}-\d{2}-\d{2}\.jsonl\Z')
@contextmanager
def nvme_dir(mount,create=False):
    if not mount:raise ValueError('Storico persistente disattivato')
    match=None
    for line in h.read('/proc/mounts').splitlines():
        p=line.split()
        if len(p)>=4 and p[1]==mount and re.fullmatch(r'/dev/nvme\d+n\d+(?:p\d+)?',p[0]) and p[2] in ('ext4','f2fs','xfs') and 'rw' in p[3].split(','):match=p[0];break
    if not match or os.path.realpath(mount)!=mount:raise ValueError('Mount NVMe non trovato o non supportato')
    fd=os.open(mount,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        sd=os.stat(match)
        if not stat.S_ISBLK(sd.st_mode) or os.fstat(fd).st_dev!=sd.st_rdev:raise ValueError('Mount non verificato')
        if create:
            try:os.mkdir('bpi-health',0o700,dir_fd=fd)
            except FileExistsError:pass
        dd=os.open('bpi-health',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
        try:
            s=os.fstat(dd)
            if s.st_dev!=sd.st_rdev or s.st_uid!=os.geteuid() or s.st_mode&0o077:raise ValueError('Directory storico non sicura')
            yield dd
        finally:os.close(dd)
    finally:os.close(fd)
def day_name(t):return time.strftime('%Y-%m-%d.jsonl',time.gmtime(t))
def read_day(dd,name):
    try:fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dd)
    except FileNotFoundError:return []
    with os.fdopen(fd) as f:
        s=os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.geteuid() or s.st_mode&0o077 or s.st_size>4*1024*1024:return []
        out=[]
        for line in f:
            if len(line)>32768:continue
            d=h.decode(line)
            if isinstance(d,dict) and h.finite(d.get('t'),0) and isinstance(d.get('v'),dict):out.append(d)
            if len(out)>=300:break
        return out
def _persist(c,now):
    if not c['nvme_mount']:return dict(state='disattivato')
    end=int(now//300*300)
    # Write only a completed 5-minute bucket from actual recent RAM samples.
    rows=[r for r in h.load_history(now) if end-300<=r['t']<end]
    with nvme_dir(c['nvme_mount'],True) as dd:
        name=day_name(end-300)
        old=read_day(dd,name)
        if rows and (not old or old[-1]['t']<end-300):
            if len(old)>=288:raise ValueError('Limite campioni giornalieri')
            ag=defaultdict(list)
            for r in rows:
                for k,v in r['v'].items():
                    if isinstance(k,str) and h.KEY_RE.fullmatch(k) and h.finite(v):ag[k].append(v)
            result={'t':end-300,'v':{k:round(sum(v)/len(v),3) for k,v in list(ag.items())[:180]}}
            fd=os.open(name,os.O_WRONLY|os.O_APPEND|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600,dir_fd=dd)
            with os.fdopen(fd,'a') as f:
                s=os.fstat(f.fileno())
                if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.geteuid() or s.st_mode&0o077 or s.st_size>4*1024*1024-32768:raise ValueError('File storico non sicuro')
                f.write(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')
        cutoff=day_name(now-30*86400)
        for n in os.listdir(dd):
            if DAY_RE.fullmatch(n) and n<cutoff:
                s=os.stat(n,dir_fd=dd,follow_symlinks=False)
                if stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid():os.unlink(n,dir_fd=dd)
        return dict(state='attivo',mount=c['nvme_mount'],sample_seconds=300,retention_days=30)
def persist(c,now):
    try:return _persist(c,now)
    except (ValueError,OSError) as exc:return dict(state=h.txt(str(exc),150) if isinstance(exc,ValueError) else 'NVMe non accessibile; nessuna scrittura su SD')
def long_history(hours,keys):
    if type(hours) is not int or hours not in (168,720):raise ValueError('Intervallo non valido')
    if not isinstance(keys,list) or not 1<=len(keys)<=4 or not all(isinstance(k,str) and h.KEY_RE.fullmatch(k) for k in keys) or len(set(keys))!=len(keys):raise ValueError('Selezionare 1–4 serie')
    c=config();now=time.time();start=now-hours*3600;width=math.ceil(hours*3600/240/300)*300
    bins={};available=set()
    with nvme_dir(c['nvme_mount']) as dd:
        for i in range(math.ceil(hours/24)+1):
            for r in read_day(dd,day_name(now-i*86400)):
                if not start<=r['t']<=now:continue
                b=bins.setdefault(int(r['t']//width*width),[[] for _ in keys])
                for k,v in r['v'].items():
                    if isinstance(k,str) and h.KEY_RE.fullmatch(k) and h.finite(v):available.add(k)
                for j,k in enumerate(keys):
                    x=r['v'].get(k)
                    if h.finite(x):b[j].append(x)
    return dict(series=keys,available=sorted(available)[:150],data=[[t]+[round(sum(v)/len(v),3) if v else None for v in b] for t,b in sorted(bins.items())][-241:],
        bucket_seconds=width,sample_seconds=300,persistent=True)

def send(c,message):
    result={}
    if c['telegram_token']:
        try:
            import ssl, urllib.request, urllib.parse
            class NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self,*args,**kwargs):return None
            url='https://api.telegram.org/bot'+c['telegram_token']+'/sendMessage'
            body=urllib.parse.urlencode(dict(chat_id=c['telegram_chat'],text=message)).encode()
            opener=urllib.request.build_opener(NoRedirect(),urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
            with opener.open(urllib.request.Request(url,data=body),timeout=8) as r:
                reply=json.loads(r.read(16384));result['telegram']='inviato' if reply.get('ok') is True else 'errore invio'
        except Exception:result['telegram']='errore invio'
    if c['email_to']:
        try:
            mail=('To: '+c['email_to']+'\nSubject: BPI-R4 Health Monitor\nContent-Type: text/plain; charset=UTF-8\n\n'+message+'\n').encode()
            subprocess.run(['msmtp','--',c['email_to']],input=mail,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12,check=True)
            result['email']='inviato'
        except (OSError,subprocess.SubprocessError):result['email']='errore invio'
    return result
class Notifier:
    def __init__(self):self.seen=set();self.initial=True;self.last_send=0;self.queue=deque(maxlen=50);self.announced=set();self.status={}
    def poll(self):
        try:c=notify_config()
        except (ValueError,OSError):return {'state':'Configurazione notifiche non valida'}
        active=bool(c['telegram_token'] or c['email_to'])
        ev=h.read_json(h.EVENTS,262144) if h.EVENTS.exists() else []
        if not isinstance(ev,list):ev=[]
        current={(e.get('t'),e.get('key'),e.get('level')) for e in ev if isinstance(e,dict)}
        if self.initial:self.seen=current;self.initial=False
        for e in reversed(ev):
            if not isinstance(e,dict):continue
            sig=(e.get('t'),e.get('key'),e.get('level'));k=e.get('key');lev=e.get('level')
            if active and sig not in self.seen and (lev=='critical' or (lev=='warning' and c['minimum_level']=='warning') or (lev=='ok' and c['recoveries'] and k in self.announced)):
                self.queue.append((k,lev,h.txt(e.get('label'),150)))
                if lev=='ok':self.announced.discard(k)
                elif len(self.announced)<256:self.announced.add(k)
        self.seen=current
        if not active:self.queue.clear();self.announced.clear();self.status={};return {'state':'disattivato'}
        if self.queue and time.monotonic()-self.last_send>=60:
            # One batched attempt per minute; failures visible, no unbounded retry.
            q=list(self.queue);self.queue.clear();self.last_send=time.monotonic()
            self.status=send(c,'BPI-R4 – eventi diagnostici\n'+'\n'.join(lev.upper()+': '+label for _,lev,label in q[:20])+(f'\nAltri eventi: {len(q)-20}' if len(q)>20 else ''))
        return dict(state='attivo',telegram=bool(c['telegram_token']),email=bool(c['email_to']),last_result=self.status,pending=len(self.queue))
class ProbeAlarms:
    def __init__(self):self.last=None;self.pending={};self.active={};self.events=deque(maxlen=60)
    def evaluate(self,snap,c):
        enabled=set(c['probe_wans'])
        for k in set(self.active)|set(self.pending):
            if k not in enabled:self.active.pop(k,None);self.pending.pop(k,None)
        if not snap.get('fresh') or snap.get('error'):
            self.pending.clear()
            for item in self.active.values():item['observed']=False
            return list(self.active.values()),list(self.events)
        if snap.get('data',{}).get('targets')!=c['probe_targets']:
            self.pending.clear();return [dict(x,observed=False) for x in self.active.values()],list(self.events)
        if self.last==snap.get('timestamp'):return list(self.active.values()),list(self.events)
        self.last=snap.get('timestamp')
        for p in snap.get('data',{}).get('probes',[]):
            k=p['name']
            if k not in enabled:continue
            loss=p.get('loss_pct');rtt=p.get('rtt_ms')
            if not h.finite(loss):
                self.pending.pop(k,None)
                if k in self.active:self.active[k]['observed']=False
                continue
            lev='critical' if loss==100 and 'parziale' not in p['state'] else ('warning' if loss>=c['loss_warn'] or (h.finite(rtt) and rtt>=c['latency_warn_ms']) else 'ok')
            old=self.active.get(k)
            if old:old['observed']=True
            if lev==(old['level'] if old else 'ok'):self.pending.pop(k,None);continue
            prev,count=self.pending.get(k,('',0));count=count+1 if prev==lev else 1;self.pending[k]=(lev,count)
            if count<c['probe_alarm_samples']:continue
            self.pending.pop(k,None)
            metric='perdita ICMP (%)' if loss>=c['loss_warn'] else 'RTT (ms)'
            e=dict(t=int(time.time()),key='probe:'+k,label=(old['label'] if lev=='ok' and old else 'WAN '+k+': '+metric),level=lev,value=None if lev=='ok' else (loss if metric.startswith('perdita') else rtt))
            self.events.appendleft(e)
            if lev=='ok':self.active.pop(k,None)
            else:self.active[k]=dict(e,observed=True)
            h.command('logger','-t','bpi-health',lev.upper()+': '+e['label'],timeout=2)
        return list(self.active.values()),list(self.events)

def services():
    names=('bpi-health','oled-monitor','fanr4','rpcd','uhttpd','mwan3','network','firewall','openvpn','ocserv','modemmanager')
    out=[]
    raw=h.ubus('service','list',{'verbose':False})
    if not isinstance(raw,dict):return {'available':False,'services':[]}
    for name in names:
        svc=raw.get(name)
        if not isinstance(svc,dict):continue
        inst=svc.get('instances') or {}
        if isinstance(inst,dict):
            out.append(dict(name=name,instances=len(inst),running=sum(1 for v in inst.values() if isinstance(v,dict) and v.get('running') is True)))
    return dict(available=True,services=out)

def metrics(s):
    # Private, local textfile export. Numeric measurements and safe metric keys only.
    values=h.hist_values(s)
    lines=['# HELP bpi_health_snapshot_timestamp_seconds Unix timestamp of diagnostic snapshot',
           '# TYPE bpi_health_snapshot_timestamp_seconds gauge',
           'bpi_health_snapshot_timestamp_seconds '+str(s['timestamp']),
           '# HELP bpi_health_measurement Local measurement, unit encoded in metric label',
           '# TYPE bpi_health_measurement gauge']
    for k,x in sorted(values.items()):
        lines.append('bpi_health_measurement{metric="'+k+'"} '+str(x))
    lines.extend(['# TYPE bpi_health_active_alarms gauge']+['bpi_health_active_alarms{level="'+lev+'"} '+str(sum(a.get('level')==lev for a in s.get('alarms',[]))) for lev in ('warning','critical')])
    return ('\n'.join(lines)+'\n').encode()
