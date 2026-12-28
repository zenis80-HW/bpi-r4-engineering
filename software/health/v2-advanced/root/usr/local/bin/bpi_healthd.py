#!/usr/bin/python3
import time,threading,signal,sys,os,fcntl
import bpi_health_core as h
import bpi_health_advanced as a

class Worker(threading.Thread):
    def __init__(self,name,fn,interval=60):
        super().__init__(daemon=True);self.name=name;self.fn=fn;self.interval=interval
        self.snapshot={};self.cfg=dict(h.DEFAULT,**a.DEFAULT);self.stop_event=threading.Event()
    def run(self):
        while not self.stop_event.is_set():
            start=time.monotonic()
            try:
                data=self.fn(self.cfg);self.snapshot=dict(timestamp=int(time.time()),data=data,error='')
                if self.name in ('wan_probe','at') and type(data.get('interval')) is int:self.interval=data['interval']
            except Exception:
                self.snapshot=dict(timestamp=int(time.time()),data={},error='Raccolta non riuscita')
            self.stop_event.wait(max(5,self.interval-(time.monotonic()-start)))
    def data(self):
        d=self.snapshot.copy()
        d['fresh']=bool(d.get('timestamp') and -2<=time.time()-d['timestamp']<=max(2*self.interval+30,90))
        if not d['fresh']:d['data']={}
        return d

def run():
    h.secure_run()
    lock=open(h.RUN/'daemon.lock','a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:raise RuntimeError('Collector già attivo')
    stop=threading.Event()
    signal.signal(signal.SIGTERM,lambda *_:stop.set());signal.signal(signal.SIGINT,lambda *_:stop.set())
    cpu=h.CPURate();net=h.NetRate();alarms=h.Alarms();probe_alarms=a.ProbeAlarms();notifier=a.Notifier();cfg=dict(h.DEFAULT);acfg=dict(a.DEFAULT)
    workers=[Worker('network',lambda c:h.network(),30),Worker('wifi',lambda c:h.wifi(),60),
             Worker('modem',h.modem,30),Worker('vpn',lambda c:h.vpn(),45),Worker('optics',h.optics,60),
             Worker('wan_probe',a.wan,60),Worker('wifi_detail',lambda c:a.wifi_detail() if c['wifi_detail'] else {'available':False},90),
             Worker('mm_detail',lambda c:a.mm_details(c) if c['mm_detail'] else {'available':False},120),
             Worker('at',lambda c:a.at_details(),120),Worker('storage',lambda c:a.persist(c,time.time()),45),
             Worker('notifications',lambda c:notifier.poll(),15),Worker('services',lambda c:a.services(),45)]
    try:cfg=h.config()
    except (OSError,ValueError,TypeError):pass
    try:acfg=a.config()
    except (OSError,ValueError,TypeError):pass
    for w in workers:w.cfg=dict(cfg,**acfg);w.start()
    next_history=0;count=0
    while not stop.is_set():
        start=time.monotonic();err=''
        try:cfg=h.config()
        except (OSError,ValueError,TypeError):err='Configurazione non valida: mantenuta ultima valida'
        try:acfg=a.config()
        except (OSError,ValueError,TypeError):err=(err+' · ' if err else '')+'Configurazione avanzata non valida: mantenuta ultima valida'
        for w in workers:w.cfg=dict(cfg,**acfg)
        try:
            s=h.system(cpu,net);s.update(timestamp=int(time.time()),version=h.VERSION,config_error=err,details={w.name:w.data() for w in workers})
            active,events=alarms.evaluate(s,cfg)
            pactive,pevents=probe_alarms.evaluate(s['details']['wan_probe'],acfg)
            s['alarms']=active+pactive;events=sorted(events+pevents,key=lambda v:v['t'],reverse=True)[:120]
            h.atomic_json(h.STATUS,s);h.atomic_json(h.EVENTS,events);h.atomic_bytes(h.RUN/'metrics.prom',a.metrics(s))
            if start>=next_history:
                count+=1;h.append_history(dict(t=s['timestamp'],v=h.hist_values(s)),count);next_history=start+h.HISTORY_SECONDS
        except Exception as e:
            print('bpi-health: raccolta/salvataggio non riuscito: '+type(e).__name__,file=sys.stderr,flush=True)
        stop.wait(max(0.5,h.SAMPLE_SECONDS-(time.monotonic()-start)))
    for w in workers:w.stop_event.set()

if __name__=='__main__':run()
