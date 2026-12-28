#!/usr/bin/env python3
"""Install OLED LuCI into an existing v3 service; preserve config and support rollback."""
import argparse, os, sys, shutil, tempfile, subprocess, json, stat, time
from pathlib import Path
import patch_monitor, oled_control as ctrl
HERE=Path(__file__).resolve().parent
MONITOR=Path('/usr/local/bin/oled-monitor.py')
LEGACY=Path('/etc/oled-monitor-v3.json')
SERVICE=Path('/etc/init.d/oled-monitor')
RPCD=Path('/etc/init.d/rpcd')
CONFIG=ctrl.CONFIG
FILES={
    MONITOR:0o755,
    Path('/usr/local/bin/oled_control.py'):0o644,
    CONFIG:0o600,
    Path('/usr/libexec/rpcd/oled_luci'):0o755,
    Path('/usr/share/rpcd/acl.d/luci-app-oled-monitor.json'):0o644,
    Path('/usr/share/luci/menu.d/luci-app-oled-monitor.json'):0o644,
    Path('/www/luci-static/resources/view/oled/control.js'):0o644,
}
def command(path,arg,check=True):
    return subprocess.run([str(path),arg],check=check,timeout=30)
def is_running():return command(SERVICE,'running',False).returncode==0
def atomic(path,blob,mode):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.'+path.name+'-',dir=str(path.parent))
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(blob);f.flush();os.fsync(f.fileno())
        os.chmod(tmp,mode);os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def no_symlink(path):
    if path.is_symlink():raise RuntimeError('Link simbolico inatteso: '+str(path))
def preflight():
    if not Path('/etc/openwrt_release').is_file():raise RuntimeError('Solo OpenWrt; test offline: vedi tests.')
    if not SERVICE.is_file() or not RPCD.is_file() or not Path('/www/luci-static/resources').is_dir():raise RuntimeError('Servizio oled-monitor e LuCI/rpcd obbligatori')
    for p in FILES:no_symlink(p)
    patched=patch_monitor.transform(MONITOR.read_text(encoding='utf-8'))
    if CONFIG.is_file():settings=ctrl.validate(ctrl.read_json(CONFIG))
    else:settings=ctrl.from_legacy(ctrl.read_json(LEGACY) if LEGACY.is_file() else {})
    data={MONITOR:patched.encode(), Path('/usr/local/bin/oled_control.py'):(HERE/'oled_control.py').read_bytes(),
          CONFIG:(json.dumps(settings,indent=2,ensure_ascii=False)+'\n').encode()}
    for p in FILES:
        if p not in data:data[p]=(HERE/'root'/str(p).lstrip('/')).read_bytes()
    for p,b in data.items():
        if p.suffix=='.py' or p.name=='oled_luci':compile(b,str(p),'exec')
        elif p.suffix=='.json':json.loads(b)
    return data
def make_backup():
    target=Path(tempfile.mkdtemp(prefix='oled-luci-backup-',dir='/root'));os.chmod(target,0o700)
    entries=[]
    for i,p in enumerate(FILES):
        item={'path':str(p),'exists':p.is_file(),'file':str(i),'mode':0o600}
        if p.exists() and not p.is_file():raise RuntimeError('Non è file: '+str(p))
        if p.is_file():
            item['mode']=stat.S_IMODE(p.stat().st_mode)
            (target/str(i)).write_bytes(p.read_bytes());(target/str(i)).chmod(0o600)
        entries.append(item)
    (target/'manifest.json').write_text(json.dumps(entries,indent=2));(target/'manifest.json').chmod(0o600)
    return target
def restore(target):
    target=target.resolve()
    if target.parent!=Path('/root') or not target.name.startswith('oled-luci-backup-') or target.stat().st_uid!=0 or target.stat().st_mode&0o077:
        raise RuntimeError('Backup non riconosciuto o non privato')
    entries=json.loads((target/'manifest.json').read_text())
    if not isinstance(entries,list) or [e['path'] for e in entries]!=[str(p) for p in FILES]:raise RuntimeError('Manifest non valido')
    # Read all backup files before any write.
    blobs={}
    for i,e in enumerate(entries):
        if e['file']!=str(i) or type(e['mode']) is not int or not 0<=e['mode']<=0o777 or type(e['exists']) is not bool:raise RuntimeError('Manifest non valido')
        p=Path(e['path']);no_symlink(p)
        if e['exists']:blobs[p]=(target/str(i)).read_bytes()
    for e in entries:
        p=Path(e['path'])
        if e['exists']:atomic(p,blobs[p],e['mode'])
        elif p.exists():p.unlink()
def refresh_luci():
    for p in Path('/tmp').glob('luci-indexcache*'):
        if p.is_file() and not p.is_symlink():p.unlink()
    command(RPCD,'restart')
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--rollback',type=Path)
    a=parser.parse_args()
    if os.geteuid()!=0:sys.exit('Eseguire da root sul router.')
    if a.rollback:
        running=is_running()
        restore(a.rollback)
        if running:command(SERVICE,'restart')
        refresh_luci()
        print('Rollback completato. Configurazione originale ripristinata.');return
    data=preflight()
    if a.check:
        print('OK: versione oled-monitor compatibile; nessuna modifica eseguita.');return
    running=is_running();target=make_backup();print('Backup:',target,flush=True)
    try:
        for p,b in data.items():atomic(p,b,FILES[p])
        if running:
            command(SERVICE,'restart')
            # Check process existence, not actual OLED illumination.
            time.sleep(2)
            if not is_running():raise RuntimeError('Il servizio non risulta in esecuzione')
        refresh_luci()
    except Exception:
        if running:command(SERVICE,'stop',False)
        restore(target)
        if running:command(SERVICE,'start',False)
        try:refresh_luci()
        except Exception:pass
        raise
    print('Installato: LuCI > Servizi > OLED Monitor. Accedere di nuovo se necessario.')
    if not running:print('Servizio non precedentemente attivo: avviarlo da LuCI quando desiderato.')
    print('Per ripristinare: python3 install.py --rollback '+str(target))
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,TypeError,RuntimeError,subprocess.SubprocessError,SyntaxError) as e:sys.exit(str(e))
