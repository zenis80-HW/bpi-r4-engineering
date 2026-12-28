import os,sys,time,json,tempfile,copy,unittest,importlib.util,importlib.machinery,io
from pathlib import Path
from unittest.mock import patch,Mock
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'root/usr/local/bin'))
import bpi_health_core as h,bpi_health_bridge as bridge,bpi_healthd as daemon
loader=importlib.machinery.SourceFileLoader('bpi_rpc',str(ROOT/'root/usr/libexec/rpcd/bpi_health'))
spec=importlib.util.spec_from_loader(loader.name,loader);rpc=importlib.util.module_from_spec(spec);loader.exec_module(rpc)
spec=importlib.util.spec_from_file_location('installer',ROOT/'install.py');installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)

def config(**kw):return dict(copy.deepcopy(h.DEFAULT),**kw)
def sample(temp=60):
    return dict(cpu={'cpu':10},cpu_temp_c=temp,thermals=[],memory={'used_pct':40},conntrack={'pct':20},disks=[],nvme=[],fan={'fresh':False},links=[],details={})

class Core(unittest.TestCase):
    def test_validate(self):
        for v in [config(cpu_warn=90,cpu_crit=80),config(expect_fan=1),config(watched_wans=['../x']),config(mm_id='--foo'),config(optics_devices=['-x']),config(extra=True)]:
            with self.assertRaises(ValueError):h.validate(v)
        self.assertEqual(h.validate(config(watched_wans=['wan','wwan']))['watched_wans'],['wan','wwan'])
    def test_cpu_delta_and_reset(self):
        c=h.CPURate();self.assertIsNone(c.collect('cpu 100 0 100 800 0 0 0 0')['cpu'])
        self.assertEqual(c.collect('cpu 120 0 110 870 0 0 0 0')['cpu'],30)
        self.assertIsNone(c.collect('cpu 1 0 1 8 0 0 0 0')['cpu'])
    def test_net_delta(self):
        r=h.NetRate();self.assertIsNone(r.collect('eth0: 100 1 2 3 0 0 0 0 200 1 4 5 0 0 0 0',1)[0]['rx_mbps'])
        d=r.collect('eth0: 250100 1 2 3 0 0 0 0 125200 1 4 5 0 0 0 0',2)[0]
        self.assertEqual(d['rx_mbps'],2);self.assertEqual(d['tx_mbps'],1);self.assertEqual(d['tx_drops'],5)
        self.assertIsNone(r.collect('eth0: 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0',3)[0]['rx_mbps'])
    def test_memory(self):
        self.assertEqual(h.memory('MemTotal: 1000 kB\nMemAvailable: 400 kB')['used_pct'],60)
        self.assertIsNone(h.memory('')['used_pct'])
    def test_thermal(self):
        self.assertEqual(h.cpu_temp([{'type':'wifi','temp_c':90},{'type':'cpu-thermal','temp_c':55}]),(55,'CPU/SoC'))
        self.assertEqual(h.cpu_temp([{'type':'wifi','temp_c':90}]),(None,'N/D'))
    def test_fan_timestamp(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fan';now=int(time.time())
            h.atomic_json(p,{'timestamp':now,'connected':True,'mode':'auto','rpm':[1200,1100],'pwm_percent':[50,55],'external_temperatures_c':{'NTC1':43,'NTC2':46}})
            with patch.object(h,'FAN',p):
                data=h.fan();self.assertTrue(data['fresh']);self.assertEqual(data['ntc1_c'],43)
                h.atomic_json(p,{'timestamp':now-70,'connected':True});self.assertFalse(h.fan()['fresh'])
    def test_interface(self):
        x=h.parse_interfaces({'interface':[{'interface':'wan','proto':'dhcp','l3_device':'eth1','up':True,'route':[{'target':'0.0.0.0','mask':0}],'ipv4-address':[{'address':'10.1.1.2'}]}]})
        self.assertTrue(x[0]['wan']);self.assertTrue(x[0]['default4']);self.assertEqual(x[0]['ipv4'],['10.1.1.2'])
        self.assertIsNone(h.parse_interfaces(None))
    def test_modem_bridge(self):
        with patch.object(h,'bridge',return_value={'modem':{'operator':'TIM','technology':'5G','bands':[{'tech':'5g','rsrp':-89}]}}),patch.object(h,'command') as cmd:
            self.assertEqual(h.modem(config())['operator'],'TIM');cmd.assert_not_called()
    def test_mm(self):
        replies=['/org/freedesktop/ModemManager1/Modem/0',json.dumps({'modem':{'generic':{'access-technologies':['5gnr'],'signal-quality':{'value':'80'}},'3gpp':{'operator-name':'TIM'}}}),json.dumps({'modem':{'signal':{'5g':{'rsrp':'-89 dBm','rsrq':'-10 dB','sinr':'20 dB'}}}})]
        with patch.object(h,'bridge',return_value=None),patch.object(h,'command',side_effect=replies):
            x=h.modem(config());self.assertEqual(x['bands'][0]['rsrp'],-89);self.assertEqual(x['quality_pct'],80)
    def test_no_direct_qmi(self):
        with patch.object(h,'bridge',return_value=None),patch.object(h,'command',return_value='') as cmd:
            self.assertFalse(h.modem(config())['available'])
            cmd.assert_called_once_with('mmcli','-L',timeout=3)
    def test_wifi(self):
        raw={'radio0':{'interfaces':[{'ifname':'phy0-ap0','config':{'ssid':'test','mode':'ap'}}]}}
        with patch.object(h,'ubus',side_effect=[raw,{'htmode':'EHT320','frequency':6115,'channel':33},{'results':[{'signal':-40},{'signal':-60}]}]),patch.object(h,'command',return_value=''):
            d=h.wifi()['radios'][0];self.assertEqual(d['stations'],2);self.assertEqual(d['mean_rssi_dbm'],-50);self.assertEqual(d['band'],'6 GHz');self.assertEqual(d['bandwidth_mhz'],320)
    def test_vpn_privacy(self):
        secret='FAKE_PUBLIC_KEY_SHOULD_NOT_APPEAR'
        with patch.object(h,'command',side_effect=['wg0 '+secret+' '+str(int(time.time())-10),json.dumps([{'State':'connected','Username':'private_name','Cookie':'private_cookie'}])]),patch.object(h,'ubus',return_value={'openvpn':{'instances':{'vpn1':{'running':True}}}}):
            d=h.vpn();self.assertEqual(d['wireguard'][0]['peers'],1);self.assertEqual(d['ocserv']['clients'],1)
            self.assertNotIn(secret,json.dumps(d));self.assertNotIn('private_name',json.dumps(d))
    def test_ddm(self):
        d=h.parse_dom('Laser output power : 0.5 mW / -3 dBm\nReceiver signal average optical power : 0.1 mW / -10 dBm\nModule temperature : 42.25 degrees C\nModule voltage : 3.27 V\nLaser bias current : 5 mA\nModule temperature high alarm threshold : 85 degrees C')
        self.assertEqual(d['temp_c'],42.25);self.assertEqual(d['tx_dbm'],[-3]);self.assertEqual(d['rx_dbm'],[-10]);self.assertEqual(d['bias_ma'],[5])
    def test_bridge_payload(self):
        with tempfile.TemporaryDirectory() as d,patch.object(h,'RUN',Path(d)),patch.object(h,'BRIDGE',Path(d)/'bridge'),patch.object(bridge,'_last',-100):
            os.chmod(d,0o700);bridge.publish({'tech':'5G','level':-90,'label':'RSRP','operator':'TIM','rq':-11,'sn':20,'sn_label':'SINR'}, {('wan','eth2','private_ip',True):[('eth2',{'tx':[('-2','')],'rx':[('-10','')],'extra':{'temp':42,'voltage':3.3,'bias':[4]}})]})
            data=h.read_json(h.BRIDGE);self.assertEqual(data['modem']['bands'][0]['rsrp'],-90);self.assertEqual(data['optics'][0]['temp_c'],42);self.assertNotIn('private_ip',json.dumps(data))
    def test_history(self):
        with tempfile.TemporaryDirectory() as d,patch.object(h,'HISTORY',Path(d)/'history'):
            n=int(time.time())
            for i in range(500):
                h.append_history({'t':n-500*30+i*30,'v':{'cpu.pct':i%100}},i+1)
            data=h.history(24,['cpu.pct','fan.rpm1'])
            self.assertLessEqual(len(data['data']),241);self.assertIn('cpu.pct',data['available'])
            self.assertTrue(all(x[2] is None for x in data['data']))
            with self.assertRaises(ValueError):h.history(24,['../../etc/passwd'])
    def test_alarm_debounce_and_recovery(self):
        a=h.Alarms();cfg=config(alarm_samples=3)
        with patch.object(h,'command'):
            for _ in range(2):self.assertFalse(a.evaluate(sample(90),cfg)[0])
            self.assertEqual(a.evaluate(sample(90),cfg)[0][0]['level'],'critical')
            self.assertFalse(a.evaluate(sample(None),cfg)[0][0]['observed'])
            for _ in range(2):self.assertTrue(a.evaluate(sample(60),cfg)[0])
            active,events=a.evaluate(sample(60),cfg);self.assertFalse(active);self.assertEqual(events[0]['level'],'ok')
    def test_fan_missing_only_when_expected(self):
        a=h.Alarms()
        with patch.object(h,'command'):
            self.assertFalse(a.evaluate(sample(),config(alarm_samples=1))[0])
            out,_=a.evaluate(sample(),config(alarm_samples=1,expect_fan=True));self.assertEqual(out[0]['key'],'fan:status')
    def test_wan_down(self):
        a=h.Alarms();s=sample();s['details']['network']={'fresh':True,'data':{'available':True,'interfaces':[{'name':'wan','up':False}]}}
        with patch.object(h,'command'):
            out,_=a.evaluate(s,config(alarm_samples=1,watched_wans=['wan']));self.assertEqual(out[0]['key'],'wan:wan')
    def test_history_values_no_fake(self):
        s=sample(None);d=h.hist_values(s);self.assertNotIn('cpu.temp_c',d);self.assertNotIn('fan.rpm1',d)
    def test_bridge_transform(self):
        src='def extras(inv,sig,optical,wireguard):\n    pages=[];alarm=None\n'+installer.OLD+'\n'
        changed=installer.transform(src);self.assertEqual(installer.transform(changed),changed);self.assertEqual(installer.transform(changed,True),src)
        with self.assertRaises(ValueError):installer.transform('unknown')
    def test_rpc_session_and_denied(self):
        args={'config':json.dumps(config()),'ubus_rpc_session':'0'*32}
        with patch.object(sys,'stdin',io.StringIO(json.dumps(args))),patch.object(rpc,'save',return_value={'ok':True}) as save,patch.object(rpc,'respond'):
            rpc.main(['call','set_config']);save.assert_called_once_with(config())
        for a in [dict(args,extra=1),dict(args,ubus_rpc_session={})]:
            with patch.object(sys,'stdin',io.StringIO(json.dumps(a))),patch.object(rpc,'save') as save:
                with self.assertRaises(ValueError):rpc.main(['call','set_config'])
                save.assert_not_called()
    def test_rpc_history_with_session(self):
        a={'hours':6,'series':'["cpu.pct"]','ubus_rpc_session':'0'*32}
        with patch.object(sys,'stdin',io.StringIO(json.dumps(a))),patch.object(h,'secure_run'),patch.object(h,'history',return_value={'data':[]}) as history,patch.object(rpc,'respond') as resp:
            rpc.main(['call','history']);history.assert_called_once_with(6,['cpu.pct']);resp.assert_called_once_with({'ok':True,'data':[]})
    def test_rpc_stale_status(self):
        with patch.object(h,'secure_run'),patch.object(h,'fresh',return_value=None):self.assertFalse(rpc.get_status()['fresh'])
if __name__=='__main__':unittest.main()
