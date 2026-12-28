"""Runtime config, page selection, telemetry and private LuCI preview for OLED Monitor v3."""
import json, os, time, math, tempfile, stat, glob, re, threading, shutil, subprocess
from pathlib import Path

CONFIG=Path('/etc/oled-luci.json')
RUNTIME=Path('/tmp/oled-luci')
STATUS=RUNTIME/'status.json'
FAN=Path('/tmp/fanr4-status.json')
GROUPS={
 'system':'Sistema', 'health':'Uptime e carico', 'thermal':'Temperature Linux',
 'fan':'FanR4: ventole e dissipatori', 'cell':'Dettagli segnale cellulare',
 'disk':'Dischi', 'wan':'WAN e WWAN', 'optic':'Ottica SFP/DDM',
 'link':'Errori e scarti interfacce', 'wifi':'Wi-Fi',
 'vpn':'OpenVPN', 'oc':'OpenConnect client', 'ocserv':'OpenConnect server',
 'wg':'WireGuard', 'other':'Altre pagine'
}
DEFAULT=dict(display_on=True, contrast=48, flip=False, page_seconds=5,
             refresh_seconds=1, mode='auto', pinned_key='', order=list(GROUPS),
             enabled_groups=list(GROUPS), prioritize_alerts=True)

def numeric(v,lo,hi):
    return type(v) in (float,int) and math.isfinite(v) and lo<=v<=hi
def validate(c):
    if not isinstance(c,dict) or set(c)!=set(DEFAULT):
        raise ValueError('Configurazione incompleta o campi non ammessi')
    for k in ('display_on','flip','prioritize_alerts'):
        if type(c[k]) is not bool: raise ValueError(k+': booleano richiesto')
    for k,lo,hi in [('contrast',0,255),('page_seconds',2,120),('refresh_seconds',1,10)]:
        if type(c[k]) is not int or not lo<=c[k]<=hi: raise ValueError('%s: intero %d..%d'%(k,lo,hi))
    if c['mode'] not in ('auto','pinned'): raise ValueError('Modalità non valida')
    p=c['pinned_key']
    if not isinstance(p,str) or len(p)>160 or any(ord(x)<32 for x in p): raise ValueError('Pagina non valida')
    if c['mode']=='pinned' and not p: raise ValueError('Selezionare una pagina')
    order=c['order']; enabled=c['enabled_groups']
    if not isinstance(order,list) or len(order)!=len(GROUPS) or not all(isinstance(x,str) for x in order) or set(order)!=set(GROUPS): raise ValueError('Ordine gruppi non valido')
    if not isinstance(enabled,list) or not enabled or not all(isinstance(x,str) and x in GROUPS for x in enabled) or len(set(enabled))!=len(enabled): raise ValueError('Abilitare almeno un gruppo')
    return c.copy()

def from_legacy(c):
    d=dict(DEFAULT)
    for k,lo,hi in [('contrast',0,255),('page_seconds',2,120),('refresh_seconds',1,10)]:
        if numeric(c.get(k),lo,hi): d[k]=round(c[k])
    if type(c.get('flip')) is bool:d['flip']=c['flip']
    return validate(d)

def read_json(path, limit=65536):
    with open(path,'r',encoding='utf-8') as f:
        buf=f.read(limit+1)
    if len(buf)>limit:raise ValueError('File troppo grande')
    return json.loads(buf)

def atomic_json(path, value):
    fd,tmp=tempfile.mkstemp(prefix='.'+path.name+'-',dir=str(path.parent))
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(value,f,ensure_ascii=False,allow_nan=False); f.write('\n'); f.flush()
        os.chmod(tmp,0o600);os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def secure_runtime():
    try:RUNTIME.mkdir(mode=0o700)
    except FileExistsError:pass
    s=RUNTIME.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.geteuid() or s.st_mode&0o077:
        raise OSError('Directory OLED runtime non sicura')

def group(key):
    for prefix,name in [('wanlocal:','wan'),('disk','disk'),('vpn','vpn')]:
        if key.startswith(prefix):return name
    p=key.split(':',1)[0]
    return p if p in GROUPS else 'other'

def fmt(v,unit='',digits=0):
    return (('%.*f'%(digits,v))+unit) if numeric(v,-1e16,1e16) else 'N/D'
def safe_read(path):
    try:return Path(path).read_text().strip()
    except OSError:return ''
def number(path):
    try:
        v=float(safe_read(path));return v if math.isfinite(v) else None
    except ValueError:return None

def fan_state(now=None):
    if now is None:now=time.time()
    try:
        d=read_json(FAN,16384)
        if not isinstance(d,dict):return None
        ts=d.get('timestamp')
        if not numeric(ts,0,1e12) or not -2<=now-ts<=5:return {'fresh':False}
        return dict(d, fresh=True)
    except FileNotFoundError:return None
    except (OSError,ValueError,TypeError):return {'fresh':False}

def fan_pages(d):
    if d is None:return [],None
    if not d.get('fresh') or not d.get('connected'):
        return [('fan:status','FANR4', [('DATI NON DISPONIBILI',None),('VERIFICARE SERVIZIO',None)])], 'FANR4 DATI N/D'
    temps=d.get('external_temperatures_c') or {}
    if not isinstance(temps,dict):temps={}
    rpm=d.get('rpm');pwm=d.get('pwm_percent')
    rpm=rpm if isinstance(rpm,list) and len(rpm)==2 else [None,None]
    pwm=pwm if isinstance(pwm,list) and len(pwm)==2 else [None,None]
    pages=[]
    for i in range(2):
        pages.append(('fan:'+str(i+1),'VENTOLA '+str(i+1),[
            ('DISS '+fmt(temps.get('NTC'+str(i+1)),' C',1),None),
            ('RPM '+fmt(rpm[i]),None),('PWM '+fmt(pwm[i],'%'),pwm[i] if numeric(pwm[i],0,100) else None),
            ('MANUALE' if d.get('mode')=='manual' else 'AUTO',None)]))
    return pages, ('FANR4 ALLARME' if d.get('warning') else None)

def dom_extra(dom):
    out={}
    for line in dom.splitlines():
        if ':' not in line:continue
        label,value=line.split(':',1);label=label.strip().lower()
        if 'threshold' in label or 'alarm' in label or 'warning' in label:continue
        match=re.search(r'(-?\d+(?:\.\d+)?)\s*(degrees C|°C|C|V|mA)\b',value,re.I)
        if not match:continue
        v=float(match[1]);u=match[2].lower()
        if 'temperature' in label and u in ('degrees c','°c','c') and numeric(v,-50,150):out['temp']=v
        if 'voltage' in label and u=='v' and numeric(v,0,15):out['voltage']=v
        if 'bias' in label and u=='ma' and numeric(v,0,500):out.setdefault('bias',[]).append(v)
    return out

class ExtraTelemetry(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True);self.pages=[]
    def run(self):
        while True:
            try:self.pages=self.collect()
            except Exception:self.pages=[]
            time.sleep(15)
    @staticmethod
    def collect():
        if not shutil.which('wg'):return []
        try:
            def wg(*args):
                return subprocess.check_output(['wg','show',*args],stderr=subprocess.DEVNULL,text=True,timeout=2)
            result=[]
            for name in wg('interfaces').split()[:16]:
                if not re.fullmatch(r'[A-Za-z0-9_.-]{1,15}',name) or name.startswith('-'):continue
                try:
                    hs=[int(x.split()[-1]) for x in wg(name,'latest-handshakes').splitlines() if x.split()]
                    ages=[max(0,time.time()-v) for v in hs if v>0]
                    recent=sum(a<=180 for a in ages)
                    result.append(('wg:'+name,'WG '+name,[('PEER '+str(len(hs)),None),('HS <3 MIN '+str(recent),None),
                       ('ULTIMO '+(fmt(min(ages),' S') if ages else 'N/D'),None),('NON TEST TUNNEL',None)]))
                except (ValueError,OSError,subprocess.SubprocessError):continue
            return result
        except (OSError,subprocess.SubprocessError):return []

def extras(inv, sig, optical, wireguard):
    pages=[]
    up=None
    try:up=float(safe_read('/proc/uptime').split()[0])
    except (IndexError,ValueError):up=None
    load=safe_read('/proc/loadavg').split()
    freq=number('/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq')
    uptime='N/D'
    if numeric(up,0,1e10):
        mins=int(up)//60;uptime='%dG %02dH %02dM'%(mins//1440,mins//60%24,mins%60)
    pages.append(('health','SISTEMA DETTAGLI',[('UP '+uptime,None),('LOAD1 '+(load[0] if load else 'N/D'),None),
         ('CPU0 '+(fmt(freq/1000,' MHZ') if freq is not None else 'N/D'),None)]))
    for p in sorted(glob.glob('/sys/class/thermal/thermal_zone*'))[:32]:
        v=number(p+'/temp');typ=safe_read(p+'/type')
        if numeric(v,-40000,150000):
            pages.append(('thermal:'+os.path.basename(p),'TERMICA LINUX',[(typ,None),(fmt(v/1000,' C',1),None)]))
    s=sig or {}
    pages.append(('cell','RADIO CELLULARE',[
        ('RSRP '+(fmt(s.get('level'),' DBM') if s.get('label')=='RSRP' else 'N/D'),None),
        ('RSSI '+(fmt(s.get('level'),' DBM') if s.get('label')=='RSSI' else 'N/D'),None),
        ('RSRQ '+fmt(s.get('rq'),' DB'),None),((s.get('sn_label') or 'SINR')+' '+fmt(s.get('sn'),' DB'),None)]))
    fans,alarm=fan_pages(fan_state());pages.extend(fans)
    for w in inv[4][:24]:
        dev=w.get('dev','')
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,15}',dev):continue
        def count(n):return fmt(number('/sys/class/net/'+dev+'/statistics/'+n))
        pages.append(('link:'+w['name'],'IF '+dev,[
          ('RX ERR '+count('rx_errors'),None),('TX ERR '+count('tx_errors'),None),
          ('RX DROP '+count('rx_dropped'),None),('TX DROP '+count('tx_dropped'),None)]))
    for key,ports in optical.items():
        for port,d in ports:
            x=d.get('extra') or {}
            if not x:continue
            bias=x.get('bias') or []
            pages.append(('optic:diag:'+str(key[0])+':'+port,'DDM '+port,[
              ('TEMP '+fmt(x.get('temp'),' C',1),None),('VCC '+fmt(x.get('voltage'),' V',2),None),
              ('BIAS1 '+fmt(bias[0] if bias else None,' MA',1),None)]))
    pages.extend(wireguard)
    return pages,alarm

class Controller:
    def __init__(self,legacy,console=False):
        self.legacy=legacy;self.settings=from_legacy(legacy);self.console=console
        self.key=None;self.deadline=0;self.last_mode=None;self.last_pin='';self.last_period=None
        self.config_error='';self.config_stamp=None;self.hw=None;self.last_display=None
        self.worker=ExtraTelemetry();self.worker.start()
        self.status_error=False
        if not console:
            try:secure_runtime()
            except OSError:self.status_error=True
        self.reload()
    def reload(self):
        try:
            st=CONFIG.stat();stamp=(st.st_mtime_ns,st.st_ino)
            if stamp!=self.config_stamp:
                self.settings=validate(read_json(CONFIG,16384));self.config_stamp=stamp
            self.config_error=''
        except FileNotFoundError:self.config_error=''
        except (OSError,ValueError,TypeError):self.config_error='Configurazione OLED non valida: mantenuta ultima valida'
        self.legacy['contrast']=self.settings['contrast'];self.legacy['flip']=self.settings['flip']
        self.legacy['refresh_seconds']=self.settings['refresh_seconds']
    def select(self,pages,alarm,now):
        c=self.settings;mapping={}
        for p in pages:
            if p[0] not in mapping:mapping[p[0]]=p
        ordered=sorted((p for p in mapping.values() if group(p[0]) in c['enabled_groups']),key=lambda p:c['order'].index(group(p[0])))
        if not ordered:ordered=[('system','OLED',[('NESSUNA PAGINA ATTIVA',None)])]
        keys=[p[0] for p in ordered]
        if alarm and c['prioritize_alerts']:
            shown=('fan:alert','ALLARME FANR4',[(alarm,None),('VEDI LUCI FANR4',None)])
            return shown,0,1,list(mapping.values()),True
        reset=(self.last_mode!=c['mode'] or self.last_pin!=c['pinned_key'] or self.last_period!=c['page_seconds'])
        if c['mode']=='pinned':
            self.key=c['pinned_key'] if c['pinned_key'] in keys else keys[0]
        elif self.key not in keys or reset:
            self.key=self.key if self.key in keys else keys[0];self.deadline=now+c['page_seconds']
        elif now>=self.deadline:
            self.key=keys[(keys.index(self.key)+1)%len(keys)];self.deadline=now+c['page_seconds']
        self.last_mode=c['mode'];self.last_pin=c['pinned_key'];self.last_period=c['page_seconds']
        i=keys.index(self.key)
        return ordered[i],i,len(keys),list(mapping.values()),False
    def hardware(self,oled,frame,write_frame):
        c=self.settings;new=oled is not self.hw
        # The monitor constructor initializes SSD1306; only this process writes its bus address.
        if new:
            self.hw=oled;self.last_display=None
        profile=(c['contrast'],c['flip'])
        if new or getattr(self,'last_profile',None)!=profile:
            oled.cmd(0x81,c['contrast'],0xa0 if c['flip'] else 0xa1,0xc0 if c['flip'] else 0xc8)
            self.last_profile=profile
        if not c['display_on']:
            if self.last_display is not False:oled.cmd(0xae)
            self.last_display=False;return
        write_frame(oled,frame)
        if self.last_display is not True:oled.cmd(0xaf)
        self.last_display=True
    def publish(self,frame,page,inventory,alarm,ok):
        if self.console or self.status_error:return
        try:
            secure_runtime()
            # Preview reflects intended framebuffer, not optical verification.
            meta=[{'key':str(p[0])[:160],'title':str(p[1])[:80],'group':group(p[0])}
                  for p in inventory if len(str(p[0]))<=160][:128]
            atomic_json(STATUS,dict(timestamp=int(time.time()),page=page[0],title=page[1],
              items=meta,frame=frame.hex(),display_on=self.settings['display_on'],
              flip=self.settings['flip'],refresh_seconds=self.settings['refresh_seconds'],hardware_ok=bool(ok),alarm=alarm,config_error=self.config_error))
        except (OSError,ValueError,TypeError):pass
