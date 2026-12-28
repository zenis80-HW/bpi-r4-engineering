"""Offline regression tests; never contacts an actual modem, router or IP service."""
import importlib.util
import pathlib
import tempfile
import unittest
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('oled',pathlib.Path(__file__).with_name('oled-monitor.py'))
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class TestMonitor(unittest.TestCase):
    def setUp(self): m.C.clear(); m.C.update(m.DEFAULT)
    def test_inventory(self):
        def iface(n,p,d,ip='',up=True,default=False):
            return dict(interface=n,proto=p,l3_device=d,device=d,up=up,route=[{'target':'0.0.0.0','mask':0}] if default else [],**{'ipv4-address':[{'address':ip}] if ip else []})
        ins=[iface('wan','dhcp','eth1','10.0.0.3',default=True),iface('wan6','dhcpv6','eth1'),iface('fiber','pppoe','pppoe-fiber','100.64.1.1'),iface('wwan','qmi','wwan0','10.10.0.1'),iface('office','openconnect','vpn-office','10.9.0.2',default=True),iface('lan','static','br-lan','192.168.1.1')]
        with patch.object(m,'wan_zone_names',return_value={'wan','wan6','fiber'}):
            wan=m.wan_inventory(ins)
        self.assertEqual([x['name'] for x in wan],['fiber','wan','wwan'])
        self.assertEqual(m.openconnects(ins)[0][:2],('office','UP'))
        m.C['wan_interfaces']=['fiber','missing']
        self.assertEqual([x['name'] for x in m.wan_inventory(ins)],['fiber','missing'])
    def test_ip(self):
        w={'up':True,'dev':'pppoe-fiber'}
        with patch.object(m.shutil,'which',return_value='/usr/bin/curl'),patch.object(m,'command',return_value='8.8.4.4') as cmd:
            self.assertEqual(m.public_ip(w),'8.8.4.4')
            self.assertIn('if!pppoe-fiber',cmd.call_args.args)
            self.assertIn('--noproxy',cmd.call_args.args)
        with patch.object(m.shutil,'which',return_value='/usr/bin/curl'),patch.object(m,'command',return_value='100.64.10.2'):
            self.assertEqual(m.public_ip(w),'')
        m.C['public_ip_enabled']=False
        with patch.object(m,'command') as cmd:
            self.assertEqual(m.public_ip(w),''); cmd.assert_not_called()
    def test_optics(self):
        link='Speed: 10000Mb/s\nPort: FIBRE\nLink detected: yes\n'
        module='Identifier : 0x03 (SFP)\nConnector : LC\nLaser output power : 0.7943 mW / -1.00 dBm\nReceiver signal average optical power : 0.0126 mW / -19.00 dBm\nLaser output power high alarm threshold : 1.0 mW / 0.00 dBm\n'
        d=m.optical_data(link,module)
        self.assertEqual(d['speed'],10000); self.assertEqual(d['tx'],[('-1.00','')]); self.assertEqual(d['rx'],[('-19.00','')])
        self.assertIsNone(m.optical_data('Port: Twisted Pair\n',''))
        self.assertEqual(m.optical_data('','',True)['tx'],[])
        self.assertEqual(m.optical_data(link,'Receiver signal OMA: 0.2 mW / -7 dBm')['rx'],[('-7','OMA')])
    def test_pages(self):
        class Dummy:
            def ram(self): return (42,1.7*1024**3,4*1024**3)
            def temp(self): return 56
        w1=dict(name='fiber',dev='eth2',physical='eth2',ip='10.1.0.1',up=True,cell=False)
        w2=dict(name='wwan',dev='wwan0',physical='wwan0',ip='10.2.0.1',up=True,cell=True)
        inv=('wwan0',[dict(dev='phy0-ap0',ssid='Casa',mode='ap',clients=5)],[('/overlay',22,4e9)],[('vpn1','RUN','3 CLIENT')],[w1,w2],[('office','UP','vpn-office','10.9.0.2')])
        r=m.Rates(); r.values={'eth2':(125e6,32e6),'wwan0':(50e6,12e6)}
        ips={m.wan_key(w1):'8.8.4.4',m.wan_key(w2):'1.1.1.1'}
        opt={m.wan_key(w1):[('eth2',m.optical_data('Speed: 10000Mb/s\nPort: FIBRE\n','Laser output power: 1 mW / 0.00 dBm\nReceiver signal average optical power: 0.1 mW / -10.00 dBm'))]}
        pages=m.body_pages(Dummy(),inv,r,23,ips,opt)
        keys=[p[0] for p in pages]
        for k in ('system','disk0','vpn0','oc:office','wan:fiber','wan:wwan','optic:fiber:eth2:0','wifi:phy0-ap0'): self.assertIn(k,keys)
        head,bars=m.header(dict(operator='TIM',tech='5G',level=-95,label='RSRP',bars=3))
        frames=[m.render_page(head,bars,p,i,len(pages)) for i,p in enumerate(pages)]
        self.assertTrue(all(len(f)==1024 for f in frames))
        self.assertEqual(len(set(f[:256] for f in frames)),1)
        self.assertEqual(len(set(frames)),len(pages))
        self.assertIn(('PUB 8.8.4.4',None),pages[keys.index('wan:fiber')][2])
    def test_unicode_optional(self):
        with patch.object(m,'unicodedata',None): self.assertEqual(m.clean('Città'),'CITTA')
    def test_vpn(self):
        with tempfile.NamedTemporaryFile(mode='w') as f:
            f.write('TITLE,OpenVPN\nHEADER,CLIENT_LIST,Common Name\nCLIENT_LIST,a\nCLIENT_LIST,b\nEND\n');f.flush()
            self.assertEqual(m.vpn_file(f.name),'2 CLIENT')

if __name__=='__main__': unittest.main(verbosity=2)
