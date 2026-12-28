#!/usr/bin/env python3
"""OLED LuCI v3 RPC session compatibility hotfix. Run as root on OpenWrt."""
import argparse
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

TARGET = Path('/usr/libexec/rpcd/oled_luci')
RPCD = Path('/etc/init.d/rpcd')
OLD = "    if not isinstance(args,dict):raise ValueError('Argomenti non validi')\n    if method=='set_config' and set(args)=={'config'} and isinstance(args['config'],str):"
NEW = """    if not isinstance(args,dict):raise ValueError('Argomenti non validi')
    # uhttpd supplies this authenticated session metadata automatically.
    # rpcd/uhttpd continue enforcing ACLs; never use this field as authorization.
    if 'ubus_rpc_session' in args:
        if not isinstance(args['ubus_rpc_session'],str):raise ValueError('Metadati sessione non validi')
        del args['ubus_rpc_session']
    if method=='set_config' and set(args)=={'config'} and isinstance(args['config'],str):"""

def transform(source):
    if NEW in source and source.count(NEW)==1:
        return source
    if source.count(OLD)!=1:
        raise ValueError('Versione RPC non riconosciuta. Nessun file modificato.')
    result=source.replace(OLD,NEW,1)
    compile(result,str(TARGET),'exec')
    return result

def atomic_write(path, data, mode):
    fd,tmp=tempfile.mkstemp(prefix='.oled-luci-rpc-',dir=str(path.parent))
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        os.chmod(tmp,mode)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    a=parser.parse_args()
    if os.geteuid()!=0 or not Path('/etc/openwrt_release').is_file():
        raise RuntimeError('Eseguire da root sul router OpenWrt.')
    if TARGET.is_symlink() or not TARGET.is_file() or not RPCD.is_file():
        raise RuntimeError('Modulo OLED LuCI o rpcd non trovato.')
    old=TARGET.read_bytes()
    source=old.decode('utf-8')
    patched=transform(source)
    if a.check:
        print('Compatibile; '+('hotfix già presente' if patched==source else 'hotfix applicabile')+'. Nessuna modifica.')
        return
    if patched==source:
        print('Hotfix già presente; nessuna modifica.')
        return
    mode=stat.S_IMODE(TARGET.stat().st_mode)
    backup=Path(tempfile.mkdtemp(prefix='oled-luci-rpc-backup-',dir='/root'))/'oled_luci'
    backup.write_bytes(old);backup.chmod(0o600)
    print('Backup:',backup,flush=True)
    atomic_write(TARGET,patched.encode('utf-8'),mode)
    try:
        subprocess.run([str(RPCD),'restart'],check=True,timeout=30)
    except (OSError,subprocess.SubprocessError):
        atomic_write(TARGET,old,mode)
        try:subprocess.run([str(RPCD),'restart'],check=False,timeout=30)
        except (OSError,subprocess.SubprocessError):pass
        raise RuntimeError('Riavvio RPC fallito: ripristinato il file precedente.')
    print('Hotfix installato. Accedi nuovamente a LuCI e prova Avanti/Indietro/Rotazione automatica.')
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,RuntimeError,SyntaxError) as e:sys.exit(str(e))
