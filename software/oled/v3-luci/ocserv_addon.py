#!/usr/bin/env python3
"""Addon reversibile per OLED Monitor v3: sessioni server OpenConnect (ocserv).

Installazione: python3 /tmp/oled-ocserv-update.py
Verifica senza scritture: python3 /tmp/oled-ocserv-update.py --check
Rimozione: python3 /tmp/oled-ocserv-update.py --remove
Diagnostica: python3 /usr/local/bin/oled-monitor.py --ocserv-diagnose

Non modifica ocserv, VPN, rete, firewall, server web o configurazione OLED.
"""
import argparse
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

MONITOR = Path('/usr/local/bin/oled-monitor.py')
SERVICE = '/etc/init.d/oled-monitor'
MARKER = '# BEGIN OLED OCSERV ADDON'

HELPERS = r'''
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

'''

EDITS = (
    ('def wan_key(w):', HELPERS + 'def wan_key(w):'),
    ("super().__init__(daemon=True); self.value=('',[],[],[],[],[])",
     "super().__init__(daemon=True); self.value=('',[],[],[],[],[],None)"),
    ("self.value=(wwan_device(ins),wireless(),disks(),vpns(),wan_inventory(ins),openconnects(ins))",
     "self.value=(wwan_device(ins),wireless(),disks(),vpns(),wan_inventory(ins),openconnects(ins),ocserv_status())"),
    ('    dev,wifi,storage,vpn,wans,oc=inv\n',
     '    dev,wifi,storage,vpn,wans,oc=inv[:6]\n    ocserver=inv[6] if len(inv)>6 else None\n'),
    ("pages.append(('oc:'+name,'OPENCONNECT',rows))",
     "pages.append(('oc:'+name,'OC IN USCITA',rows))"),
    ("    if not oc: pages.append(('oc:none','OPENCONNECT',[('NESSUNA ISTANZA',None)]))\n",
     "    if not oc and ocserver is None: pages.append(('oc:none','OC IN USCITA',[('NESSUNA ISTANZA',None)]))\n    pages.extend(ocserv_pages(ocserver))\n"),
    ("    if '--diagnose' in sys.argv:\n",
     "    if '--ocserv-diagnose' in sys.argv:\n        print(json.dumps(ocserv_status(),indent=2)); return\n    if '--diagnose' in sys.argv:\n"),
)

def transform(source, reverse=False):
    if not reverse and MARKER in source:
        raise ValueError('Addon gia presente. Non viene applicato una seconda volta.')
    if reverse and MARKER not in source:
        raise ValueError('Addon non presente.')
    edits=reversed(EDITS) if reverse else EDITS
    for old,new in edits:
        if reverse: old,new=new,old
        if source.count(old)!=1:
            raise ValueError('Codice v3 non riconosciuto o personalizzato nel punto: '+old.splitlines()[0][:90])
        source=source.replace(old,new,1)
    compile(source,str(MONITOR),'exec')
    return source

def replace_atomic(path, data, mode):
    tmp=path.with_name(path.name+'.ocserv-tmp-'+str(os.getpid()))
    try:
        with tmp.open('x',encoding='utf-8') as f:
            os.fchmod(f.fileno(),mode)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp.exists(): tmp.unlink()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--remove',action='store_true')
    args=parser.parse_args()
    if os.geteuid()!=0 and not args.check:
        sys.exit('Eseguire da root.')
    try:
        source=MONITOR.read_text(encoding='utf-8')
        new=transform(source,args.remove)
        if args.check:
            print('Controllo compatibilita: OK. Nessun file modificato.')
            return
        if not os.access(SERVICE,os.X_OK):
            sys.exit('Servizio oled-monitor non trovato.')
        mode=stat.S_IMODE(MONITOR.stat().st_mode)
        backupdir=Path('/root/oled-ocserv-backup-'+time.strftime('%Y%m%d-%H%M%S')+'-'+str(os.getpid()))
        backupdir.mkdir(mode=0o700)
        backup=backupdir/'oled-monitor.py'
        backup.write_text(source,encoding='utf-8')
        backup.chmod(0o600)
        print('Backup:',backup,flush=True)
        replace_atomic(MONITOR,new,mode)
        try:
            subprocess.run([SERVICE,'restart'],check=True)
            time.sleep(2)
            subprocess.run([SERVICE,'status'],check=True)
        except (OSError,subprocess.CalledProcessError) as e:
            print('Errore di riavvio: ripristino il monitor originale.',file=sys.stderr)
            replace_atomic(MONITOR,source,mode)
            subprocess.run([SERVICE,'restart'],check=False)
            sys.exit(str(e))
        print('Addon rimosso.' if args.remove else 'Addon OCSERV installato.')
        if not args.remove:
            print('Diagnostica: python3 /usr/local/bin/oled-monitor.py --ocserv-diagnose')
            print('OLED e web 9090 condividono automaticamente le nuove schermate.')
    except (OSError,ValueError,SyntaxError) as e:
        sys.exit(str(e))

if __name__=='__main__': main()
