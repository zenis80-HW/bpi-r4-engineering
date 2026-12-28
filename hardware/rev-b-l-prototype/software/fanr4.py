#!/usr/bin/env python3
"""EMC2302 dual fan service and two optional TMP117 sensors (OpenWrt).
No -f: do not use together with kernel hwmon driver.
"""
import argparse, fcntl, json, os, signal, subprocess, sys, time
from pathlib import Path

class EMC:
    def __init__(self,bus,address=0x2e):
        self.bus=str(bus); self.address=hex(address)
    def cmd(self,program,*args):
        return subprocess.check_output([program,'-y',self.bus,self.address,*map(str,args)],
                  timeout=0.8,stderr=subprocess.PIPE,text=True).strip()
    def read(self,reg):
        return int(self.cmd('i2cget',hex(reg),'b'),16)
    def write(self,reg,val):
        self.cmd('i2cset',hex(reg),hex(val),'b')
    def identify(self):
        if (self.read(0xfd),self.read(0xfe))!=(0x36,0x5d):
            raise RuntimeError('Dispositivo diverso da EMC2302, nessuna scrittura')
    def init(self):
        self.identify()
        # open drain, non-inverted, 26 kHz base; no external clock
        self.write(0x20,0x20) # watchdog continuo, 4s
        self.write(0x2a,0)
        self.write(0x2b,0)
        self.write(0x2d,0)
        for k in (0x30,0x40):
            self.write(k+1,1) # no PWM division
            self.write(k+2,0x08) # direct, range 500 RPM, 2 pulses/rev / 5 edges
            self.write(k,255)
        self.read(0x24)
    def speed(self,chan,duty):
        self.write(0x30+0x10*chan,percent_to_raw(duty))
    def rpm(self,chan):
        reg=0x3e+0x10*chan
        # reading high first latches low
        hi=self.read(reg);lo=self.read(reg+1)
        return tach_to_rpm(hi,lo)
    def full(self):
        # perform separate writes even if first fails
        error=None
        for chan in (0,1):
            try:self.speed(chan,100)
            except Exception as e:error=e
        if error:raise error

def percent_to_raw(duty):
    return round(max(0,min(100,duty))*255/100)

def tach_to_rpm(hi,lo):
    count=((hi<<8)|lo)>>3
    return None if count in (0,8191) else round(3932160/count)

def interpolate(curve,temp):
    if temp<=curve[0][0]:return curve[0][1]
    for (a,x),(b,y) in zip(curve,curve[1:]):
        if temp<=b:return round(x+(y-x)*(temp-a)/(b-a))
    return curve[-1][1]

def valid_curve(c):
    if not c or any(len(p)!=2 or not (0<=p[0]<=120 and 0<=p[1]<=100) for p in c):return False
    return all(a[0]<b[0] and a[1]<=b[1] for a,b in zip(c,c[1:]))

def swap_word(word):
    if not 0 <= word <= 0xffff:
        raise ValueError("Valore I2C non valido")
    return ((word & 0xff) << 8) | (word >> 8)

def tmp117_word_to_c(word):
    raw=swap_word(word) # i2cget w returns SMBus little endian; TMP117 sends MSB first
    temp=(raw-65536 if raw & 0x8000 else raw)/128
    if not -55 <= temp <= 150:
        raise ValueError("Temperatura TMP117 non plausibile")
    return temp

class TMP117:
    def __init__(self,bus,address):
        if address not in (0x48,0x49,0x4a,0x4b):
            raise ValueError("Indirizzo TMP117 non valido")
        self.bus=str(bus);self.address=hex(address)
    def word(self,reg):
        result=subprocess.check_output(
            ['i2cget','-y',self.bus,self.address,hex(reg),'w'],
            timeout=0.8,stderr=subprocess.PIPE,text=True).strip()
        return int(result,16)
    def temperature(self):
        if (swap_word(self.word(0x0f)) & 0xfff)!=0x117:
            raise RuntimeError("Dispositivo non TMP117: "+self.address)
        return tmp117_word_to_c(self.word(0x00))

def select_duty(c,cpu,external,manual=None,starting=False):
    # external=[] selects CPU-only commissioning. Both enabled sensors are required.
    samples=[cpu]+external
    if starting or any(t is None for t in samples):
        return [100,100]
    if max(samples)>=float(c.get('emergency_c',80)):
        return [100,100]
    if manual is not None:
        return list(manual)
    temps=[cpu,cpu] if not external else list(external) # surface temperatures; CPU remains a global emergency override
    return [interpolate(c['curve1'],temps[0]),interpolate(c['curve2'],temps[1])]

def temp_read(path):
    t=float(Path(path).read_text().strip())/1000
    if not -20<=t<=125:raise ValueError('Temperatura non plausibile')
    return t

def publish(file,status):
    dst=Path(file); tmp=dst.with_suffix('.tmp')
    tmp.write_text(json.dumps(status,ensure_ascii=False)+'\n');os.replace(tmp,dst)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',default='/etc/fanr4.json')
    parser.add_argument('--manual',nargs=2,type=int,metavar=('FAN1','FAN2'))
    parser.add_argument('--probe',action='store_true')
    a=parser.parse_args()
    c=json.loads(Path(a.config).read_text())
    bus=int(c['bus']); interval=float(c.get('interval',1))
    if not 0.4<=interval<=1.2:raise ValueError('intervallo richiesto 0.4..1.2 s')
    if not all(valid_curve(c[k]) for k in ('curve1','curve2')):raise ValueError('curve non valide')
    if a.manual and any(not 0<=x<=100 for x in a.manual):raise ValueError('PWM 0..100')
    addresses=[int(str(a),0) for a in c.get('external_sensors',[])]
    if len(addresses) not in (0,2) or len(set(addresses))!=len(addresses):
        raise ValueError('external_sensors: usare [] oppure due indirizzi TMP117 distinti')
    sensors=[TMP117(bus,addr) for addr in addresses]
    lock=open('/var/lock/fanr4.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    emc=EMC(bus)
    if a.probe:
        emc.identify()
        print('EMC2302 OK, indirizzo 0x2e; rev',hex(emc.read(0xff)))
        for sensor in sensors:
            print('TMP117',sensor.address,round(sensor.temperature(),2),'°C')
        return
    stop=False
    def halt(*_):
        nonlocal stop
        stop=True
    signal.signal(signal.SIGTERM,halt);signal.signal(signal.SIGINT,halt)
    active=False; identified=False; fault_counts=[0,0]; good_cycles=0; warm_until=0
    outfile=c.get('status_file','/tmp/fanr4-status.json')
    while not stop:
        loop=time.monotonic()
        try:
            if not active:
                emc.identify();identified=True;emc.init()
                warm_until=time.monotonic()+3; active=True;fault_counts=[0,0];good_cycles=0
            status=emc.read(0x24)
            if status&0x80:
                emc.init();warm_until=time.monotonic()+3
            # Fan rotation telemetry
            rpm=[emc.rpm(0),emc.rpm(1)]
            err=None
            try:t=temp_read(c['thermal_path'])
            except (OSError,ValueError) as e:
                t=None;err='sensore temperatura non disponibile'
            ext=[]
            for sensor in sensors:
                try:
                    ext.append(sensor.temperature())
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
                    ext.append(None)
                    err='TMP117 '+sensor.address+' non disponibile: entrambe al 100%'
            desired=select_duty(c,t,ext,a.manual,time.monotonic()<warm_until)
            samples=[t]+ext
            if all(x is not None for x in samples) and max(samples)>=float(c.get('emergency_c',80)):
                err='Soglia di emergenza temperatura: entrambe al 100%'
            if time.monotonic()>=warm_until:
                for i in (0,1):
                    fault_counts[i]=fault_counts[i]+1 if desired[i]>=30 and (rpm[i] is None or rpm[i]<int(c.get('min_rpm',500))) else 0
            if max(fault_counts)>=2:
                desired=[100,100];err='TACH assente o sotto soglia: entrambe al 100%'
            for i,v in enumerate(desired):
                emc.speed(i,v)
            publish(outfile,{'timestamp':int(time.time()),'temperature_c':t,'external_temperatures_c':{sensor.address:temp for sensor,temp in zip(sensors,ext)},'pwm_percent':desired,'rpm':rpm,
                    'fan_status':status,'warning':err,'connected':True})
            if err and good_cycles%20==0:print(err,file=sys.stderr,flush=True)
            good_cycles+=1
            time.sleep(max(0,interval-(time.monotonic()-loop)))
        except Exception as e:
            print(f'fanr4: {e}; tentativo 100%, pausa watchdog',file=sys.stderr,flush=True)
            # Never write an unidentified address.
            if identified:
                # Restore full speed if the device can still be reached.
                try:emc.full()
                except Exception:pass
            active=False;identified=False
            try:publish(outfile,{'timestamp':int(time.time()),'connected':False,'warning':str(e),'rpm':[None,None],'pwm_percent':[None,None]})
            except OSError:pass
            # Do NOT issue I2C traffic to this address for >4s.
            for _ in range(50):
                if stop:break
                time.sleep(.1)
    if identified:
        try:emc.full()
        except Exception:pass
if __name__=='__main__':main()
