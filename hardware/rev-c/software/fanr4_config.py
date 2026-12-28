"""Whitelist and validate LuCI-editable settings. No path or command is editable."""
import math

DEFAULTS={
    'mode':'auto','manual_pwm':[100,100],'emergency_c':80,'min_rpm':500,
    'ntc_offsets_c':[0,0],
    'curve1':[[35,35],[45,45],[55,65],[65,85],[75,100]],
    'curve2':[[35,30],[45,40],[55,60],[65,80],[75,100]]
}
def number(value,lo,hi):
    return type(value) in (int,float) and math.isfinite(value) and lo<=value<=hi

def normalize_control(cfg):
    c={k:cfg.get(k,v) for k,v in DEFAULTS.items()}
    if c['mode'] not in ('auto','manual'):
        raise ValueError('Modalità non valida')
    p=c['manual_pwm']
    if not isinstance(p,list) or len(p)!=2 or not all(type(v) is int and 30<=v<=100 for v in p):
        raise ValueError('PWM manuale: due interi 30..100')
    if not number(c['emergency_c'],40,90):
        raise ValueError('Soglia di emergenza: 40..90 °C')
    if type(c['min_rpm']) is not int or not 100<=c['min_rpm']<=10000:
        raise ValueError('RPM minimi: 100..10000')
    o=c['ntc_offsets_c']
    if not isinstance(o,list) or len(o)!=2 or not all(number(v,-20,20) for v in o):
        raise ValueError('Offset NTC: due numeri da -20 a 20 °C')
    for key in ('curve1','curve2'):
        v=c[key]
        if not isinstance(v,list) or not 2<=len(v)<=12 or not all(isinstance(p,list) and len(p)==2 and number(p[0],0,120) and type(p[1]) is int and 30<=p[1]<=100 for p in v):
            raise ValueError(key+': da 2 a 12 coppie [°C, PWM 30..100]')
        if not all(a[0]<b[0] and a[1]<=b[1] for a,b in zip(v,v[1:])):
            raise ValueError(key+': temperatura crescente e PWM non decrescente')
    return c
