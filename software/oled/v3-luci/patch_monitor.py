#!/usr/bin/env python3
"""Patch only known OLED v3 anchors. Refuse incompatible local variants."""
import argparse, sys
from pathlib import Path
import ocserv_addon
MARKER='# OLED LUCI CONTROL V1'
EDITS=(
("CONFIG = '/etc/oled-monitor-v3.json'", MARKER+"\nfrom oled_control import Controller, extras, dom_extra\nCONFIG = '/etc/oled-monitor-v3.json'"),
("return {'speed':int(speed[1]) if speed else None,'link':connected[1].lower() if connected else '?','tx':tx,'rx':rx}",
 "return {'speed':int(speed[1]) if speed else None,'link':connected[1].lower() if connected else '?','tx':tx,'rx':rx,'extra':dom_extra(dom)}"),
("    oled=None; last_error=-100; index=0; deadline=time.monotonic()+max(1,float(C['page_seconds'])); current=None",
 "    controller=Controller(C,console)\n    oled=None; last_error=-100"),
("            started=time.monotonic(); inv=inventory.value", "            started=time.monotonic(); controller.reload(); inv=inventory.value"),
("""            pages=body_pages(m,inv,rates,m.cpu(),ip_worker.value,opt_worker.value); keys=[p[0] for p in pages]
            index=keys.index(current) if current in keys else 0
            if started>=deadline:
                index=(index+1)%len(pages); deadline=started+max(1,float(C['page_seconds']))
            page=pages[index]; current=page[0]; head,bars=header(sig.value)""",
"""            pages=body_pages(m,inv,rates,m.cpu(),ip_worker.value,opt_worker.value)
            additional,alarm=extras(inv,sig.value,opt_worker.value,controller.worker.pages)
            page,index,total,available,alerting=controller.select(pages+additional,alarm,started)
            head,bars=header(sig.value)
            frame=render_page(head,bars,page,index,total)"""),
("page[1]+' %d/%d'%(index+1,len(pages))","page[1]+' %d/%d'%(index+1,total)"),
("                    write_frame(oled,render_page(head,bars,page,index,len(pages)))",
 "                    controller.hardware(oled,frame,write_frame)"),
("            time.sleep(max(0.05,max(0.25,float(C['refresh_seconds']))-(time.monotonic()-started)))",
 "            controller.publish(frame,page,available,alarm,oled is not None)\n            time.sleep(max(0.05,max(0.25,float(C['refresh_seconds']))-(time.monotonic()-started)))"),
)
def transform(source):
    if MARKER in source:raise ValueError('Modulo OLED LuCI già presente: non sovrascrivo.')
    if ocserv_addon.MARKER not in source:
        source=ocserv_addon.transform(source)
    for old,new in EDITS:
        if source.count(old)!=1:
            raise ValueError('Versione locale non riconosciuta nel punto: '+old.splitlines()[0][:110])
        source=source.replace(old,new,1)
    compile(source,'oled-monitor.py','exec')
    return source

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source');p.add_argument('output',nargs='?')
    a=p.parse_args()
    try:
        s=transform(Path(a.source).read_text(encoding='utf-8'))
        if a.output:Path(a.output).write_text(s,encoding='utf-8')
        print('Compatibilità OLED v3 + ocserv: OK')
    except (OSError,ValueError,SyntaxError) as e:sys.exit(str(e))
if __name__=='__main__': main()
