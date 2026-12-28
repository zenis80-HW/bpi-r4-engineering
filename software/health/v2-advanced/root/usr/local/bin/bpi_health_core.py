"""BPI-R4 Health Monitor: read-only local telemetry and bounded RAM history."""
import os, json, time, math, re, glob, tempfile, stat, subprocess, shutil, fcntl
from pathlib import Path
from collections import defaultdict, deque

VERSION='2.0.0'
RUN=Path('/tmp/bpi-health')
CONFIG=Path('/etc/bpi-health.json')
STATUS=RUN/'status.json'
HISTORY=RUN/'history.jsonl'
EVENTS=RUN/'events.json'
BRIDGE=RUN/'oled-telemetry.json'
FAN=Path('/tmp/fanr4-status.json')
SAMPLE_SECONDS=10
HISTORY_SECONDS=30
RETENTION=86400
MAX_HISTORY=2900
DEFAULT=dict(cpu_warn=75,cpu_crit=85,ntc_warn=65,ntc_crit=75,ram_warn=90,
             conntrack_warn=85,disk_warn=90,fan_min_rpm=500,fan_min_pwm=35,
             expect_fan=False,watched_wans=[],alarm_samples=3,mm_id='auto',
             optics_devices=[])
IF_RE=re.compile(r'[A-Za-z0-9_.-]{1,32}\Z')
KEY_RE=re.compile(r'[A-Za-z0-9_.:-]{1,100}\Z')
def ifname(v):
    return isinstance(v,str) and bool(IF_RE.fullmatch(v)) and not v.startswith(('.','-'))
def finite(v,lo=-1e18,hi=1e18):
    return type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi
def num(v):
    if type(v) in (float,int):return v if finite(v) else None
    if isinstance(v,str):
        m=re.match(r'^\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))(?:\s|$)',v)
        if m:
            x=float(m[1]);return x if finite(x) else None
    return None
def txt(v,n=120):
    return ''.join(x for x in str(v) if x.isprintable())[:n] if v is not None else ''
def read(path,limit=262144):
    try:
        with open(path,'r',encoding='utf-8',errors='replace') as f:return f.read(limit).strip()
    except OSError:return ''
def readnum(path):return num(read(path,128))
def read_json(path,limit=262144):
    with open(path,'r',encoding='utf-8') as f:s=f.read(limit+1)
    if len(s)>limit:raise ValueError('File troppo grande')
    return json.loads(s)
def secure_run():
    try:RUN.mkdir(mode=0o700)
    except FileExistsError:pass
    s=RUN.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.geteuid() or s.st_mode&0o077:
        raise OSError('Directory runtime non sicura')
def atomic_bytes(path,data,mode=0o600):
    fd,tmp=tempfile.mkstemp(prefix='.'+path.name+'-',dir=str(path.parent))
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data);f.flush()
        os.chmod(tmp,mode);os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def atomic_json(path,obj):
    atomic_bytes(path,(json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode())
def validate(c):
    if not isinstance(c,dict) or set(c)!=set(DEFAULT):raise ValueError('Campi configurazione non validi')
    ranges={'cpu_warn':(40,100),'cpu_crit':(45,105),'ntc_warn':(30,95),'ntc_crit':(35,100),
            'ram_warn':(50,99),'conntrack_warn':(50,99),'disk_warn':(50,99),'fan_min_rpm':(100,10000),
            'fan_min_pwm':(20,100),'alarm_samples':(1,12)}
    for k,(lo,hi) in ranges.items():
        if type(c[k]) is not int or not lo<=c[k]<=hi:raise ValueError(k+': valore non valido')
    if not c['cpu_warn']<c['cpu_crit'] or not c['ntc_warn']<c['ntc_crit']:raise ValueError('La soglia critica deve essere maggiore dell’avviso')
    if type(c['expect_fan']) is not bool:raise ValueError('expect_fan non valido')
    for k in ('watched_wans','optics_devices'):
        v=c[k]
        if not isinstance(v,list) or len(v)>8 or not all(ifname(x) for x in v) or len(set(v))!=len(v):raise ValueError(k+': massimo 8 nomi univoci')
    if c['mm_id']!='auto' and not (isinstance(c['mm_id'],str) and re.fullmatch(r'\d{1,5}',c['mm_id'])):raise ValueError('mm_id non valido')
    return dict(c)
def config():return validate(read_json(CONFIG,16384))
def command(*args,timeout=4):
    if not shutil.which(args[0]):return ''
    try:
        p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,errors='replace',timeout=timeout,check=True)
        return p.stdout[:262144].strip()
    except (OSError,subprocess.SubprocessError):return ''
def decode(s):
    try:return json.loads(s)
    except (ValueError,TypeError):return None
def ubus(obj,method,args=None):
    cmd=['ubus','call',obj,method]
    if args is not None:cmd.append(json.dumps(args,separators=(',',':')))
    return decode(command(*cmd,timeout=3))
def pct(a,b):
    return round(a/b*100,1) if finite(a,0) and finite(b,1) and a<=b else None
def metric(v,d=1):return round(v,d) if finite(v) else None

class CPURate:
    def __init__(self):self.old={}
    def collect(self,raw):
        result={}
        for line in raw.splitlines()[:128]:
            p=line.split()
            if not p or not re.fullmatch(r'cpu\d*',p[0]):continue
            try:
                # guest and guest_nice already included in user/nice.
                v=[int(x) for x in p[1:9]]
                if len(v)<4 or min(v)<0:continue
                total=sum(v);idle=v[3]+(v[4] if len(v)>4 else 0)
                old=self.old.get(p[0]);self.old[p[0]]=(total,idle)
                result[p[0]]=pct((total-old[0])-(idle-old[1]),total-old[0]) if old else None
            except ValueError:continue
        return result

class NetRate:
    def __init__(self):self.old={}
    def collect(self,raw,now):
        items=[]
        for line in raw.splitlines():
            if ':' not in line:continue
            name,values=line.split(':',1);name=name.strip()
            if not ifname(name) or name=='lo':continue
            try:
                v=[int(x) for x in values.split()]
                if len(v)<16 or min(v)<0:continue
            except ValueError:continue
            rx,tx=v[0],v[8];old=self.old.get(name);self.old[name]=(now,rx,tx)
            r=t=None
            if old and now>old[0]:
                dt=now-old[0]
                if rx>=old[1]:r=round(8*(rx-old[1])/dt/1e6,3)
                if tx>=old[2]:t=round(8*(tx-old[2])/dt/1e6,3)
            base='/sys/class/net/'+name
            carrier=readnum(base+'/carrier');speed=readnum(base+'/speed')
            items.append(dict(name=name,rx_mbps=r,tx_mbps=t,rx_bytes=rx,tx_bytes=tx,
               rx_errors=v[2],tx_errors=v[10],rx_drops=v[3],tx_drops=v[11],carrier=bool(carrier) if carrier in (0,1) else None,
               state=txt(read(base+'/operstate'),24),speed_mbps=int(speed) if finite(speed,1,10000000) else None))
        keep={x['name'] for x in items};self.old={k:v for k,v in self.old.items() if k in keep}
        return sorted(items,key=lambda x:x['name'])[:32]

def memory(raw):
    vals={}
    for line in raw.splitlines():
        p=line.split()
        if len(p)>=2 and p[0].endswith(':'):
            try:vals[p[0][:-1]]=int(p[1])*1024
            except ValueError:pass
    t=vals.get('MemTotal');a=vals.get('MemAvailable',vals.get('MemFree'))
    return dict(total=t,available=a,used_pct=pct(t-a,t) if finite(t,1) and finite(a,0,t) else None,
                swap_total=vals.get('SwapTotal'),swap_free=vals.get('SwapFree'))
def thermals():
    result=[]
    for p in sorted(glob.glob('/sys/class/thermal/thermal_zone*'))[:32]:
        v=readnum(p+'/temp');typ=txt(read(p+'/type'),48)
        if finite(v,-40000,150000):result.append(dict(zone=os.path.basename(p),type=typ,temp_c=metric(v/1000)))
    return result
def cpu_temp(zones):
    preferred=[z['temp_c'] for z in zones if any(k in z['type'].lower() for k in ('cpu','soc','ap-thermal'))]
    return (max(preferred),'CPU/SoC') if preferred else (None,'N/D')
def disks():
    result=[];seen=set()
    for line in read('/proc/mounts').splitlines():
        p=line.split()
        if len(p)<3:continue
        dev,mount,typ=p[:3];mount=mount.replace('\\040',' ').replace('\\134','\\')
        if not (mount=='/overlay' or (dev.startswith('/dev/') and typ not in ('squashfs','tmpfs','devtmpfs'))):continue
        if typ=='squashfs':continue
        try:
            s=os.statvfs(mount);identity=(os.stat(mount).st_dev)
            if identity in seen or not s.f_blocks:continue
            seen.add(identity);size=s.f_blocks*s.f_frsize;free=s.f_bavail*s.f_frsize
            result.append(dict(mount=txt(mount,90),device=txt(dev,90),type=txt(typ,24),total=size,free=free,used_pct=pct(s.f_blocks-s.f_bfree,s.f_blocks)))
        except OSError:continue
    return result[:16]
def nvme_temps():
    out=[]
    for p in sorted(glob.glob('/sys/class/hwmon/hwmon*'))[:64]:
        if read(p+'/name')!='nvme':continue
        v=readnum(p+'/temp1_input')
        if finite(v,-40000,150000):out.append(dict(sensor=os.path.basename(p),temp_c=metric(v/1000)))
    return out[:8]
def fresh(path,max_age=15,now=None):
    try:
        obj=read_json(path)
        if not isinstance(obj,dict):return None
        ts=obj.get('timestamp');n=time.time() if now is None else now
        return obj if finite(ts,0) and -2<=n-ts<=max_age else None
    except (OSError,ValueError,TypeError):return None
def fan():
    d=fresh(FAN,10)
    if not d:return dict(fresh=False,present=FAN.is_file(),connected=False)
    ext=d.get('external_temperatures_c') or {}
    if not isinstance(ext,dict):ext={}
    def pair(k,lo,hi):
        v=d.get(k)
        return [metric(x) if finite(x,lo,hi) else None for x in v[:2]] if isinstance(v,list) and len(v)>=2 else [None,None]
    return dict(fresh=True,present=True,connected=d.get('connected') is True,mode=txt(d.get('mode'),16),
           cpu_c=metric(d.get('temperature_c')),ntc1_c=metric(ext.get('NTC1')),ntc2_c=metric(ext.get('NTC2')),
           rpm=pair('rpm',0,100000),pwm=pair('pwm_percent',0,100),warning=txt(d.get('warning'),160),adc_enabled=d.get('adc_enabled') is True)

def system(cpu,net):
    z=thermals();t,source=cpu_temp(z)
    load=read('/proc/loadavg').split();up=read('/proc/uptime').split()
    count=readnum('/proc/sys/net/netfilter/nf_conntrack_count');maxc=readnum('/proc/sys/net/netfilter/nf_conntrack_max')
    freq=[]
    for p in sorted(glob.glob('/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq'))[:64]:
        v=readnum(p)
        if finite(v,1,1e8):freq.append(dict(core=p.split('/')[-3],mhz=metric(v/1000)))
    return dict(cpu=cpu.collect(read('/proc/stat')),cpu_temp_c=t,cpu_temp_source=source,thermals=z,
      load=[num(x) for x in load[:3]],uptime_s=num(up[0]) if up else None,memory=memory(read('/proc/meminfo')),
      frequencies=freq,conntrack=dict(count=count,max=maxc,pct=pct(count,maxc)),disks=disks(),nvme=nvme_temps(),
      links=net.collect(read('/proc/net/dev'),time.monotonic()),fan=fan())

CELL={'qmi','mbim','modemmanager','ncm','3g'}
VPN={'openconnect','openvpn','wireguard','gre','gretap','ipip','sit','ip6gre','ip6tnl','l2tp'}
def parse_interfaces(obj):
    if not isinstance(obj,dict) or not isinstance(obj.get('interface'),list):return None
    out=[]
    for i in obj['interface'][:64]:
        if not isinstance(i,dict) or not ifname(i.get('interface')):continue
        name=i['interface'];proto=txt(i.get('proto'),32);dev=i.get('l3_device') or i.get('device') or ''
        routes=i.get('route') or []
        default4=any(isinstance(x,dict) and x.get('target')=='0.0.0.0' and str(x.get('mask'))=='0' for x in routes)
        default6=any(isinstance(x,dict) and x.get('target')=='::' and str(x.get('mask'))=='0' for x in routes)
        def addresses(key):
            return [txt(x.get('address'),64) for x in i.get(key,[])[:4] if isinstance(x,dict) and x.get('address')]
        out.append(dict(name=name,device=dev if ifname(dev) else '',proto=proto,up=i.get('up') is True,pending=i.get('pending') is True,
           default4=default4,default6=default6,wan=(proto in CELL or name.lower().startswith(('wan','wwan','lte','5g','cellular')) or ((default4 or default6) and proto not in VPN)),
           ipv4=addresses('ipv4-address'),ipv6=addresses('ipv6-address')))
    return out[:48]
def network():
    a=parse_interfaces(ubus('network.interface','dump'))
    return dict(available=a is not None,interfaces=a or [])

def wifi():
    raw=ubus('network.wireless','status')
    devs={}
    if isinstance(raw,dict):
        for radio,info in list(raw.items())[:12]:
            if not isinstance(info,dict):continue
            for i in info.get('interfaces',[])[:12]:
                if not isinstance(i,dict) or not ifname(i.get('ifname')):continue
                cfg=i.get('config') or {};dev=i['ifname']
                devs[dev]=dict(device=dev,radio=txt(radio,24),ssid=txt(cfg.get('ssid'),64),mode=txt(cfg.get('mode'),16))
    # Also discover interfaces not exposed by netifd (driver dependent).
    for dev in re.findall(r'^\s*Interface\s+(\S+)',command('iw','dev',timeout=3),re.M)[:24]:
        if ifname(dev):devs.setdefault(dev,dict(device=dev,radio='',ssid='',mode=''))
    out=[]
    for dev,w in list(devs.items())[:16]:
        info=ubus('iwinfo','info',{'device':dev})
        info=info if isinstance(info,dict) else {}
        for k in ('ssid','mode'):
            if info.get(k):w[k]=txt(info[k],64)
        w.update(channel=metric(num(info.get('channel')),0),frequency_mhz=metric(num(info.get('frequency')),0),
            bandwidth_mhz=metric(num(info.get('htmode').replace('EHT','').replace('HE','').replace('VHT','').replace('HT','')) if isinstance(info.get('htmode'),str) else None,0),
            htmode=txt(info.get('htmode'),24),signal_dbm=metric(num(info.get('signal'))),noise_dbm=metric(num(info.get('noise'))))
        assoc=ubus('iwinfo','assoclist',{'device':dev})
        records=assoc.get('results') if isinstance(assoc,dict) else None
        if isinstance(records,list):
            rss=[num(x.get('signal')) for x in records if isinstance(x,dict)]
            rss=[v for v in rss if finite(v,-140,0)]
            w['stations']=len(records);w['mean_rssi_dbm']=metric(sum(rss)/len(rss)) if rss else None
        else:
            w['stations']=None;w['mean_rssi_dbm']=None
            # iwinfo not installed: use local driver output; do not retain MAC addresses.
            text=command('iw','dev',dev,'info',timeout=2)
            m=re.search(r'channel\s+(\d+)\s+\((\d+)\s+MHz\).*?width:\s*(\d+)\s+MHz',text)
            if m:w.update(channel=int(m[1]),frequency_mhz=int(m[2]),bandwidth_mhz=int(m[3]))
            sta=command('iw','dev',dev,'station','dump',timeout=3)
            if sta:
                rss=[int(x) for x in re.findall(r'^\s*signal:\s*(-?\d+)\s+dBm',sta,re.M)]
                w['stations']=len(re.findall(r'^Station\s+',sta,re.M));w['mean_rssi_dbm']=metric(sum(rss)/len(rss)) if rss else None
        f=w.get('frequency_mhz')
        w['band']='6 GHz' if finite(f,5925,7125) else ('5 GHz' if finite(f,4900,5924) else ('2.4 GHz' if finite(f,2300,2500) else 'N/D'))
        out.append(w)
    return dict(available=isinstance(raw,dict) or bool(devs),radios=out)

def bridge():
    return fresh(BRIDGE,45)
def signal_metrics(r):
    if not isinstance(r,dict):return {}
    return {k:metric(num(r.get(k))) for k in ('rsrp','rssi','rsrq','sinr','snr')}
def modem(cfg):
    b=bridge()
    if b and isinstance(b.get('modem'),dict) and b['modem']:
        return dict(b['modem'],source='OLED (snapshot condiviso)',available=True)
    ids=re.findall(r'/Modem/(\d+)',command('mmcli','-L',timeout=3))
    mid=ids[0] if len(ids)==1 and cfg['mm_id']=='auto' else cfg['mm_id']
    if mid not in ids:return dict(available=False,source='N/D: bridge OLED o singolo modem MM necessario')
    info=decode(command('mmcli','-m',mid,'-J',timeout=4))
    if not isinstance(info,dict):return dict(available=False,source='ModemManager')
    m=info.get('modem') or {};g=m.get('generic') or {};gpp=m.get('3gpp') or {}
    q=g.get('signal-quality');q=q.get('value') if isinstance(q,dict) else q
    tech=g.get('access-technologies')
    sig=decode(command('mmcli','-m',mid,'--signal-get','-J',timeout=4))
    sig=(sig or {}).get('modem',{}).get('signal',{}) if isinstance(sig,dict) else {}
    bands=[]
    for k in ('5g','lte','umts','gsm','cdma','evdo'):
        if isinstance(sig.get(k),dict):bands.append(dict(tech=k,**signal_metrics(sig[k])))
    return dict(available=True,source='ModemManager (solo lettura)',operator=txt(gpp.get('operator-name') or gpp.get('operator-code'),64),
        technology=txt(', '.join(map(str,tech)) if isinstance(tech,list) else tech,80),registration=txt(gpp.get('registration-state'),32),
        quality_pct=metric(num(q)),bands=bands)
def vpn():
    wg=command('wg','show','all','latest-handshakes',timeout=3);groups=defaultdict(list)
    for line in wg.splitlines():
        p=line.split()
        if len(p)==3 and ifname(p[0]):
            try:groups[p[0]].append(int(p[2]))
            except ValueError:pass
    now=time.time();wireguard=[]
    for dev,ts in groups.items():
        valid=[now-t for t in ts if t>0 and now>=t]
        wireguard.append(dict(device=dev,peers=len(ts),recent=sum(0<=a<=180 for a in valid),last_handshake_s=round(min(valid)) if valid else None))
    s=ubus('service','list',{'name':'openvpn'})
    instances=(s or {}).get('openvpn',{}).get('instances',{}) if isinstance(s,dict) else {}
    ovpn=[dict(name=txt(k,64),running=bool(v.get('running'))) for k,v in list(instances.items())[:32] if isinstance(v,dict)]
    o=decode(command('occtl','--json','--no-pager','show','users',timeout=4))
    oc=dict(available=isinstance(o,list),clients=sum(isinstance(x,dict) and str(x.get('State','')).lower()=='connected' for x in o) if isinstance(o,list) else None)
    return dict(wireguard=wireguard[:24],wireguard_available=bool(shutil.which('wg')),openvpn=ovpn,openvpn_available=isinstance(s,dict),ocserv=oc)
def parse_dom(text):
    result={};tx=[];rx=[];bias=[]
    if not text:return None
    for line in text.splitlines():
        if ':' not in line:continue
        label,value=line.split(':',1);l=label.lower()
        if any(x in l for x in ('threshold','alarm','warning')):continue
        v=re.search(r'(-?\d+(?:\.\d+)?)\s*dBm',value,re.I)
        if v:
            if re.search(r'laser output power|laser tx power|transmit.*optical power|tx optical power|tx power',l):tx.append(float(v[1]))
            elif re.search(r'receiver signal average optical power|receiver signal oma|laser rx power|receive.*optical power|rx optical power|rx power',l):rx.append(float(v[1]))
        match=re.search(r'(-?\d+(?:\.\d+)?)\s*(degrees C|°C|C|V|mA)\b',value,re.I)
        if match:
            a=float(match[1]);u=match[2].lower()
            if 'temperature' in l and u in ('degrees c','°c','c') and finite(a,-50,150):result['temp_c']=a
            if 'voltage' in l and u=='v' and finite(a,0,15):result['voltage_v']=a
            if 'bias' in l and u=='ma' and finite(a,0,500):bias.append(a)
    if not result and not tx and not rx and not bias:return None
    return dict(result,tx_dbm=tx[:8],rx_dbm=rx[:8],bias_ma=bias[:8])
def optics(cfg):
    b=bridge()
    if b and isinstance(b.get('optics'),list) and b['optics']:
        return dict(available=True,source='OLED (snapshot condiviso)',ports=b['optics'][:16])
    p=[]
    for dev in cfg['optics_devices']:
        if not Path('/sys/class/net',dev).is_dir():continue
        d=parse_dom(command('ethtool','-m',dev,timeout=4))
        if d:p.append(dict(d,port=dev))
    return dict(available=bool(p),source='ethtool -m (porte esplicite)' if cfg['optics_devices'] else 'N/D: bridge OLED o porte esplicite',ports=p)

def hist_values(s):
    v={'cpu.pct':s['cpu'].get('cpu'),'cpu.temp_c':s['cpu_temp_c'],'ram.pct':s['memory']['used_pct'],'conntrack.pct':s['conntrack']['pct']}
    f=s['fan']
    if f.get('fresh') and f.get('connected'):
        for i,k in enumerate(('ntc1_c','ntc2_c')):
            v['fan.'+k]=f.get(k);v['fan.rpm'+str(i+1)]=f['rpm'][i];v['fan.pwm'+str(i+1)]=f['pwm'][i]
    for x in s['links'][:24]:
        for k in ('rx_mbps','tx_mbps'):v['net.'+x['name']+'.'+k]=x[k]
    for zone in s['thermals'][:16]:v['thermal.'+zone['zone']+'.temp_c']=zone['temp_c']
    m=s.get('details',{}).get('modem',{}).get('data',{})
    if m.get('available'):
        for b in m.get('bands',[])[:3]:
            if b.get('tech') in ('5g','lte','umts','gsm','cdma','evdo','cell'):
                for k in ('rsrp','rssi','rsrq','sinr','snr'):v['modem.'+b['tech']+'.'+k]=b.get(k)
    d=s.get('details',{}).get('wan_probe',{})
    if d.get('fresh'):
        for p in d.get('data',{}).get('probes',[])[:4]:
            if ifname(p.get('name')):
                for k in ('rtt_ms','jitter_ms','loss_pct'):v['probe.'+p['name']+'.'+k]=p.get(k)
    for d in s.get('nvme',[])[:8]:
        if ifname(d.get('sensor')):v['nvme.'+d['sensor']+'.temp_c']=d.get('temp_c')
    o=s.get('details',{}).get('optics',{})
    if o.get('fresh'):
        for p in o.get('data',{}).get('ports',[])[:8]:
            if ifname(p.get('port')):
                for k in ('rx_dbm','tx_dbm'):
                    vals=p.get(k,[])
                    if isinstance(vals,list) and vals:v['sfp.'+p['port']+'.'+k]=vals[0]
    return {k:round(x,3) for k,x in v.items() if KEY_RE.fullmatch(k) and finite(x)}
def load_history(now=None):
    now=time.time() if now is None else now;rows=deque(maxlen=MAX_HISTORY)
    try:
        with open(HISTORY,'r') as f:
            for line in f:
                if len(line)>32768:continue
                d=decode(line)
                if isinstance(d,dict) and finite(d.get('t'),now-RETENTION-60,now+2) and isinstance(d.get('v'),dict):rows.append(d)
    except OSError:pass
    return list(rows)
def append_history(row,count):
    # Only the daemon writes; compact periodically with atomic rename.
    with open(HISTORY,'a',encoding='utf-8') as f:
        f.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n')
    os.chmod(HISTORY,0o600)
    if count%120==0 or HISTORY.stat().st_size>8*1024*1024:
        rows=load_history()
        atomic_bytes(HISTORY,(''.join(json.dumps(x,separators=(',',':'))+'\n' for x in rows)).encode())
def history(hours,keys):
    if type(hours) is not int or hours not in (1,6,24):raise ValueError('Intervallo non valido')
    if not isinstance(keys,list) or not 1<=len(keys)<=4 or not all(isinstance(k,str) and KEY_RE.fullmatch(k) for k in keys) or len(set(keys))!=len(keys):raise ValueError('Selezionare 1–4 serie')
    now=time.time();rows=[r for r in load_history(now) if r['t']>=now-hours*3600]
    available=sorted({k for r in rows for k,x in r['v'].items() if isinstance(k,str) and KEY_RE.fullmatch(k) and finite(x)})[:150]
    if not rows:return dict(series=keys,available=available,data=[],sample_seconds=HISTORY_SECONDS)
    # Bucket averaging, preserving missing readings as null. Fixed <=240 buckets / response.
    width=max(HISTORY_SECONDS,math.ceil(hours*3600/240)); buckets={}
    for r in rows:
        t=int(r['t']//width*width);b=buckets.setdefault(t,[[] for _ in keys])
        for i,k in enumerate(keys):
            x=r['v'].get(k)
            if finite(x):b[i].append(x)
    data=[[t]+[round(sum(v)/len(v),3) if v else None for v in b] for t,b in sorted(buckets.items())][-241:]
    return dict(series=keys,available=available,data=data,sample_seconds=HISTORY_SECONDS,bucket_seconds=width)

class Alarms:
    def __init__(self):
        self.active={};self.pending={};self.events=deque(maxlen=120)
    def evaluate(self,s,c):
        cand={};known=set()
        def add(key,value,warn,crit=None,label=None):
            if not finite(value):return
            known.add(key)
            lev='critical' if crit is not None and value>=crit else ('warning' if value>=warn else None)
            if lev:cand[key]=(lev,label or key,round(value,1))
        add('cpu',s['cpu_temp_c'],c['cpu_warn'],c['cpu_crit'],'Temperatura CPU/SoC')
        add('ram',s['memory']['used_pct'],c['ram_warn'],None,'RAM utilizzata (%)')
        add('conntrack',s['conntrack']['pct'],c['conntrack_warn'],None,'Conntrack (%)')
        for d in s['disks']:
            add('disk:'+d['mount'],d['used_pct'],c['disk_warn'],None,'Spazio '+d['mount']+' (%)')
        f=s['fan'];known.add('fan:status')
        if c['expect_fan'] and (not f.get('fresh') or not f.get('connected')):cand['fan:status']=('critical','FanR4: dati assenti o obsoleti',None)
        elif f.get('fresh') and f.get('connected'):
            for i in (1,2):
                add('ntc'+str(i),f.get('ntc'+str(i)+'_c'),c['ntc_warn'],c['ntc_crit'],'Dissipatore '+str(i))
                k='fan:rpm'+str(i);r=f['rpm'][i-1];p=f['pwm'][i-1]
                if finite(p) and p<c['fan_min_pwm']:known.add(k)
                elif finite(p) and p>=c['fan_min_pwm']:
                    if finite(r):
                        known.add(k)
                        if r<c['fan_min_rpm']:cand[k]=('critical','Ventola '+str(i)+': RPM sotto soglia',r)
            known.add('fan:warning')
            if f.get('warning'):cand['fan:warning']=('warning','FanR4: '+f['warning'],None)
        data=s.get('details',{}).get('network',{})
        if data.get('fresh') and data.get('data',{}).get('available'):
            interfaces={i['name']:i for i in data['data']['interfaces']}
            for n in c['watched_wans']:
                k='wan:'+n;known.add(k)
                if n not in interfaces or not interfaces[n]['up']:cand[k]=('critical','WAN '+n+' non attiva (netifd)',None)
        enabled={'cpu','ram','conntrack','fan:status','fan:warning','ntc1','ntc2','fan:rpm1','fan:rpm2'}|{'wan:'+n for n in c['watched_wans']}|{k for k in self.active if k.startswith('disk:')}|{k for k in cand}
        # Unobserved measurements keep active alarms as "non verificato", not recovered.
        now=int(time.time())
        for k in list(set(cand)|set(self.active)|set(self.pending)):
            old=self.active.get(k);new=cand.get(k)
            if k not in enabled: 
                self.active.pop(k,None);self.pending.pop(k,None);continue
            if k not in known:
                self.pending.pop(k,None)
                if old:old['observed']=False
                continue
            if old:old['observed']=True
            state=new[0] if new else 'ok';prev=old['level'] if old else 'ok'
            if state==prev:
                self.pending.pop(k,None)
                if old and new:old.update(value=new[2],label=new[1])
                continue
            n=self.pending.get(k,(None,0));count=n[1]+1 if n[0]==state else 1
            self.pending[k]=(state,count)
            if count<c['alarm_samples']:continue
            self.pending.pop(k,None)
            label=new[1] if new else old['label']
            event=dict(t=now,key=k,level=state,label=label,value=new[2] if new else None)
            self.events.appendleft(event)
            if new:self.active[k]=dict(event,observed=True)
            else:self.active.pop(k,None)
            # logger only receives fixed args and local text; no shell.
            command('logger','-t','bpi-health',state.upper()+': '+label,timeout=2)
        return list(self.active.values()),list(self.events)
