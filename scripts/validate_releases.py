#!/usr/bin/env python3
"""Offline structural checks; no device access or manufacturing certification."""
from pathlib import Path
import csv
import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile
ROOT = Path(__file__).resolve().parents[1]
HW = ROOT / 'hardware'

def rows(path):
    with path.open(newline='', encoding='utf-8-sig') as file:
        return list(csv.DictReader(file))

def xlsx_rows(path):
    """Read the plain export using the standard library, including shared strings."""
    ns = {'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as z:
        strings = []
        if 'xl/sharedStrings.xml' in z.namelist():
            strings = [''.join(t.text or '' for t in s.findall('.//m:t', ns))
                       for s in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', ns)]
        result = []
        for row in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('.//m:sheetData/m:row', ns):
            cells = {}
            for c in row.findall('m:c', ns):
                col = re.match(r'[A-Z]+', c.attrib['r'])[0]
                v = c.find('m:v', ns)
                value = v.text if v is not None else ''
                if c.attrib.get('t') == 's':
                    value = strings[int(value)]
                elif c.attrib.get('t') == 'inlineStr':
                    value = ''.join(t.text or '' for t in c.findall('.//m:t', ns))
                cells[col] = value
            result.append(cells)
    return result

def verify_revision(name):
    rev = HW / name
    pr = rev / 'production'
    for f in ('FanR4.kicad_pro', 'FanR4.kicad_pcb', 'FanR4.kicad_sch',
              'FanR4.kicad_sym', 'fp-lib-table', 'sym-lib-table', 'README.md'):
        assert (rev / f).is_file(), (name, f)
    for f in ['F_Cu.gtl','B_Cu.gbl','In1_Cu.g1','In2_Cu.g2','F_Mask.gts',
              'B_Mask.gbs','Edge_Cuts.gm1','PTH.drl','NPTH.drl']:
        assert (pr / 'Gerber' / ('FanR4-' + f)).is_file(), (name, f)
    bom = rows(pr / 'BOM.csv')
    board_rows = [r for r in bom if int(r['Qty']) > 0 and r.get('Mount') != 'External']
    populated = {r['Ref'] for r in board_rows}
    assert len(populated) == len(board_rows)
    cpl_path = next(p for p in pr.iterdir() if p.name.lower() == 'cpl_top.csv')
    cpl = rows(cpl_path)
    assert len({r['Ref'] for r in cpl}) == len(cpl)
    assert {r['Ref'] for r in cpl} <= populated
    if 'Mount' in bom[0]:
        assert {r['Ref'] for r in cpl} == {r['Ref'] for r in bom if r['Mount']=='Top SMD'}
    print(f'{name}: {len(populated)} populated, {len(cpl)} original SMT coordinates')
    return populated

if __name__ == '__main__':
    for name in ('rev-a','rev-b-l','rev-b-l-prototype','rev-c'):
        populated = verify_revision(name)
    assert not (HW/'rev-b-schematic'/'FanR4.kicad_pcb').exists()
    assert not (HW/'rev-b-schematic'/'production').exists()
    # The approved B-L prototype uses exactly the previously published board.
    assert (HW/'rev-b-l'/'FanR4.kicad_pcb').read_bytes() == (HW/'rev-b-l-prototype'/'FanR4.kicad_pcb').read_bytes()
    a, b = [HW / d / 'production/Gerber' for d in ('rev-b-l','rev-b-l-prototype')]
    assert {p.name for p in a.iterdir()} == {p.name for p in b.iterdir()}
    assert all(p.read_bytes() == (b / p.name).read_bytes() for p in a.iterdir())
    pr = HW/'rev-c'/'production/JLCPCB'
    cpl = rows(pr/'FanR4_RevC_CPL_JLCSMT.csv')
    assert set(r['Designator'] for r in cpl) == populated and len(cpl) == len(populated) == 33
    assert {r['Designator'] for r in cpl if r['Layer'] == 'Bottom'} == {'J7'}
    assert all(0 <= float(r['Rotation']) < 360 for r in cpl)
    cplmm = rows(pr/'FanR4_RevC_CPL_JLCSMT_mm.csv')
    assert len(cplmm)==len(cpl)
    for r,s in zip(cpl,cplmm):
        assert (r['Designator'],r['Layer']) == (s['Designator'],s['Layer'])
        assert all(r[k]+'mm' == s[k] for k in ('Mid X','Mid Y'))
        assert float(r['Rotation']) == float(s['Rotation'])
    x = xlsx_rows(pr/'FanR4_RevC_BOM_JLCSMT.xlsx')
    assert [x[0][c] for c in 'ABCD'] == ['Comment','Designator','Footprint','JLCPCB Part #（optional）']
    refs = [ref for r in x[1:] for ref in r['B'].split(',')]
    assert len(refs)==len(set(refs))==33 and set(refs)==populated
    assert len(x)==21 and sum(bool(r.get('D')) for r in x[1:])==17
    x = xlsx_rows(pr/'FanR4_RevC_CPL_JLCSMT.xlsx')
    assert [x[0][c] for c in 'ABCDE'] == list(cpl[0])
    for r,s in zip(cpl,x[1:],strict=True):
        assert r['Designator']==s['A'] and r['Layer']==s['D']
        assert all(float(r[k])==float(s[c]) for k,c in [('Mid X','B'),('Mid Y','C'),('Rotation','E')])
    nx = xlsx_rows(HW/'rev-c'/'production/NextPCB/FanR4_RevC_BOM_NextPCB.xlsx')
    nr = [ref for r in nx[2:] for ref in r['A'].split(',')]
    assert set(nr) == populated and len(nr)==33
    # Parse all actual configuration and manifest JSON, including KiCad project files.
    for p in ROOT.rglob('*'):
        if p.is_file() and (p.suffix in ('.json','.kicad_pro')) and '.git' not in p.parts:
            json.loads(p.read_text(encoding='utf-8'))
    print('PASS: release structure, B-L Gerber identity, Rev C BOM/CPL agreement and JSON syntax.')
