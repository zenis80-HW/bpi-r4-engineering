import os,sys,time,json,tempfile,io,unittest,importlib.util,importlib.machinery
from pathlib import Path
from unittest.mock import patch,Mock
from contextlib import contextmanager
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'root/usr/local/bin'))
import bpi_health_core as h,bpi_health_advanced as a,bpi_health_bridge as b,bpi_healthd as d
spec=importlib.util.spec_from_file_location('installer2',ROOT/'install.py');ins=importlib.util.module_from_spec(spec);spec.loader.exec_module(ins)
loader=importlib.machinery.SourceFileLoader('bpi_rpc2',str(ROOT/'root/usr/libexec/rpcd/bpi_health'))
spec=importlib.util.spec_from_loader(loader.name,loader);rpc=importlib.util.module_from_spec(spec);loader.exec_module(rpc)
def cfg(**kw):return dict(a.DEFAULT,**kw)

class Advanced(unittest.TestCase):
    def test_validate(self):
        for c in [cfg(probe_wans=['-x']),cfg(probe_wans=['wan']*2),cfg(probe_targets=['$(id)']),cfg(probe_targets=['224.0.0.1']),cfg(nvme_mount='/overlay'),cfg(nvme_mount='/mnt/../tmp'),cfg(probe_interval=True),cfg(extra=1)]:
            with self.assertRaises(ValueError):a.validate(c)
        self.assertEqual(a.validate(cfg(probe_wans=['wan','wwan']))['probe_wans'],['wan','wwan'])
    def test_ping_busybox(self):
        p=a.parse_ping('64 bytes from 1.1.1.1: seq=0 ttl=52 time=10.4 ms\n64 bytes from 1.1.1.1: seq=1 ttl=52 time=16.4 ms\n3 packets transmitted, 2 packets received, 33% packet loss')
        self.assertEqual(p['rtt_ms'],13.4);self.assertEqual(p['jitter_ms'],6);self.assertEqual(p['loss_pct'],33.3)
        p=a.parse_ping('3 packets transmitted, 0 received, 100% packet loss')
        self.assertEqual(p['loss_pct'],100);self.assertIsNone(p['rtt_ms'])
        self.assertIsNone(a.parse_ping('permission denied'))
    def test_no_route_no_ping(self):
        with patch.object(a.shutil,'which',return_value='/bin/exe'),patch.object(h,'command',return_value='1.1.1.1 dev eth2 src 10.1.1.3'),patch.object(a.subprocess,'run') as p:
            self.assertEqual(a.probe_one('eth1','1.1.1.1')['state'],'nessuna route verificata')
            p.assert_not_called()
    def test_bound_ping(self):
        with patch.object(a.shutil,'which',return_value='/bin/exe'),patch.object(h,'command',return_value='1.1.1.1 dev eth1 src 10.1.1.3'),patch.object(a.subprocess,'run',return_value=Mock(stdout='3 packets transmitted, 0 packets received, 100% packet loss',returncode=1)) as p:
            r=a.probe_one('eth1','1.1.1.1');self.assertEqual(r['loss_pct'],100)
            self.assertIn('-I',p.call_args.args[0]);self.assertEqual(p.call_args.args[0][2],'eth1')
    def test_no_probe_default(self):
        with patch.object(h,'network',return_value={'available':True,'interfaces':[]}),patch.object(a,'routes',return_value=[]),patch.object(a,'mwan',return_value={}),patch.object(a,'probe_one') as p:
            self.assertEqual(a.wan(cfg())['probes'],[]);p.assert_not_called()
    def test_shared_device(self):
        with patch.object(h,'network',return_value={'available':True,'interfaces':[{'name':'wan','device':'eth1','up':True},{'name':'wwan','device':'eth1','up':True}]}),patch.object(a,'routes',return_value=[]),patch.object(a,'mwan',return_value={}),patch.object(a,'probe_one') as p:
            x=a.wan(cfg(probe_wans=['wan','wwan']))
            self.assertEqual(len(x['probes']),2);self.assertIn('condiviso',x['probes'][0]['state']);p.assert_not_called()
    def test_wan_probe_partial(self):
        with patch.object(a,'probe_one',side_effect=lambda dev,target:dict(target=target,state='misurato',sent=3,received=0,rtt_ms=None,jitter_ms=None,loss_pct=100) if target=='1.1.1.1' else dict(target=target,state='errore ping')):
            x=a.wan_probe({'name':'wan','device':'eth1','up':True},['1.1.1.1','9.9.9.9'])
            self.assertIn('parziale',x['state']);self.assertEqual(x['loss_pct'],100)
    def test_debounce_distinct_samples(self):
        c=cfg(probe_wans=['wan'],probe_alarm_samples=2)
        q=a.ProbeAlarms()
        def s(t,loss=100,st='nessuna risposta ICMP'):
            return dict(timestamp=t,fresh=True,data=dict(targets=c['probe_targets'],probes=[dict(name='wan',loss_pct=loss,rtt_ms=20,state=st)]))
        with patch.object(h,'command'):
            self.assertFalse(q.evaluate(s(1),c)[0]);self.assertFalse(q.evaluate(s(1),c)[0])
            self.assertEqual(q.evaluate(s(2),c)[0][0]['level'],'critical')
            self.assertFalse(q.evaluate({'fresh':False},c)[0][0]['observed'])
            q.evaluate(s(3,0,'risponde'),c);self.assertFalse(q.evaluate(s(4,0,'risponde'),c)[0])
    def test_iw_privacy(self):
        r=a.parse_iw('channel 33 (6115 MHz), width: 320 MHz\n link 1:', 'Station AA:BB:CC:DD:EE:FF (on wlan0)\n signal: -40 dBm\n tx bitrate: 1200.0 MBit/s EHT-MCS 11\n rx bitrate: 600.0 MBit/s\n tx retries: 5\n tx failed: 2')
        self.assertEqual(r['link_ids'],[1]);self.assertTrue(r['eht_reported']);self.assertEqual(r['mean_tx_phy_mbps'],1200);self.assertNotIn('AA:BB',json.dumps(r))
    def test_at_variants(self):
        q='+QENG: "servingcell","NOCONN","NR5G-SA","TDD",222,01,ABC,123,DEF,627264,78,100,-95,-12,20'
        d=a.parse_at(q,'+QCAINFO: "PCC",627264,100,"NR5G BAND 78"','+QCFG: "ims",1,1')
        self.assertEqual(d['cells'][0]['rat'],'NR5G-SA');self.assertEqual(d['cells'][0]['pci'],'123');self.assertEqual(d['ims_status_code'],'1')
        q='+QENG: "servingcell","CONNECT"\n+QENG: "LTE","FDD",222,01,ABC,123,1500,3,5,5,DEF,-90,-10,-55,18\n+QENG: "NR5G-NSA",222,01,456,-95,20,-11,627264,78'
        self.assertEqual([x['rat'] for x in a.parse_at(q,'','')['cells']],['LTE','NR5G-NSA'])
        self.assertFalse(a.parse_at('ERROR','','')['available'])
    def test_at_disabled(self):
        with patch.object(a,'at_config',return_value=dict(a.DEFAULT_AT)),patch.object(h,'command') as p:
            self.assertFalse(a.at_details()['available']);p.assert_not_called()
    def test_mount_rejected(self):
        with patch.object(h,'read',return_value='/dev/mmcblk0p7 /mnt/test ext4 rw 0 0'),patch.object(os,'mkdir') as m:
            with self.assertRaises(ValueError):
                with a.nvme_dir('/mnt/test',True):pass
            m.assert_not_called()
    def test_persistent_mock_directory(self):
        now=1710000300
        with tempfile.TemporaryDirectory() as tmp:
            @contextmanager
            def mockdir(*args):
                fd=os.open(tmp,os.O_RDONLY|os.O_DIRECTORY)
                try:yield fd
                finally:os.close(fd)
            c=cfg(nvme_mount='/mnt/nvme')
            rows=[dict(t=now-20,v={'cpu.pct':10}),dict(t=now-50,v={'cpu.pct':30})]
            with patch.object(a,'nvme_dir',mockdir),patch.object(h,'load_history',return_value=rows),patch.object(a,'config',return_value=c),patch.object(time,'time',return_value=now):
                self.assertEqual(a.persist(c,now)['state'],'attivo')
                a.persist(c,now)
                file=next(Path(tmp).glob('*.jsonl'));self.assertEqual(len(file.read_text().splitlines()),1)
                v=a.long_history(168,['cpu.pct','fan.ntc1_c'])
                self.assertEqual(v['data'][0][1:], [20,None]);self.assertTrue(v['persistent'])
    def test_private_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'notify';p.write_text(json.dumps(a.DEFAULT_NOTIFY));p.chmod(0o644)
            with self.assertRaises(ValueError):a.read_private(p,a.DEFAULT_NOTIFY)
            p.chmod(0o600);self.assertEqual(a.read_private(p,a.DEFAULT_NOTIFY),a.DEFAULT_NOTIFY)
    def test_notifications_disabled(self):
        with patch.object(a,'notify_config',return_value=a.DEFAULT_NOTIFY),patch.object(h.EVENTS.__class__,'exists',return_value=False),patch.object(a,'send') as send:
            self.assertEqual(a.Notifier().poll()['state'],'disattivato');send.assert_not_called()
    def test_notification_secrets_not_rpc(self):
        args={'config':json.dumps(cfg(probe_wans=['wan'])),'ubus_rpc_session':'a'*32}
        with patch.object(sys,'stdin',io.StringIO(json.dumps(dict(args,unexpected='x')))):
            with self.assertRaises(ValueError):rpc.main(['call','set_advanced'])
        for method in ('notify_config','set_notify','at_command'):
            with patch.object(sys,'stdin',io.StringIO('{}')):
                with self.assertRaises(ValueError):rpc.main(['call',method])
    def test_oled_both_hook_orders(self):
        src='def extras(inv,sig,optical,wireguard):\n    pages=[];alarm=None\n'+ins.OLD+'\n\nclass Controller:pass\n'
        x=ins.transform_pages(ins.transform(src))
        self.assertEqual(x,ins.transform(ins.transform_pages(src)))
        self.assertEqual(src,ins.transform(ins.transform_pages(x,True),True))
        self.assertEqual(src,ins.transform_pages(ins.transform(x,True),True))
    def test_metrics_numeric_only(self):
        s=dict(timestamp=123,cpu={'cpu':10},cpu_temp_c=55,thermals=[],memory={'used_pct':40},conntrack={'pct':20},disks=[],nvme=[],fan={'fresh':False},links=[],details={},alarms=[])
        self.assertIn(b'bpi_health_measurement{metric="cpu.temp_c"} 55',a.metrics(s))
        self.assertIn(b'bpi_health_active_alarms{level="critical"} 0',a.metrics(s))
if __name__=='__main__':unittest.main()
