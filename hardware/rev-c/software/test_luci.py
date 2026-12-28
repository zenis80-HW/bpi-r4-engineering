import importlib.machinery,importlib.util,json,tempfile,unittest,os
from pathlib import Path
from unittest.mock import patch
from fanr4_config import DEFAULTS,normalize_control
loader=importlib.machinery.SourceFileLoader('fanr4rpc',str(Path(__file__).parent/'luci/root/usr/libexec/rpcd/fanr4'))
spec=importlib.util.spec_from_loader(loader.name,loader)
rpc=importlib.util.module_from_spec(spec);loader.exec_module(rpc)
class Tests(unittest.TestCase):
    def test_validate(self):
        for bad in ({'manual_pwm':[0,100]}, {'emergency_c':150},{'curve1':[[35,70],[45,50]]},{'ntc_offsets_c':[float('nan'),0]}):
            with self.assertRaises(ValueError):normalize_control(bad)
        self.assertEqual(normalize_control({'mode':'manual','manual_pwm':[45,65]})['manual_pwm'],[45,65])
    def test_rpc_status(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'status.json'
            p.write_text(json.dumps({'timestamp':100,'connected':True,'temperature_c':45}))
            with patch.object(rpc,'STATUS',p),patch.object(rpc.time,'time',return_value=102):
                self.assertTrue(rpc.status()['fresh'])
            with patch.object(rpc,'STATUS',p),patch.object(rpc.time,'time',return_value=110):
                self.assertFalse(rpc.status()['fresh'])
    def test_rpc_reject_unknown_fields(self):
        with self.assertRaises(ValueError):
            rpc.write_control(dict(DEFAULTS,thermal_path='/etc/shadow'))
if __name__=='__main__':unittest.main()
