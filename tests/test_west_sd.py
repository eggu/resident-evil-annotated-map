"""Steam english / french / german ResidentEvil.exe (unicorn on the unpacked image dumps in local/steam-dumps/): the ASI
installs on the dump through the build table, forces SD mode even with DisplayMode=HD, and draws exactly the Japanese SD
overlay (same scenes, same pixels). Builds without a dump are skipped (the dumps are not in the repository).

Run: RE1_GAME_DIR=<GOG game> .venv/bin/python tests/test_west_sd.py
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tests'))
from sd_emu import boot

if not any((ROOT / 'local/steam-dumps' / f'{b}.bin').exists() for b in ('english', 'french', 'german')):
    print('Steam ResidentEvil.exe SD check skipped: no image dump in local/steam-dumps/')
    sys.exit(0)
SCENES = [(0, 0), (0, 1), (0, 2), (1, 1), (4, 1), (6, 0), (9, 1)]   # (page, view): status / full / zoom over the stages
jp = boot(HDLoader=0)
want = {sc: jp.render(*sc)[0] for sc in SCENES}
assert any(px[3] for row in want[(0, 1)] for px in row), 'Japanese SD reference drew nothing'
done = []
for build in ('english', 'french', 'german'):
    if not (ROOT / 'local/steam-dumps' / f'{build}.bin').exists():
        continue
    emu = boot(build=build, DisplayMode='HD')
    log = emu.g['state']
    for sc in SCENES:
        img, sp = emu.render(*sc)
        assert img == want[sc], (build, sc, sum(a != b for ra, rb in zip(img, want[sc]) for a, b in zip(ra, rb)))
        assert not any(s['wh'] == (256, 32) for s in sp), (build, sc, 'HD notice drawn: SD was not forced')
    done.append(build)
print(f'Steam {", ".join(done)}: installed through the build table, SD forced, {len(SCENES)} scenes pixel-identical to Japanese SD ok')
