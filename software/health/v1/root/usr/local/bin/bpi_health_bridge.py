"""Optional OLED producer: share existing signal and optical telemetry, no new I/O to hardware."""
import time
import bpi_health_core as h
_last=0
def publish(sig,optical):
    global _last
    now=time.monotonic()
    if now-_last<10:return
    _last=now
    modem={}
    if isinstance(sig,dict) and sig:
        tech=h.txt(sig.get('tech'),32); key='5g' if tech.lower()=='5g' else ('lte' if tech.lower() in ('lte','4g') else 'cell')
        band=dict(tech=key,rsrp=None,rssi=None,rsrq=h.metric(sig.get('rq')),sinr=None,snr=None)
        if sig.get('label')=='RSRP':band['rsrp']=h.metric(sig.get('level'))
        if sig.get('label')=='RSSI':band['rssi']=h.metric(sig.get('level'))
        if sig.get('sn_label')=='SINR':band['sinr']=h.metric(sig.get('sn'))
        if sig.get('sn_label')=='SNR':band['snr']=h.metric(sig.get('sn'))
        modem=dict(operator=h.txt(sig.get('operator'),64),technology=tech,quality_pct=h.metric(sig.get('quality')),bands=[band])
    ports=[]
    if isinstance(optical,dict):
        for key,items in list(optical.items())[:24]:
            if not isinstance(items,list):continue
            for port,d in items[:8]:
                if not h.ifname(port) or not isinstance(d,dict):continue
                def power(k):
                    return [n for x in d.get(k,[])[:8] if isinstance(x,(tuple,list)) and x and (n:=h.num(x[0])) is not None]
                extra=d.get('extra') or {}
                ports.append(dict(port=port,logical=h.txt(key[0],32) if isinstance(key,tuple) and key else '',
                    speed_mbps=h.metric(d.get('speed')),link=h.txt(d.get('link'),8),
                    tx_dbm=power('tx'),rx_dbm=power('rx'),temp_c=h.metric(extra.get('temp')),
                    voltage_v=h.metric(extra.get('voltage')),bias_ma=[x for x in extra.get('bias',[])[:8] if h.finite(x)]))
    h.secure_run()
    h.atomic_json(h.BRIDGE,dict(timestamp=int(time.time()),modem=modem,optics=ports[:16]))
