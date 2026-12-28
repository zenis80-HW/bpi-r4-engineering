import unittest
from fanr4 import percent_to_raw,tach_to_rpm,interpolate,valid_curve,EMC,ntc_temperature,select_duty,ADS1115,ads_config,swap_word
class Mock(EMC):
    def __init__(self):self.reg={0xfd:0x36,0xfe:0x5d};self.w=[]
    def read(self,r):return self.reg.get(r,0)
    def write(self,r,v):self.reg[r]=v;self.w.append((r,v))
class Tests(unittest.TestCase):
    def test_scaling(self):
        self.assertEqual([percent_to_raw(x) for x in [0,50,100]], [0,128,255])
        self.assertEqual(tach_to_rpm(0x51,0xe8),1500)
        self.assertIsNone(tach_to_rpm(0xff,0xf8))
    def test_curve(self):
        c=[[35,30],[55,70],[75,100]]
        self.assertTrue(valid_curve(c));self.assertEqual(interpolate(c,45),50)
        self.assertEqual(interpolate(c,80),100)
    def test_config(self):
        m=Mock();m.init()
        for r,v in [(0x20,0x20),(0x2a,0),(0x2b,0),(0x2d,0),(0x31,1),(0x41,1),(0x32,8),(0x42,8),(0x30,255),(0x40,255)]:self.assertEqual(m.reg[r],v)
        m.speed(0,50);self.assertEqual(m.reg[0x30],128);self.assertEqual(m.reg[0x40],255)
    def test_wrong_device(self):
        m=Mock();m.reg[0xfd]=0
        with self.assertRaises(RuntimeError):m.init()
        self.assertEqual(m.w,[])
    def test_ntc_conversion(self):
        import math
        rail=26400
        self.assertAlmostEqual(ntc_temperature(rail/2,rail),25,places=5)
        for temp in (-20,55,80,100):
            r=10000*math.exp(3435*(1/(temp+273.15)-1/298.15))
            sample=rail*r/(10000+r)
            self.assertAlmostEqual(ntc_temperature(sample,rail),temp,places=5)
        for sample in (0,rail,-1,rail+1):
            with self.assertRaises(ValueError):ntc_temperature(sample,rail)
        with self.assertRaises(ValueError):ntc_temperature(1000,1000)
    def test_ads_config(self):
        self.assertEqual([ads_config(i) for i in range(3)],[0xc383,0xd383,0xe383])
        self.assertEqual(swap_word(0xc383),0x83c3)
    def test_adc_temperature_failsafe(self):
        a=ADS1115(1)
        a.sample=lambda ch: {2:26400,0:13200,1:26400}[ch]
        temp,err=a.temperatures([0,0])
        self.assertAlmostEqual(temp[0],25)
        self.assertIsNone(temp[1])
        self.assertEqual(len(err),1)
    def test_external_independent_and_failsafe(self):
        c={'curve1':[[35,30],[75,100]],'curve2':[[35,30],[75,100]],'emergency_c':80}
        self.assertEqual(select_duty(c,55,[75,30]),[100,30])
        self.assertEqual(select_duty(c,55,[]),[65,65])
        for cpu,ext in [(None,[40,40]),(40,[None,40]),(40,[40,80])]:
            self.assertEqual(select_duty(c,cpu,ext,[30,30]),[100,100])
        self.assertEqual(select_duty(c,40,[40,40],starting=True),[100,100])
        self.assertEqual(select_duty(c,40,[40,40],[50,60]),[50,60])
if __name__=='__main__':unittest.main()
