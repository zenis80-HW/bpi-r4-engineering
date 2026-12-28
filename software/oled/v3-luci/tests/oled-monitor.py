#!/usr/bin/env python3
"""SSD1306 128x64 rotating dashboard for OpenWrt. Python standard library only."""
import os, sys, time, glob, json, re, fcntl, shutil, subprocess, threading, math, shlex, socket, stat
try:
    import unicodedata
except ImportError:
    unicodedata = None

# OLED LUCI CONTROL V1
from oled_control import Controller, extras, dom_extra
CONFIG = '/etc/oled-monitor-v3.json'
DEFAULT = dict(i2c_bus='auto', address='0x3c', thermal_zone='auto',
               modem_backend='auto', qmi_device='', modem_id='auto',
               modem_interface='', refresh_seconds=2, signal_seconds=15,
               contrast=48, flip=False, page_seconds=5, inventory_seconds=10,
               disk_paths=[], wwan_interface='auto', wwan_device='', operator_override='',
               vpn_status_files={}, vpn_management_sockets={}, vpn_status_max_age=180,
               wan_interfaces=[], wan_zones=['wan'], optical_devices={},
               public_ip_url='https://api.ipify.org', public_ip_seconds=300,
               optical_seconds=30, public_ip_enabled=True)
C = DEFAULT.copy()
# 5x7 pixel font, row bitmaps. Each character occupies 6x8 pixels.
FONT = {}
for line in '''A 0E 11 11 1F 11 11 11
B 1E 11 11 1E 11 11 1E
C 0E 11 10 10 10 11 0E
D 1E 11 11 11 11 11 1E
E 1F 10 10 1E 10 10 1F
F 1F 10 10 1E 10 10 10
G 0E 11 10 17 11 11 0F
H 11 11 11 1F 11 11 11
I 0E 04 04 04 04 04 0E
J 07 02 02 02 12 12 0C
K 11 12 14 18 14 12 11
L 10 10 10 10 10 10 1F
M 11 1B 15 15 11 11 11
N 11 19 15 13 11 11 11
O 0E 11 11 11 11 11 0E
P 1E 11 11 1E 10 10 10
Q 0E 11 11 11 15 12 0D
R 1E 11 11 1E 14 12 11
S 0F 10 10 0E 01 01 1E
T 1F 04 04 04 04 04 04
U 11 11 11 11 11 11 0E
V 11 11 11 11 11 0A 04
W 11 11 11 15 15 15 0A
X 11 11 0A 04 0A 11 11
Y 11 11 0A 04 04 04 04
Z 1F 01 02 04 08 10 1F
0 0E 11 13 15 19 11 0E
1 04 0C 04 04 04 04 0E
2 0E 11 01 02 04 08 1F
3 1E 01 01 0E 01 01 1E
4 02 06 0A 12 1F 02 02
5 1F 10 10 1E 01 01 1E
6 0E 10 10 1E 11 11 0E
7 1F 01 02 04 08 08 08
8 0E 11 11 0E 11 11 0E
9 0E 11 11 0F 01 01 0E
- 00 00 00 1F 00 00 00
. 00 00 00 00 00 0C 0C
: 00 0C 0C 00 0C 0C 00
/ 01 01 02 04 08 10 10
% 19 1A 02 04 08 0B 13
? 0E 11 01 02 04 00 04
_ 00 00 00 00 00 00 1F
+ 00 04 04 1F 04 04 00'''.splitlines():
    k,*v=line.split(); rows=[int(x,16) for x in v]
    FONT[k]=bytes(sum(((rows[y] >> (4-x)) & 1)<<y for y in range(7)) for x in range(5))
FONT[' ']=bytes(5)


def read(path):
    with open(path) as f: return f.read().strip()


def command(*args, timeout=4):
    try:
        return subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=timeout, text=True).strip()
    except (OSError, subprocess.SubprocessError): return ''


def decode(s):
    try: return json.loads(s)
    except (ValueError, TypeError): return None


def interfaces():
    data=decode(command('ubus','call','network.interface','dump',timeout=2))
    return data.get('interface',[]) if isinstance(data,dict) else []


def uci(name, field): return command('uci','-q','get','network.'+name+'.'+field,timeout=2)


def bus_number():
    if C['i2c_bus']!='auto': return int(C['i2c_bus'])
    paths=glob.glob('/sys/bus/platform/devices/11004000.i2c/i2c-*')
    if len(paths)!=1: raise OSError('Controller 11004000.i2c non disponibile; verificare U-Boot')
    return int(paths[0].rsplit('-',1)[1])


class OLED:
    def __init__(self):
        self.fd=os.open('/dev/i2c-%d'%bus_number(),os.O_RDWR)
        try:
            a=C['address']; fcntl.ioctl(self.fd,0x0703,int(a,0) if isinstance(a,str) else a)
            self.cmd(0xae,0xd5,0x80,0xa8,0x3f,0xd3,0,0x40,0x8d,0x14,0x20,0,
                     0xa0 if C['flip'] else 0xa1,0xc0 if C['flip'] else 0xc8,
                     0xda,0x12,0x81,max(0,min(255,int(C['contrast']))),0xd9,0xf1,
                     0xdb,0x40,0xa4,0xa6,0x2e)
            self.show(['']*8); self.cmd(0xaf)
        except Exception:
            os.close(self.fd); raise
    def write(self,data):
        if os.write(self.fd,data)!=len(data): raise OSError('I2C short write')
    def cmd(self,*data): self.write(bytes([0,*data]))
    def show(self,lines,bars=None):
        frame=render(lines,bars)
        self.cmd(0x21,0,127,0x22,0,7)
        for p in range(0,1024,32): self.write(b'\x40'+frame[p:p+32])
    def close(self): os.close(self.fd)


def render(lines,bars=None):
    buf=bytearray(1024)
    for row,line in enumerate(lines[:8]):
        for col,ch in enumerate(line.upper()[:21]):
            i=row*128+col*6
            buf[i:i+5]=FONT.get(ch,FONT['?'])
    if bars is not None:
        # Rightmost 21 pixels of row 0, five ascending bars.
        for i in range(5):
            h=i+2
            val=((1<<h)-1)<<(7-h) if i<bars else 0x40
            x=107+4*i
            buf[x:x+3]=bytes([val])*3
    return bytes(buf)


def num(v):
    try:
        x=float(str(v).split()[0]); return x if math.isfinite(x) else None
    except (ValueError,TypeError,IndexError): return None


def valid(v,lo,hi):
    x=num(v); return x if x is not None and lo<=x<=hi else None


def signal_record(kind,metrics,quality=None):
    kind=str(kind).lower(); tech='5G' if ('5g' in kind or kind=='nr') else ('LTE' if kind in ('lte','4g') else kind.upper()[:4])
    rp=valid(metrics.get('rsrp'),-160,-30)
    ri=valid(metrics.get('rssi',metrics.get('signal')),-150,-20)
    rq=valid(metrics.get('rsrq'),-50,10)
    sn=valid(metrics.get('sinr',metrics.get('snr')),-40,60)
    if rp is not None: level=rp; label='RSRP'; thresholds=(-120,-110,-100,-90,-80)
    elif ri is not None: level=ri; label='RSSI'; thresholds=(-110,-100,-90,-80,-70)
    else: level=None; label=''; thresholds=()
    q=valid(quality,0,100)
    bars=sum(level>=x for x in thresholds) if level is not None else (min(5,int((q+19)//20)) if q is not None else None)
    return dict(tech=tech,level=level,label=label,rq=rq,sn=sn,sn_label='SINR' if 'sinr' in metrics else 'SNR',quality=q,bars=bars)


def parse_qmi(data):
    records=data if isinstance(data,list) else [data]
    results=[signal_record(x.get('type','CELL'),x) for x in records if isinstance(x,dict)]
    results=[x for x in results if x['level'] is not None]
    return next((x for x in results if x['tech']=='5G'),results[0] if results else None)


def parse_mm(data,quality=None):
    if not isinstance(data,dict): data={}
    sig=data.get('modem',{}).get('signal',{})
    for k in ('5g','lte','umts','gsm','cdma','evdo'):
        if isinstance(sig.get(k),dict):
            r=signal_record(k,sig[k],quality)
            if r['level'] is not None: return r
    return signal_record('CELL',{},quality) if valid(quality,0,100) is not None else None


def technology(value):
    v=str(value).lower()
    if any(x in v for x in ('5g','nr5g','nr-5g','5gnr','nr5','nr5g')): return '5G'
    if re.search(r'\bnr\b',v): return '5G'
    if 'lte' in v or '4g' in v: return '4G'
    if any(x in v for x in ('umts','wcdma','hspa','3g')): return '3G'
    if any(x in v for x in ('gsm','edge','gprs','2g')): return '2G'
    return ''


def modem_signal():
    mode=C['modem_backend']
    if mode=='off': return None
    # Prefer the daemon API, never open its QMI control device directly.
    if mode in ('auto','mm') and shutil.which('mmcli'):
        ids=re.findall(r'/Modem/(\d+)',command('mmcli','-L',timeout=3))
        mid=str(C['modem_id'])
        if mid=='auto': mid=ids[0] if len(ids)==1 else ''
        if mid and mid in ids:
            info=decode(command('mmcli','-m',mid,'-J',timeout=3)) or {}
            if not isinstance(info,dict): info={}
            q=info.get('modem',{}).get('generic',{}).get('signal-quality',{})
            q=q.get('value') if isinstance(q,dict) else q
            r=parse_mm(decode(command('mmcli','-m',mid,'--signal-get','-J',timeout=3)),q) or signal_record('CELL',{})
            generic=info.get('modem',{}).get('generic',{})
            gpp=info.get('modem',{}).get('3gpp',{})
            r['operator']=gpp.get('operator-name') or gpp.get('operator-code')
            r['tech']=technology(generic.get('access-technologies')) or r['tech']
            if gpp.get('registration-state') in ('idle','searching','denied','unknown'):
                r.update(tech='NO REG',level=None,quality=None,bars=None)
            return r
        if ids or mode=='mm': return None
    if mode not in ('auto','qmi') or not shutil.which('uqmi'): return None
    # Do not race a running ModemManager, even if its CLI returned no data.
    if command('pidof','ModemManager',timeout=2): return None
    dev=C['qmi_device']
    if not dev:
        # Only use a modem explicitly configured for netifd QMI.
        names=[x.get('interface','') for x in interfaces() if x.get('proto')=='qmi']
        if C['modem_interface']: names=[C['modem_interface']]
        if len(names)==1 and uci(names[0],'proto')=='qmi': dev=uci(names[0],'device')
        if not dev and mode=='qmi':
            devices=glob.glob('/dev/cdc-wdm*')+glob.glob('/dev/wwan*qmi*')
            if len(devices)==1: dev=devices[0]
    if not dev or not os.path.exists(dev): return None
    r=parse_qmi(decode(command('uqmi','-d',dev,'--get-signal-info',timeout=5)))
    serving=decode(command('uqmi','-d',dev,'--get-serving-system',timeout=5)) or {}
    if not isinstance(serving,dict): serving={}
    if not r and not serving: return None
    r=r or signal_record('CELL',{})
    r['operator']=serving.get('plmn_description')
    if not r['operator'] and serving.get('plmn_mcc') is not None and serving.get('plmn_mnc') is not None:
        r['operator']='%03d-%02d'%(int(serving['plmn_mcc']),int(serving['plmn_mnc']))
    r['tech']='5G' if r['tech']=='5G' else (technology(serving.get('radio_interface')) or r['tech'])
    if serving.get('registration') not in (None,'registered'):
        r.update(tech='NO REG',level=None,quality=None,bars=None)
    return r


class SignalThread(threading.Thread):
    def __init__(self): super().__init__(daemon=True); self.value=None
    def run(self):
        while True:
            try: self.value=modem_signal()
            except Exception as e: self.value=None; print('Modem:',e,file=sys.stderr,flush=True)
            time.sleep(max(5,float(C['signal_seconds'])))


class Monitor:
    def __init__(self): self.cpu_old=None
    def cpu(self):
        try:
            v=list(map(int,read('/proc/stat').splitlines()[0].split()[1:9])); now=(sum(v),v[3]+v[4]); old=self.cpu_old; self.cpu_old=now
            if old and now[0]>old[0]: return max(0,min(100,100*(1-(now[1]-old[1])/(now[0]-old[0]))))
        except (OSError,ValueError,IndexError): pass
        return None
    def ram(self):
        try:
            m={k.split(':')[0]:int(k.split()[1]) for k in read('/proc/meminfo').splitlines() if len(k.split())>=2}
            t=m['MemTotal']; a=m.get('MemAvailable',m.get('MemFree',0)); return (100*(t-a)/t,(t-a)*1024,t*1024)
        except (OSError,ValueError,KeyError,ZeroDivisionError): return None
    def temp(self):
        z=C['thermal_zone']
        paths=glob.glob('/sys/class/thermal/thermal_zone*') if z=='auto' else [z if str(z).startswith('/') else '/sys/class/thermal/thermal_zone'+str(z)]
        vals=[]
        for p in paths:
            try:
                typ=read(p+'/type').lower(); v=int(read(p+'/temp'))/1000
                if -20<=v<=150: vals.append((typ,v))
            except (OSError,ValueError): pass
        if not vals: return None
        cpu=[v for t,v in vals if any(k in t for k in ('cpu','soc','ap-thermal'))]
        return max(cpu or [v for _,v in vals])


def size(n):
    for u in ('B','K','M','G','T','P'):
        if n<1024 or u=='P': return ('%.1f'%n)+u
        n/=1024


def rate(v):
    if v>=1e9: return '%.2f GBPS'%(v/1e9)
    if v>=1e6: return '%.1f MBPS'%(v/1e6)
    if v>=1e3: return '%.1f KBPS'%(v/1e3)
    return '%.0f BPS'%v


def fmt(v): return '--' if v is None else str(round(v))



def ubus(obj, method, args=None):
    cmd=['ubus','call',obj,method]
    if args is not None: cmd.append(json.dumps(args))
    return decode(command(*cmd,timeout=2))


def wwan_device(ins):
    explicit=C['wwan_device']
    if explicit: return explicit if os.path.isdir('/sys/class/net/'+explicit) else ''
    name=C['wwan_interface']
    if name=='auto' and C.get('modem_interface'): name=C['modem_interface']
    up=[x for x in ins if x.get('up') and x.get('l3_device')]
    if name!='auto': return next((x['l3_device'] for x in up if x.get('interface')==name),'')
    for x in up:
        if x.get('proto') in ('qmi','mbim','modemmanager','ncm','3g') or x.get('interface','').lower() in ('wwan','cellular','mobile','lte','5g'):
            return x['l3_device']
    for x in up:
        if x['l3_device'].startswith(('wwan','rmnet')): return x['l3_device']
    return '' # never substitute wired WAN


def wireless():
    data=ubus('network.wireless','status')
    out={}
    if isinstance(data,dict):
        for radio,info in data.items():
            if not isinstance(info,dict): continue
            for iface in info.get('interfaces',[]):
                dev=iface.get('ifname'); cfg=iface.get('config') or {}
                if not dev or not os.path.isdir('/sys/class/net/'+dev): continue
                if cfg.get('mode') not in ('ap','sta','mesh','adhoc',None): continue
                out[dev]={'dev':dev,'ssid':cfg.get('ssid') or cfg.get('mesh_id') or dev,'mode':cfg.get('mode','?'),'clients':None}
    if not out:
        # Fallback for wireless interfaces not described by netifd.
        for dev in sorted(set(re.findall(r'^\s*Interface\s+(\S+)',command('iw','dev'),re.M))):
            txt=command('iw','dev',dev,'info',timeout=2)
            mode=re.search(r'^\s*type\s+(.*)',txt,re.M)
            if not mode or mode[1] not in ('AP','managed','mesh point','IBSS'): continue
            ssid=re.search(r'^\s*ssid\s+(.*)',txt,re.M)
            out[dev]={'dev':dev,'ssid':ssid[1] if ssid else dev,'mode':{'AP':'ap','managed':'sta'}.get(mode[1],mode[1]),'clients':None}
    for dev,w in out.items():
        if w['mode']=='sta':
            txt=command('iw','dev',dev,'link',timeout=2)
            if txt: w['clients']=1 if txt.startswith('Connected to ') else (0 if 'Not connected' in txt else None)
            continue
        d=ubus('iwinfo','assoclist',{'device':dev})
        if isinstance(d,dict) and isinstance(d.get('results'),list):
            w['clients']=len(d['results']); continue
        d=ubus('hostapd.'+dev,'get_clients')
        if isinstance(d,dict) and isinstance(d.get('clients'),dict):
            w['clients']=sum(isinstance(c,dict) and bool(c.get('assoc',c.get('authorized',False))) for c in d['clients'].values()); continue
        try:
            txt=subprocess.check_output(['iw','dev',dev,'station','dump'],stderr=subprocess.DEVNULL,timeout=2,text=True)
            w['clients']=len(re.findall(r'^Station\s+',txt,re.M))
        except (OSError,subprocess.SubprocessError): pass
    return [out[k] for k in sorted(out)]


def mount_decode(s):
    return re.sub(r'\\([0-7]{3})',lambda m:chr(int(m[1],8)),s)


def disks():
    paths=C['disk_paths']
    if not paths:
        paths=['/overlay' if os.path.ismount('/overlay') else '/']
        try:
            for line in read('/proc/self/mountinfo').splitlines():
                a,b=line.split(' - ',1); left=a.split(); right=b.split()
                path=mount_decode(left[4]); fs,source=right[:2]
                if path in ('/','/rom','/overlay') or fs in ('squashfs','tmpfs','devtmpfs','overlay'): continue
                if source.startswith('/dev/') or fs in ('ubifs','btrfs','zfs','nfs','nfs4','cifs','fuseblk'):
                    if path not in paths: paths.append(path)
        except (OSError,ValueError,IndexError): pass
    out=[]; seen=set()
    for path in paths:
        try:
            if path not in ('/','/overlay') and not os.path.ismount(path): raise OSError('not mounted')
            st=os.stat(path); v=os.statvfs(path); used=v.f_blocks-v.f_bfree; total=used+v.f_bavail
            if not C['disk_paths'] and st.st_dev in seen: continue
            seen.add(st.st_dev)
            out.append((path,100*used/total if total else 0,v.f_bavail*v.f_frsize))
        except OSError: out.append((path,None,None))
    return out


def status_path(pid):
    try:
        args=open('/proc/%s/cmdline'%pid,'rb').read().decode(errors='replace').split('\0')
        cwd=os.readlink('/proc/%s/cwd'%pid)
        if '--status' in args: return os.path.join(cwd,args[args.index('--status')+1])
        if '--config' in args:
            path=os.path.join(cwd,args[args.index('--config')+1])
            for line in read(path).splitlines():
                try: v=shlex.split(line,comments=True)
                except ValueError: continue
                if len(v)>1 and v[0] in ('status','--status'): return os.path.join(cwd,v[1])
    except (OSError,ValueError,IndexError): pass
    return ''


def vpn_file(path):
    # Read-only: never modify VPN config, send signals or touch management sockets.
    try:
        if time.time()-os.stat(path).st_mtime>float(C['vpn_status_max_age']): return 'STALE'
        with open(path) as f: lines=f.read(1024*1024).splitlines()
    except OSError: return 'N/D'
    if not lines or lines[-1].strip()!='END': return 'N/D'
    if any(l.startswith(('HEADER,CLIENT_LIST','HEADER\tCLIENT_LIST')) for l in lines):
        return '%d CLIENT'%sum(l.startswith(('CLIENT_LIST,','CLIENT_LIST\t')) for l in lines)
    if 'OpenVPN CLIENT LIST' in lines:
        start=next((i+1 for i,l in enumerate(lines) if l.startswith('Common Name,')),None)
        if start is not None:
            end=next((i for i in range(start,len(lines)) if lines[i]=='ROUTING TABLE'),None)
            if end is not None: return '%d CLIENT'%sum(bool(l.strip()) for l in lines[start:end])
    # Point-to-point statistics do not prove a live handshake.
    if lines[0].startswith('OpenVPN STATISTICS'): return 'STAT OK'
    return 'N/D'


def vpn_management(path):
    # Opt-in only: dedicated local management server socket, not management-client.
    try:
        if not stat.S_ISSOCK(os.stat(path).st_mode): return None
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
            conn.settimeout(1.5); conn.connect(path)
            conn.sendall(b'state\n')
            end=time.monotonic()+2; data=b''
            while time.monotonic()<end and len(data)<65536:
                chunk=conn.recv(4096)
                if not chunk: break
                data+=chunk
                if b'ENTER PASSWORD' in data or b'\nEND' in data: break
            lines=data.decode(errors='replace').splitlines()
            if 'END' not in lines: return None
            for line in reversed(lines):
                fields=line.strip().split(',')
                if len(fields)>2 and fields[0].isdigit():
                    state=fields[1]
                    if state=='CONNECTED': return 'UP' if fields[2]=='SUCCESS' else 'CONNECTED'
                    if state in ('RECONNECTING','CONNECTING','WAIT','AUTH','GET_CONFIG','ASSIGN_IP','ADD_ROUTES','TCP_CONNECT','RESOLVE','EXITING'): return state
    except (OSError,ValueError): pass
    return None


def vpns():
    d=ubus('service','list',{'name':'openvpn'})
    instances=(d or {}).get('openvpn',{}).get('instances',{}) if isinstance(d,dict) else {}
    out=[]; seen=set(); configured=C['vpn_status_files']; sockets=C['vpn_management_sockets']
    def detail(name,path,running):
        if not running: return 'N/D'
        v=vpn_file(path) if path else 'N/D'
        if name in sockets:
            state=vpn_management(sockets[name])
            if state: return state+' '+v if 'CLIENT' in v else state
        return v
    for name,i in sorted(instances.items()):
        running=bool(i.get('running')); pid=i.get('pid'); seen.add(str(pid))
        path=configured.get(name) or (status_path(pid) if running and pid else '')
        out.append((name,'RUN' if running else 'STOP',detail(name,path,running)))
    for pid in command('pidof','openvpn',timeout=2).split():
        if pid in seen: continue
        name='PID '+pid; path=configured.get(name) or status_path(pid)
        out.append((name,'RUN',detail(name,path,True)))
    return out


CELL_PROTOS=('qmi','mbim','modemmanager','ncm','3g')
VPN_PROTOS=('openconnect','openvpn','wireguard','gre','gretap','ipip','sit','ip6gre','ip6tnl','l2tp')

def ipv4_addr(i):
    for a in i.get('ipv4-address',[]):
        v=a.get('address','')
        try: socket.inet_pton(socket.AF_INET,v); return v
        except (OSError,ValueError): pass
    return ''

def wan_zone_names():
    # Query only firewall zone names/networks, not VPN or modem credentials.
    result=set()
    for line in command('uci','-q','show','firewall',timeout=3).splitlines():
        m=re.fullmatch(r'firewall\.([^=]+)=zone',line)
        if not m: continue
        base='firewall.'+m[1]+'.'
        if command('uci','-q','get',base+'name',timeout=2) in C['wan_zones']:
            result.update(command('uci','-q','get',base+'network',timeout=2).split())
    return result

def wan_inventory(ins):
    selected=C['wan_interfaces']
    zones=set() if selected else wan_zone_names()
    wwan=wwan_device(ins)
    out={}
    for i in ins:
        name=i.get('interface',''); proto=i.get('proto','')
        dev=i.get('l3_device') or i.get('device') or ''
        # Exclude overlay VPNs automatically; explicit selections override this.
        if not name or (not selected and proto in VPN_PROTOS): continue
        cellular=proto in CELL_PROTOS or (bool(wwan) and dev==wwan) or name.lower() in ('wwan','cellular','mobile','lte','5g')
        default=any(str(r.get('mask'))=='0' and r.get('target') in ('0.0.0.0','::') for r in i.get('route',[]))
        auto=name in zones or name.lower().startswith(('wan','wwan')) or cellular or default
        if not (name in selected if selected else auto): continue
        physical=i.get('device') or uci(name,'device') or uci(name,'ifname')
        out[name]={'name':name,'dev':dev,'physical':physical,'up':bool(i.get('up')),'ip':ipv4_addr(i),'cell':cellular}
    for name in selected:
        out.setdefault(name,{'name':name,'dev':'','physical':'','up':False,'ip':'','cell':False})
    if wwan and not any(w['dev']==wwan for w in out.values()) and not selected:
        out['wwan']={'name':'wwan','dev':wwan,'physical':'','up':True,'ip':'','cell':True}
    # A common IPv6 alias (wan6) shares the same actual L3 interface.
    # Do not duplicate its traffic or optical readings unless explicitly selected.
    if not selected:
        for name,w in list(out.items()):
            if w['dev'] and not w['ip'] and any(
                n!=name and x['dev']==w['dev'] and x['ip']
                for n,x in out.items()):
                del out[name]
    return [out[k] for k in sorted(out)]

def openconnects(ins):
    out=[]
    for i in ins:
        if i.get('proto')!='openconnect': continue
        name=i.get('interface','?')
        dev=i.get('l3_device') or i.get('device') or ''
        # UP is netifd state, not an end-to-end reachability test.
        status='UP' if i.get('up') and dev else ('CONNECTING' if i.get('pending') else 'DOWN')
        out.append((name,status,dev,ipv4_addr(i)))
    pids=command('pidof','openconnect',timeout=2).split()
    if not out:
        out.extend(('PID '+p,'RUN N/D','','') for p in pids if p.isdigit())
    return sorted(out)


# BEGIN OLED OCSERV ADDON
def ocserv_status():
    """Read only active server sessions through the local occtl socket."""
    binary=shutil.which('occtl')
    if not binary:
        if shutil.which('ocserv') or command('pidof','ocserv','ocserv-main',timeout=2):
            return {'state':'OCCTL MANCANTE','clients':[],'other':0}
        return None
    args=[binary,'--json','--no-pager']
    sock=C.get('ocserv_socket','')
    if sock: args+=['--socket-file',str(sock)]
    args+=['show','users']
    raw=command(*args,timeout=4)
    data=decode(raw)
    if not isinstance(data,list) or any(not isinstance(x,dict) or 'State' not in x for x in data):
        return {'state':'DATI N/D','clients':[],'other':0}
    clients=[]; other=0
    for index,x in enumerate(data):
        if str(x.get('State','')).strip().lower()!='connected':
            other+=1
            continue
        # Do not keep full session IDs, session cookies, public source addresses,
        # advertised routes, credentials, or any of the other occtl fields.
        uid=str(x.get('ID',index))
        if not uid.isdigit(): uid=str(index)
        name=str(x.get('Username') or 'N/D')[:128]
        dev=str(x.get('Device') or 'N/D')[:32]
        duration=str(x.get('_Last connected at') or x.get('_Session started at') or 'N/D')[:32]
        ip4=str(x.get('IPv4') or '')
        ip6=str(x.get('IPv6') or '')
        try: socket.inet_pton(socket.AF_INET,ip4)
        except (OSError,ValueError): ip4=''
        try: socket.inet_pton(socket.AF_INET6,ip6)
        except (OSError,ValueError): ip6=''
        clients.append({'id':uid,'name':name,'dev':dev,'ip4':ip4,'ip6':ip6,'duration':duration})
    clients.sort(key=lambda x:(x['name'].lower(),int(x['id'])))
    return {'state':'UP','clients':clients,'other':other}


def ocserv_pages(server):
    if server is None:
        return []
    if server.get('state')!='UP':
        return [('ocserv:summary','OCSERV SERVER',[(server.get('state','DATI N/D'),None),('CLIENT ATTIVI N/D',None)])]
    users=server['clients']
    rows=[('SERVER UP',None),('CLIENT ATTIVI '+str(len(users)),None)]
    if not users: rows.append(('NESSUN CLIENT',None))
    if server['other']: rows.append(('ALTRE SESSIONI '+str(server['other']),None))
    pages=[('ocserv:summary','OCSERV SERVER',rows)]
    for i,x in enumerate(users):
        details=[(x['name'],None),('UP '+x['dev'],None)]
        if x['ip4']:
            details.extend([('IP '+x['ip4'],None),('DUR '+x['duration'],None)])
        elif x['ip6']:
            # 21 glyphs per body row: fit a full IPv6 across two rows.
            ip=x['ip6']
            details.extend([(ip[:21],None),(ip[21:],None)])
        else:
            details.extend([('IP N/D',None),('DUR '+x['duration'],None)])
        pages.append(('ocserv:client:'+x['id'],'OCSERV CLIENT',details))
    return pages
# END OLED OCSERV ADDON

def wan_key(w):
    return (w['name'],w['dev'],w['ip'],w['up'])

def public_ip(w):
    if not C['public_ip_enabled'] or not C['public_ip_url'].startswith('https://'): return ''
    if not w['up'] or not w['dev'] or not shutil.which('curl'): return ''
    # Binding by name is strict; never retry without binding or through a proxy.
    v=command('curl','-q','-4','--silent','--show-error','--fail','--noproxy','*',
              '--interface','if!'+w['dev'],'--connect-timeout','4','--max-time','8',
              '--max-filesize','256',C['public_ip_url'],timeout=10)
    try:
        b=socket.inet_pton(socket.AF_INET,v)
        a,c,d,e=b
        # Reject private, loopback, link-local, CGNAT, multicast and reserved ranges.
        if a in (0,10,127) or a>=224 or (a==100 and 64<=c<=127) or (a==169 and c==254) or (a==172 and 16<=c<=31) or (a==192 and c==168) or (a==198 and c in (18,19)): return ''
        return v
    except (OSError,ValueError): return ''

def physical_ports(w):
    override=C['optical_devices'].get(w['name'])
    if override: return [override] if isinstance(override,str) else list(override)
    seen=set(); result=[]
    def visit(dev):
        if not dev or dev in seen or '/' in dev or not os.path.isdir('/sys/class/net/'+dev): return
        seen.add(dev)
        lowers=glob.glob('/sys/class/net/'+dev+'/lower_*')
        if lowers:
            for x in lowers: visit(os.path.basename(x)[6:])
        elif '.' in dev and os.path.isdir('/sys/class/net/'+dev.rsplit('.',1)[0]):
            visit(dev.rsplit('.',1)[0])
        else: result.append(dev)
    for dev in (w['physical'],w['dev']):
        for d in dev.split(): visit(d)
    return result

def optical_data(link,dom,forced=False):
    speed=re.search(r'^\s*Speed:\s*(\d+)\s*Mb/s',link,re.M|re.I)
    connected=re.search(r'^\s*Link detected:\s*(yes|no)',link,re.M|re.I)
    module=bool(re.search(r'^\s*Identifier\s*:.*(?:SFP|QSFP)',dom,re.M|re.I))
    fibre=bool(re.search(r'^\s*Port:\s*(?:FIBRE|FIBER)',link,re.M|re.I))
    connector=re.search(r'^\s*Connector\s*:\s*(.*)',dom,re.M|re.I)
    copper=bool(connector and re.search(r'copper|rj45|no separable',connector[1],re.I))
    tx=[]; rx=[]
    for line in dom.splitlines():
        # Current optical power only; ignore alarm/warning thresholds.
        if ':' not in line: continue
        label,value=line.split(':',1); label=label.strip().lower()
        if any(x in label for x in ('alarm','warning','threshold','bias')): continue
        if not re.search(r'(?:dbm)\b',value,re.I): continue
        v=re.search(r'(-?\d+(?:\.\d+)?|[-+]?inf)\s*dBm',value,re.I)
        if not v: continue
        if re.search(r'laser output power|laser tx power|transmit.*optical power|tx optical power|tx power',label): dest=tx
        elif re.search(r'receiver signal average optical power|receiver signal oma|laser rx power|receive.*optical power|rx optical power|rx power',label): dest=rx
        else: continue
        dest.append((v[1].upper(), 'OMA' if 'oma' in label else ''))
    if not (forced or tx or rx or fibre or (module and not copper)): return None
    return {'speed':int(speed[1]) if speed else None,'link':connected[1].lower() if connected else '?','tx':tx,'rx':rx,'extra':dom_extra(dom)}

def optics(w):
    out=[]; forced=w['name'] in C['optical_devices']
    for port in physical_ports(w):
        link=command('ethtool',port,timeout=3) if shutil.which('ethtool') else ''
        dom=command('ethtool','-m',port,timeout=3) if shutil.which('ethtool') else ''
        d=optical_data(link,dom,forced)
        if d is not None: out.append((port,d))
    return out

class WanDetails(threading.Thread):
    def __init__(self,inventory,kind):
        super().__init__(daemon=True); self.inventory=inventory; self.kind=kind; self.value={}
    def run(self):
        cache={}
        while True:
            wanted=self.inventory.value[4]; now=time.monotonic()
            keys={wan_key(w) for w in wanted}
            cache={k:v for k,v in cache.items() if k in keys}
            for w in wanted:
                key=wan_key(w)
                interval=max(30,float(C['public_ip_seconds'])) if self.kind=='ip' else max(10,float(C['optical_seconds']))
                if key not in cache or now-cache[key][0]>=interval:
                    try: v=public_ip(w) if self.kind=='ip' else optics(w)
                    except Exception: v='' if self.kind=='ip' else []
                    cache[key]=(time.monotonic(),v)
                    self.value={k:item[1] for k,item in cache.items()}
            self.value={k:item[1] for k,item in cache.items()}
            time.sleep(2)

class Inventory(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True); self.value=('',[],[],[],[],[],None)
    def run(self):
        while True:
            try:
                ins=interfaces()
                self.value=(wwan_device(ins),wireless(),disks(),vpns(),wan_inventory(ins),openconnects(ins),ocserv_status())
            except Exception as e: print('Inventory:',e,file=sys.stderr,flush=True)
            time.sleep(max(2,float(C['inventory_seconds'])))


class Rates:
    def __init__(self): self.old={}; self.values={}
    def update(self,devices):
        for dev in set(devices)-{''}:
            try:
                path='/sys/class/net/'+dev+'/statistics/'
                t=time.monotonic(); rx=int(read(path+'rx_bytes')); tx=int(read(path+'tx_bytes'))
                old=self.old.get(dev); self.old[dev]=(t,rx,tx)
                self.values[dev]=((rx-old[1])*8/(t-old[0]),(tx-old[2])*8/(t-old[0])) if old and t>old[0] and rx>=old[1] and tx>=old[2] else None
            except (OSError,ValueError): self.old.pop(dev,None); self.values[dev]=None
        for dev in (set(self.old)|set(self.values))-set(devices): self.old.pop(dev,None); self.values.pop(dev,None)


def clean(s):
    value=str(s)
    if unicodedata is not None: value=unicodedata.normalize('NFKD',value)
    else: value=value.translate(str.maketrans('àèéìòùÀÈÉÌÒÙ','aeeiouAEEIOU'))
    return ''.join(ch if ch in FONT else ' ' for ch in value.encode('ascii','replace').decode().upper())


def header(s):
    s=s or {}; op=C['operator_override'] or s.get('operator') or 'OPERATORE N/D'
    tech=s.get('tech') or 'N/D'; tech={'LTE':'4G','NO REG':'NREG'}.get(tech,tech)
    top=clean(op)[:12].ljust(12)+' '+clean(tech)[:4]
    if s.get('level') is not None: second='%s %s DBM'%(s['label'],fmt(s['level']))
    elif s.get('quality') is not None: second='SEGNALE %s%%'%fmt(s['quality'])
    else: second='SEGNALE N/D'
    return [top,second],s.get('bars')


def body_pages(m,inv,rates,cpu,ips=None,optic=None):
    dev,wifi,storage,vpn,wans,oc=inv[:6]
    ocserver=inv[6] if len(inv)>6 else None
    ips=ips or {}; optic=optic or {}
    ram=m.ram(); temp=m.temp()
    pages=[('system','SISTEMA',[(f'TEMP {fmt(temp)} C',None),(f'CPU {fmt(cpu)}%',cpu),
              (f'RAM {fmt(ram[0])}% {size(ram[1])}' if ram else 'RAM N/D',ram[0] if ram else None)])]
    for i in range(0,max(1,len(storage)),2):
        rows=[]
        for path,pct,free in storage[i:i+2]:
            label='OVERLAY' if path=='/overlay' else (path if len(path)<=21 else path[-21:])
            rows.extend([(label,None),('%s%% LIB %s'%(fmt(pct),size(free)) if free is not None else 'NON MONTATO',pct)])
        pages.append(('disk'+str(i),'DISCHI',rows or [('NESSUN DISCO',None)]))
    for i in range(0,max(1,len(vpn)),2):
        rows=[]
        for name,state,detail in vpn[i:i+2]: rows.extend([(name,None),(state+' '+detail,None)])
        pages.append(('vpn'+str(i),'OPENVPN',rows or [('NESSUNA ISTANZA',None)]))
    def netrows(device):
        r=rates.values.get(device)
        return [('RX '+(rate(r[0]) if r else '--'),None),('TX '+(rate(r[1]) if r else '--'),None)]
    for name,status,device,ip in oc:
        rows=[(name,None),(status+' '+device,None)]
        if ip: rows.append(('IP '+ip,None))
        else: rows.append(('IP N/D',None))
        pages.append(('oc:'+name,'OC IN USCITA',rows))
    if not oc and ocserver is None: pages.append(('oc:none','OC IN USCITA',[('NESSUNA ISTANZA',None)]))
    pages.extend(ocserv_pages(ocserver))
    for w in wans:
        name=w['name']; key=wan_key(w)
        ip=ips.get(key,'')
        label=('WWAN ' if w['cell'] else 'WAN ')+name
        # The WAN body has four rows, keeping the complete IPv4 visible.
        rows=[(name+' '+('UP' if w['up'] else 'DOWN'),None),
              ('PUB '+ip if ip else 'IP PUB N/D',None)]
        rows+=netrows(w['dev']) if w['up'] else [('RX --',None),('TX --',None)]
        pages.append(('wan:'+name,label,rows))
        if not ip and w['ip']:
            pages.append(('wanlocal:'+name,'IP WAN '+name,[('IP ASSEGNATO',None),(w['ip'],None),('PUB NON VERIFICATO',None)]))
        for port,d in optic.get(key,[]):
            t=d['tx']; r=d['rx']; lanes=max(1,len(t),len(r))
            def power(values,i):
                if i>=len(values): return 'N/D'
                val,kind=values[i]; return val+' DBM'+(' OMA' if kind else '')
            speed=d['speed']
            speedstr=rate(speed*1000000) if speed is not None else 'N/D'
            for i in range(lanes):
                rows=[(port+(' L'+str(i+1) if lanes>1 else ''),None),
                      ('LINK '+('DOWN' if d['link']=='no' else speedstr),None),
                      ('TX OPT '+power(t,i),None),('RX OPT '+power(r,i),None)]
                pages.append(('optic:'+name+':'+port+':'+str(i),'OTTICA '+name,rows))
    if not wans: pages.append(('wan:none','WAN / WWAN',[('NESSUNA WAN RILEVATA',None)]))
    for w in wifi:
        count=w['clients']; label='PEER' if w['mode']=='sta' else 'CLIENT'
        pages.append(('wifi:'+w['dev'],'WLAN '+w['dev'],[(w['ssid'],None),(label+' '+fmt(count),None)]+netrows(w['dev'])))
    if not wifi: pages.append(('wifi:none','WLAN',[('NESSUNA WLAN ATTIVA',None)]))
    return pages


def render_page(head,bars,page,index,total):
    buf=bytearray(1024)
    def pixel(x,y,on=True):
        if 0<=x<128 and 0<=y<64:
            pos=y//8*128+x; bit=1<<(y%8)
            if on: buf[pos]|=bit
            else: buf[pos]&=255^bit
    def text(x,y,value,limit=128):
        for c in clean(value):
            if x+5>limit: break
            for dx,b in enumerate(FONT.get(c,FONT['?'])):
                for dy in range(7):
                    if b & (1<<dy): pixel(x+dx,y+dy)
            x+=6
    text(0,0,head[0],106); text(0,8,head[1])
    if bars is not None:
        for i in range(5):
            for x in range(107+4*i,110+4*i):
                for y in range(7-(i+2)+1,8):
                    if i<bars or y==7: pixel(x,y)
    for x in range(128): pixel(x,16)
    _,title,rows=page
    suffix='%d/%d'%(index+1,total); sx=128-6*len(suffix)
    text(0,19,title,sx-3); text(sx,19,suffix)
    for j,(label,pct) in enumerate(rows[:4]):
        y=29+j*9
        if pct is not None:
            # Keep bar only if the complete label fits on the left.
            if len(clean(label))<=14:
                text(0,y,label,86)
                for x in range(89,128): pixel(x,y+1); pixel(x,y+6)
                for yy in range(y+1,y+7): pixel(89,yy); pixel(127,yy)
                for x in range(90,90+int(37*max(0,min(100,pct))/100)):
                    for yy in range(y+2,y+6): pixel(x,yy)
                continue
        text(0,y,label)
    return bytes(buf)


def write_frame(oled,frame):
    oled.cmd(0x21,0,127,0x22,0,7)
    for p in range(0,1024,32): oled.write(b'\x40'+frame[p:p+32])


def main():
    if os.path.isfile(CONFIG):
        with open(CONFIG) as f: C.update(json.load(f))
    if '--ocserv-diagnose' in sys.argv:
        print(json.dumps(ocserv_status(),indent=2)); return
    if '--diagnose' in sys.argv:
        print('CONFIG:',json.dumps(C,indent=2))
        try: print('I2C:',bus_number())
        except OSError as e: print('I2C:',e)
        ins=interfaces()
        print('MODEM:',modem_signal()); print('WWAN:',wwan_device(ins)); print('WLAN:',wireless()); print('DISCHI:',disks()); print('VPN:',vpns()); print('OPENCONNECT:',openconnects(ins))
        for w in wan_inventory(ins):
            print('WAN:',w); print('IP PUB:',public_ip(w) or 'N/D'); print('OTTICA:',optics(w))
        return
    console='--console' in sys.argv
    lock=None
    if not console:
        lock=open('/var/run/oled-monitor.lock','w')
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError: print('Monitor gia attivo',file=sys.stderr); return
    m=Monitor(); sig=SignalThread(); sig.start(); inventory=Inventory(); inventory.start(); rates=Rates(); ip_worker=WanDetails(inventory,'ip'); opt_worker=WanDetails(inventory,'opt'); ip_worker.start(); opt_worker.start()
    controller=Controller(C,console)
    oled=None; last_error=-100
    try:
        while True:
            started=time.monotonic(); controller.reload(); inv=inventory.value
            rates.update([inv[0]]+[w['dev'] for w in inv[1]]+[w['dev'] for w in inv[4] if w['up']])
            pages=body_pages(m,inv,rates,m.cpu(),ip_worker.value,opt_worker.value)
            additional,alarm=extras(inv,sig.value,opt_worker.value,controller.worker.pages)
            page,index,total,available,alerting=controller.select(pages+additional,alarm,started)
            head,bars=header(sig.value)
            frame=render_page(head,bars,page,index,total)
            if console: print('\n'.join(head+[page[1]+' %d/%d'%(index+1,total)]+[x[0] for x in page[2]])+'\n',flush=True)
            else:
                try:
                    if oled is None: oled=OLED()
                    controller.hardware(oled,frame,write_frame)
                except OSError as e:
                    if oled is not None: oled.close(); oled=None
                    if started-last_error>30: print('OLED:',e,file=sys.stderr,flush=True); last_error=started
            controller.publish(frame,page,available,alarm,oled is not None)
            time.sleep(max(0.05,max(0.25,float(C['refresh_seconds']))-(time.monotonic()-started)))
    except KeyboardInterrupt: pass
    finally:
        if oled is not None: oled.close()

if __name__=='__main__': main()
