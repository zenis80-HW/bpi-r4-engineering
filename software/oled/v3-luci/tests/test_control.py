import os,sys,time,json,tempfile,copy,unittest,importlib.util,importlib.machinery
from pathlib import Path
from unittest.mock import patch,Mock
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import oled_control as c,patch_monitor,ocserv_addon
BASE=(ROOT/'tests/base-v3.py').read_text()
loader=importlib.machinery.SourceFileLoader('oledrpc',str(ROOT/'root/usr/libexec/rpcd/oled_luci'))
spec=importlib.util.spec_from_loader(loader.name,loader);rpc=importlib.util.module_from_spec(spec);loader.exec_module(rpc)
def cfg(**kw):return dict(copy.deepcopy(c.DEFAULT),**kw)
def controller(**kw):
    with patch.object(c.ExtraTelemetry,'start'),patch.object(c.Controller,'reload'):
        obj=c.Controller({},True)
    obj.settings=cfg(**kw);return obj
PAGES=[('system','SYS',[]),('wan:wan','WAN',[]),('fan:1','FAN',[])]
class ControlTests(unittest.TestCase):
    def test_patch_legacy_and_ocserv(self):
        patched=patch_monitor.transform(BASE)
        self.assertEqual(patched,patch_monitor.transform(ocserv_addon.transform(BASE)))
        self.assertIn('def ocserv_status()',patched);self.assertIn('controller.hardware',patched)
        with self.assertRaises(ValueError):patch_monitor.transform(patched)
        with self.assertRaises(ValueError):patch_monitor.transform(BASE.replace('            started=time.monotonic(); inv=inventory.value','            started=0; inv=inventory.value'))
    def test_custom_source_preserved(self):
        changed=BASE+'\n# custom marker\n'
        self.assertTrue(patch_monitor.transform(changed).endswith('# custom marker\n'))
    def test_validation(self):
        for v in [cfg(display_on=1),cfg(contrast=256),cfg(refresh_seconds=0),cfg(enabled_groups=[]),cfg(order=['system']),cfg(mode='pinned'),cfg(path='/etc/shadow')]:
            with self.assertRaises(ValueError):c.validate(v)
        self.assertEqual(c.from_legacy({'contrast':60,'flip':True})['contrast'],60)
    def test_rotation(self):
        o=controller(page_seconds=5)
        self.assertEqual(o.select(PAGES,None,0)[0][0],'system')
        self.assertEqual(o.select(PAGES,None,4)[0][0],'system')
        self.assertEqual(o.select(PAGES,None,5)[0][0],'fan:1')
    def test_order_filter(self):
        o=controller(enabled_groups=['wan','system'],order=['wan']+[x for x in c.GROUPS if x!='wan'])
        self.assertEqual(o.select(PAGES,None,0)[0][0],'wan:wan')
        self.assertEqual(o.select(PAGES,None,5)[0][0],'system')
    def test_pin_and_alarm(self):
        o=controller(mode='pinned',pinned_key='wan:wan')
        self.assertEqual(o.select(PAGES,None,0)[0][0],'wan:wan')
        self.assertEqual(o.select(PAGES,'FANR4 ALLARME',1)[0][0],'fan:alert')
        self.assertEqual(o.select(PAGES,None,2)[0][0],'wan:wan')
    def test_pin_fallback_and_empty(self):
        o=controller(mode='pinned',pinned_key='wan:absent',enabled_groups=['system'])
        self.assertEqual(o.select(PAGES,None,0)[0][0],'system')
        self.assertEqual(o.select([],None,0)[0][1],'OLED')
    def test_display_on_off(self):
        o=controller();oled=Mock();write=Mock();frame=bytes(1024)
        o.hardware(oled,frame,write);write.assert_called_once_with(oled,frame)
        o.settings['display_on']=False;o.hardware(oled,frame,write);oled.cmd.assert_called_with(0xae)
        o.hardware(oled,frame,write);write.assert_called_once()
        o.settings['display_on']=True;o.hardware(oled,frame,write);oled.cmd.assert_called_with(0xaf)
        self.assertEqual(write.call_count,2)
    def test_fan(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fan.json'
            p.write_text(json.dumps({'timestamp':100,'connected':True,'rpm':[1200,1000],'pwm_percent':[40,50],'external_temperatures_c':{'NTC1':43,'NTC2':55},'warning':'TACH'}))
            with patch.object(c,'FAN',p):
                data=c.fan_state(102);pages,alarm=c.fan_pages(data)
                self.assertEqual(len(pages),2);self.assertEqual(alarm,'FANR4 ALLARME')
                self.assertEqual(c.fan_pages(c.fan_state(110))[1],'FANR4 DATI N/D')
    def test_dom(self):
        s='Module temperature : 42.25 degrees C / 108.05 degrees F\nModule voltage : 3.27 V\nLaser bias current : 5.2 mA\nModule temperature high alarm threshold : 85 degrees C'
        self.assertEqual(c.dom_extra(s),{'temp':42.25,'voltage':3.27,'bias':[5.2]})
    def test_status(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);st=path/'status';conf=path/'cfg'
            c.atomic_json(conf,cfg()); c.atomic_json(st,dict(timestamp=int(time.time()),frame='00'*1024))
            with patch.object(c,'STATUS',st),patch.object(c,'CONFIG',conf),patch.object(c,'secure_runtime'):
                self.assertTrue(rpc.status()['fresh'])
                c.atomic_json(st,{'timestamp':0,'frame':'00'*1024})
                self.assertFalse(rpc.status()['fresh'])
    def test_rpc_config_with_session(self):
        import io
        for mode, key in [('pinned','wan:wan'),('auto','wan:wan')]:
            value=cfg(mode=mode,pinned_key=key)
            for meta in ({},{'ubus_rpc_session':'0'*32}):
                args=dict(meta,config=json.dumps(value))
                with patch.object(rpc,'save',return_value={'ok':True}) as save, patch.object(rpc,'respond') as reply, patch.object(sys,'stdin',io.StringIO(json.dumps(args))):
                    rpc.main(['call','set_config'])
                    save.assert_called_once_with(value)
                    reply.assert_called_once_with({'ok':True})
    def test_rpc_service_with_session(self):
        import io
        with patch.object(rpc.subprocess,'run',return_value=Mock(returncode=0)) as run, patch.object(rpc,'respond'), patch.object(sys,'stdin',io.StringIO(json.dumps({'action':'restart','ubus_rpc_session':'0'*32}))):
            rpc.main(['call','service'])
            run.assert_called_once_with(['/etc/init.d/oled-monitor','restart'],capture_output=True,timeout=12)
    def test_rpc_unknown_arguments_still_denied(self):
        import io
        for args in [{'config':json.dumps(cfg()),'extra':1,'ubus_rpc_session':'0'*32}, {'config':json.dumps(cfg()),'ubus_rpc_session':{}}, {'config':{}}, {'ubus_rpc_session':'0'*32}]:
            with patch.object(rpc,'save') as save,patch.object(sys,'stdin',io.StringIO(json.dumps(args))):
                with self.assertRaises(ValueError):rpc.main(['call','set_config'])
                save.assert_not_called()
        with patch.object(rpc.subprocess,'run') as run,patch.object(sys,'stdin',io.StringIO(json.dumps({'action':'stop','ubus_rpc_session':'0'*32}))):
            with self.assertRaises(ValueError):rpc.main(['call','service'])
            run.assert_not_called()
    def test_reload_and_invalid(self):
        o=controller()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'config'
            with patch.object(c,'CONFIG',p):
                c.atomic_json(p,cfg(contrast=100));o.reload();self.assertEqual(o.settings['contrast'],100)
                c.atomic_json(p,cfg(contrast=999));o.reload();self.assertEqual(o.settings['contrast'],100);self.assertTrue(o.config_error)
    def test_live_loop_console(self):
        # Exercise patched main once in console, no access to actual modem/network.
        import types
        m=types.ModuleType('patched');exec(compile(patch_monitor.transform(BASE),'oled','exec'),m.__dict__)
        fake=controller()
        class Worker:
            def __init__(self,*args):self.value=('',[],[],[],[],[],None) if not args else {}
            def start(self):pass
        sig=Worker();sig.value={}
        class Readings:
            def cpu(self):return 10
            def temp(self):return 45
            def ram(self):return [40,1024,2048]
        with patch.object(m,'Monitor',Readings),patch.object(m,'SignalThread',return_value=sig),patch.object(m,'Inventory',Worker),patch.object(m,'WanDetails',Worker),patch.object(m,'Controller',return_value=fake),patch.object(m,'extras',return_value=([],None)),patch.object(m.time,'sleep',side_effect=KeyboardInterrupt),patch.object(m.os.path,'isfile',return_value=False),patch.object(sys,'argv',['oled','--console']),patch('builtins.print') as output:
            m.main()
            self.assertTrue(output.called)
if __name__=='__main__':unittest.main()
