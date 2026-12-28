#!/usr/bin/env python3
"""Installer for BPI-R4 Health Monitor. Existing OLED and FanR4 are not modified by default."""
import argparse,os,sys,stat,json,tempfile,subprocess,time
from pathlib import Path
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE/'root/usr/local/bin'))
import bpi_health_core as h
import bpi_health_advanced as adv
SERVICE=Path('/etc/init.d/bpi-health')
RPCD=Path('/etc/init.d/rpcd')
OLED=Path('/etc/init.d/oled-monitor')
OLED_SOURCE=Path('/usr/local/bin/oled_control.py')
CONFIG=h.CONFIG
TARGETS={
 '/usr/local/bin/bpi_health_core.py':0o644,
 '/usr/local/bin/bpi_health_advanced.py':0o644,
 '/usr/local/bin/bpi_health_bridge.py':0o644,
 '/usr/local/bin/bpi_healthd.py':0o755,
 '/usr/libexec/rpcd/bpi_health':0o755,
 '/etc/init.d/bpi-health':0o755,
 '/usr/share/rpcd/acl.d/luci-app-bpi-health.json':0o644,
 '/usr/share/luci/menu.d/luci-app-bpi-health.json':0o644,
 '/www/luci-static/resources/view/bpi-health/dashboard.js':0o644,
 str(CONFIG):0o600,
 str(adv.CONFIG):0o600,
 str(adv.SECRETS):0o600,
 str(adv.AT_CONFIG):0o600
}
OLD="    pages.extend(wireguard)\n    return pages,alarm"
NEW="""    pages.extend(wireguard)
    # BEGIN BPI HEALTH BRIDGE: share already acquired metrics, no new I2C or modem queries.
    try:
        from bpi_health_bridge import publish as health_publish
        health_publish(sig,optical)
    except Exception:
        pass
    # END BPI HEALTH BRIDGE
    return pages,alarm"""
def transform(s,remove=False):
    if '    # BEGIN BPI HEALTH OLED PAGES' in s:
        plain=transform_pages(s,True)
        return transform_pages(transform(plain,remove),False)
    a,b=(NEW,OLD) if remove else (OLD,NEW)
    if s.count(b)==1 and a not in s:return s
    if s.count(a)!=1:raise ValueError('Codice OLED non riconosciuto; nessuna modifica automatica.')
    v=s.replace(a,b,1);compile(v,str(OLED_SOURCE),'exec')
    return v
PAGE_LINE='    return pages,alarm'
PAGE_BLOCK='''    # BEGIN BPI HEALTH OLED PAGES
    try:
        from bpi_health_bridge import health_pages
        pages.extend(health_pages())
    except Exception:
        pass
    # END BPI HEALTH OLED PAGES
    return pages,alarm'''
def transform_pages(s,remove=False):
    a,b=(PAGE_BLOCK,PAGE_LINE) if remove else (PAGE_LINE,PAGE_BLOCK)
    if not remove and PAGE_BLOCK in s:return s
    if remove and PAGE_BLOCK not in s:return s
    # Exact hook in extras; don't match other functions.
    try:start=s.index('def extras(');end=s.index('\nclass Controller:',start)
    except ValueError:raise ValueError('Codice OLED non riconosciuto; nessuna modifica automatica.')
    part=s[start:end]
    if part.count(a)!=1:raise ValueError('Hook OLED non riconosciuto')
    out=s[:start]+part.replace(a,b,1)+s[end:]
    compile(out,str(OLED_SOURCE),'exec')
    return out
def check_target(p):
    if p.is_symlink() or (p.exists() and not p.is_file()):raise RuntimeError('Percorso inatteso: '+str(p))
def command(p,arg,check=True):
    return subprocess.run([str(p),arg],check=check,timeout=40)
def running(p):return p.is_file() and command(p,'running',False).returncode==0
def enabled(p):return p.is_file() and command(p,'enabled',False).returncode==0
def refresh():
    for p in Path('/tmp').glob('luci-indexcache*'):
        if p.is_file() and not p.is_symlink():p.unlink()
    command(RPCD,'restart')
    web=Path('/etc/init.d/uhttpd')
    if web.is_file():command(web,'restart')
def preflight():
    if not Path('/etc/openwrt_release').is_file():raise RuntimeError('Solo OpenWrt')
    if not Path('/www/luci-static/resources').is_dir() or not RPCD.is_file():raise RuntimeError('LuCI e rpcd necessari')
    data={}
    for s,mode in TARGETS.items():
        p=Path(s);check_target(p)
        defaults={CONFIG:(h.DEFAULT,h.config),adv.CONFIG:(adv.DEFAULT,adv.config),adv.SECRETS:(adv.DEFAULT_NOTIFY,adv.notify_config),adv.AT_CONFIG:(adv.DEFAULT_AT,adv.at_config)}
        if p in defaults:
            default,validate=defaults[p]
            if p.exists():validate();continue
            data[p]=(json.dumps(default,indent=2)+'\n').encode()
        else:
            data[p]=(BASE/'root'/s.lstrip('/')).read_bytes()
            if p.suffix=='.py' or p.name=='bpi_health':compile(data[p],s,'exec')
            if p.suffix=='.json':json.loads(data[p])
    return data
def write(p,b,mode):
    p.parent.mkdir(parents=True,exist_ok=True)
    h.atomic_bytes(p,b,mode)
def make_backup(paths,tag,was_running=False,was_enabled=False):
    d=Path(tempfile.mkdtemp(prefix=tag,dir='/root'));d.chmod(0o700)
    entries=[]
    for i,p in enumerate(paths):
        check_target(p)
        item=dict(path=str(p),exists=p.is_file(),file=str(i),mode=0o600)
        if p.is_file():
            item['mode']=stat.S_IMODE(p.stat().st_mode)
            (d/str(i)).write_bytes(p.read_bytes());(d/str(i)).chmod(0o600)
        entries.append(item)
    (d/'manifest.json').write_text(json.dumps(dict(entries=entries,running=was_running,enabled=was_enabled),indent=2));(d/'manifest.json').chmod(0o600)
    return d
def restore(d,paths,tag):
    d=d.resolve()
    if d.parent!=Path('/root') or not d.name.startswith(tag) or d.stat().st_uid!=0 or d.stat().st_mode&0o077:raise RuntimeError('Backup non riconosciuto')
    m=json.loads((d/'manifest.json').read_text())
    e=m['entries']
    if [x['path'] for x in e]!=[str(p) for p in paths]:raise RuntimeError('Manifest non valido')
    data={}
    for i,x in enumerate(e):
        p=Path(x['path']);check_target(p)
        if type(x['exists']) is not bool or x['file']!=str(i) or type(x['mode']) is not int or not 0<=x['mode']<=0o777:raise RuntimeError('Manifest non valido')
        if x['exists']:data[p]=(d/str(i)).read_bytes()
    for x in e:
        p=Path(x['path'])
        if x['exists']:write(p,data[p],x['mode'])
        elif p.exists():p.unlink()
    return m
def install():
    data=preflight();was_running=running(SERVICE);was_enabled=enabled(SERVICE)
    paths=[Path(s) for s in TARGETS]
    backup=make_backup(paths,'bpi-health-backup-',was_running,was_enabled)
    print('Backup:',backup,flush=True)
    try:
        for p,b in data.items():write(p,b,TARGETS[str(p)])
        command(SERVICE,'enable');command(SERVICE,'restart')
        for _ in range(12):
            time.sleep(2)
            snapshot=h.fresh(h.STATUS,20)
            if running(SERVICE) and snapshot and snapshot.get('version')==h.VERSION:break
        else:raise RuntimeError('Collector v2 non in esecuzione o snapshot assente')
        refresh()
    except Exception:
        if SERVICE.is_file():
            command(SERVICE,'stop',False);command(SERVICE,'disable',False)
        restore(backup,paths,'bpi-health-backup-')
        if SERVICE.is_file():
            if was_enabled:command(SERVICE,'enable',False)
            if was_running:command(SERVICE,'start',False)
        try:refresh()
        except Exception:pass
        raise
    print('Installato: Stato > BPI-R4 Health Monitor. LuCI riavviata: rientrare se necessario.')
    print('Storico disponibile dopo i primi campioni; bridge OLED opzionale: sh install.sh --oled-bridge')
    print('Rollback: sh install.sh --rollback '+str(backup))
def bridge(remove=False,pages=False):
    if not OLED_SOURCE.is_file() or not OLED.is_file():raise RuntimeError('OLED Monitor LuCI non trovato')
    if not Path('/usr/local/bin/bpi_health_bridge.py').is_file():raise RuntimeError('Installare prima Health Monitor')
    check_target(OLED_SOURCE);old=OLED_SOURCE.read_text();new=(transform_pages if pages else transform)(old,remove)
    if old==new:print('Stato del bridge già conforme.');return
    was_running=running(OLED);b=make_backup([OLED_SOURCE],'bpi-health-oled-backup-',was_running)
    print('Backup OLED:',b,flush=True)
    try:
        write(OLED_SOURCE,new.encode(),stat.S_IMODE(OLED_SOURCE.stat().st_mode))
        if was_running:
            command(OLED,'restart');time.sleep(2)
            if not running(OLED):raise RuntimeError('Servizio OLED non in esecuzione')
    except Exception:
        restore(b,[OLED_SOURCE],'bpi-health-oled-backup-')
        if was_running:command(OLED,'restart',False)
        raise
    print('Bridge OLED '+('rimosso' if remove else 'installato')+'. Nessuna nuova interrogazione modem o I2C.')
def main():
    if os.geteuid()!=0 or not Path('/etc/openwrt_release').is_file():raise RuntimeError('Eseguire da root su OpenWrt')
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group()
    g.add_argument('--check',action='store_true');g.add_argument('--oled-bridge',action='store_true')
    g.add_argument('--remove-oled-bridge',action='store_true');g.add_argument('--oled-pages',action='store_true');g.add_argument('--remove-oled-pages',action='store_true');g.add_argument('--rollback',type=Path)
    a=p.parse_args()
    if a.check:
        preflight();print('OK: prerequisiti e sorgenti validi; nessuna modifica.')
        if OLED_SOURCE.is_file():
            try:transform(OLED_SOURCE.read_text());print('Bridge OLED compatibile (facoltativo).')
            except (ValueError,SyntaxError):print('Bridge OLED non riconosciuto; installazione indipendente possibile.')
        return
    if a.oled_pages or a.remove_oled_pages:bridge(a.remove_oled_pages,pages=True);return
    if a.oled_bridge or a.remove_oled_bridge:bridge(a.remove_oled_bridge);return
    if a.rollback:
        # Validate source backup manifest before stopping service.
        d=a.rollback.resolve()
        if d.parent!=Path('/root') or not d.name.startswith('bpi-health-backup-') or d.stat().st_uid!=0 or d.stat().st_mode&0o077:raise RuntimeError('Backup non valido')
        m=json.loads((d/'manifest.json').read_text())
        if [x['path'] for x in m['entries']]!=list(TARGETS):raise RuntimeError('Manifest non valido')
        if OLED_SOURCE.is_file() and PAGE_BLOCK in OLED_SOURCE.read_text():raise RuntimeError('Rimuovere prima le pagine OLED v2: sh install.sh --remove-oled-pages')
        if OLED_SOURCE.is_file() and NEW in OLED_SOURCE.read_text() and not any(x['path']=='/usr/local/bin/bpi_health_bridge.py' and x['exists'] for x in m['entries']):raise RuntimeError('Rimuovere prima il bridge: sh install.sh --remove-oled-bridge')
        if SERVICE.is_file():command(SERVICE,'stop',False);command(SERVICE,'disable',False)
        m=restore(d,[Path(k) for k in TARGETS],'bpi-health-backup-')
        if SERVICE.is_file():
            if m['enabled']:command(SERVICE,'enable')
            if m['running']:command(SERVICE,'start')
        refresh();print('Rollback completato. I dati RAM restano fino al riavvio.');return
    install()
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,TypeError,RuntimeError,SyntaxError,subprocess.SubprocessError) as e:sys.exit(str(e))
