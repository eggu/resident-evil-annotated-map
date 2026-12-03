"""Steam japanese\\Biohazard.exe: same build, Enigma-packed (SizeOfImage 0x5385000). If the code is still packed at DllMain,
nothing is patched and a thread WH_CBT hook retries on window creation; once the code is in place it installs and unhooks.

Run: RE1_GAME_DIR=<game> .venv/bin/python tests/test_steam.py
"""
import struct
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
src = (ROOT / 'tests/test_native.py').read_text().split('# ---- install', 1)[0].replace('Path(__file__).resolve().parent.parent', f'Path({str(ROOT)!r})')
g = {'__name__': 'steam', '__file__': str(ROOT / 'tests/test_native.py')}
exec(compile(src, 'prefix', 'exec'), g)
u, call, di, o, state, DBASE = g['u'], g['call'], g['di'], g['o'], g['state'], g['DBASE']
target = lambda a: (a + 5 + struct.unpack('<i', u.mem_read(a + 1, 4))[0]) & 0xffffffff
SITES = (0x43c491, 0x43c158, 0x441de5, 0x48d0aa, 0x43be2a)

pe = 0x400000 + struct.unpack('<I', u.mem_read(0x400000 + 60, 4))[0]
u.mem_write(pe + 24 + 56, struct.pack('<I', 0x5385000))              # Steam image size
code = {a: bytes(u.mem_read(a, 5)) for a in SITES}
u.mem_write(0x43c491, b'\x6d\xc3\xd5\xe3\xb1')                       # packed bytes on disk at the first draw site
entry = DBASE + struct.unpack_from('<I', di, o + 16)[0]
assert call(entry, DBASE, 1, 0) == 1
assert 'cbt' in state and state['cbt'][0] == 5 and state['cbt'][2] == 1, state.get('cbt')   # WH_CBT, this thread (stub GetCurrentThreadId = 1)
assert all(target(a) != 0 and not DBASE <= target(a) < DBASE + len(di) for a in SITES[1:]), 'patched while packed'
proc = state['cbt'][1]
call(proc, 3, 0, 0)                                                  # a window before the unpack: still waiting
assert 'unhooked' not in state and not DBASE <= target(0x43c158) < DBASE + len(di)
u.mem_write(0x43c491, code[0x43c491])                                # unpacked
call(proc, 5, 0, 0)                                                  # other CBT codes do nothing
assert 'unhooked' not in state
call(proc, 3, 0, 0)                                                  # HCBT_CREATEWND
assert state['unhooked'] == 0xbeef
assert all(DBASE <= target(a) < DBASE + len(di) for a in SITES), 'not patched after unpack'
print('Steam packed exe: deferred until the code is unpacked, then installed and unhooked ok')
