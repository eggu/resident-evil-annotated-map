"""Every game address in src/re1_map.c code is one tools/port_addrs.py maps for the Steam ResidentEvil.exe builds
(or a Japanese-only one), and src/addr_tables.h covers the whole list for each build. No game exe needed.

Run: .venv/bin/python tests/test_addrs.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
src = (ROOT / 'tools/port_addrs.py').read_text()
ns = {}
exec(compile(src[src.index("CODE = ["):src.index("JP_SLOT = ")], "lists", "exec"), ns)
mapped = set(ns['CODE']) | set(ns['DATA'])
# Japanese-only: slot table base, the Marni submit site and target (Steam builds use build-table fields), the menu call site
# with no unique byte match (Steam: menu_site), and two flag masks that only look like addresses.
JP_ONLY = {0x6977a8, 0x441de5, 0x47a9b0, 0x40b5ac}
MASKS = {0x40ff00, 0x800000}

code = re.sub(r'/\*.*?\*/', '', (ROOT / 'src/re1_map.c').read_text(), flags=re.S)
code = re.sub(r'//[^\n]*', '', code)
seen = {int(m, 16) for m in re.findall(r'0x([0-9a-fA-F]{6})\b', code)}
addrs = {v for v in seen if 0x401000 <= v < 0xe00000} - MASKS
assert addrs <= mapped | JP_ONLY, sorted(hex(v) for v in addrs - mapped - JP_ONLY)
assert mapped <= addrs, sorted(hex(v) for v in mapped - addrs)   # nothing stale in the port list

table = (ROOT / 'src/addr_tables.h').read_text()
for name, body in re.findall(r'static const AddrPair addrs_(\w+)\[\] = \{(.*?)\};', table):
    keys = [int(k, 16) for k in re.findall(r'\{(0x[0-9a-f]+), 0x[0-9a-f]+\}', body)]
    assert keys == sorted(mapped), (name, sorted(hex(v) for v in set(mapped) ^ set(keys)))   # sorted: A() binary-searches
print(f'{len(addrs)} game addresses in src/re1_map.c, all in the port list; {len(re.findall("addrs_", table)) // 2} build tables cover it ok')
