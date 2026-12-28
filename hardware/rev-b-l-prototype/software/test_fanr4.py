import unittest
from fanr4 import percent_to_raw,tach_to_rpm,interpolate,valid_curve,EMC,tmp117_word_to_c,select_duty,TMP117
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
    def test_tmp117_signed_endianness(self):
        self.assertAlmostEqual(tmp117_word_to_c(0x800c),25)
        self.assertAlmostEqual(tmp117_word_to_c(0x00fb),-10)
        with self.assertRaises(ValueError):
            tmp117_word_to_c(0x0080) # reset value -256 °C
    def test_tmp117_identity(self):
        t=TMP117(1,0x48)
        t.word=lambda r: {0x0f:0x1711,0x00:0x800c}[r]
        self.assertEqual(t.temperature(),25)
        t.word=lambda r: 0x1234
        with self.assertRaises(RuntimeError):t.temperature()
    def test_external_independent_and_failsafe(self):
        c={'curve1':[[35,30],[75,100]],'curve2':[[35,30],[75,100]],'emergency_c':80}
        self.assertEqual(select_duty(c,55,[75,30]),[100,30])
        self.assertEqual(select_duty(c,55,[]),[65,65])
        for cpu,ext in [(None,[40,40]),(40,[None,40]),(40,[40,80])]:
            self.assertEqual(select_duty(c,cpu,ext,[30,30]),[100,100])
        self.assertEqual(select_duty(c,40,[40,40],starting=True),[100,100])
        self.assertEqual(select_duty(c,40,[40,40],[50,60]),[50,60])
if __name__=='__main__':unittest.main()
