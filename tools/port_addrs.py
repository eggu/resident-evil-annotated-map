"""Find the Japanese Biohazard.exe addresses the mod uses in another build (unpacked image dump of a Steam ResidentEvil.exe).

Code addresses: the bytes around the address with every image address / rel32 operand masked must match exactly once.
Data addresses: every instruction in the Japanese .text that references the address (or a nearby one) is matched the same
way; the operand at the same spot in the other build votes for the shift.

Usage: RE1_GAME_DIR=<GOG folder> .venv/bin/python tools/port_addrs.py local/steam-dumps/english.bin [more dumps]
Writes src/addr_tables.h and data/addrs.json; exits with an error if anything is unresolved.
"""
import json, os, re, struct, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = Path(os.environ.get('RE1_GAME_DIR') or sys.exit('Set RE1_GAME_DIR')) / 'Biohazard.exe'
LO, HI = 0x400000, 0x1400000          # anything in this range is treated as an address operand


def image(blob):
    """Map a PE file (sections at their RVAs)."""
    pe = struct.unpack_from('<I', blob, 60)[0]
    o = pe + 24
    size = struct.unpack_from('<I', blob, o + 56)[0]
    im = bytearray(size)
    im[:0x1000] = blob[:0x1000]
    for i in range(struct.unpack_from('<H', blob, pe + 6)[0]):
        h = o + struct.unpack_from('<H', blob, pe + 20)[0] + i * 40
        vs, rv, rs, raw = struct.unpack_from('<IIII', blob, h + 8)
        im[rv:rv + rs] = blob[raw:raw + rs]
    return bytes(im)


def text_end(im):
    pe = struct.unpack_from('<I', im, 60)[0]
    h = pe + 24 + struct.unpack_from('<H', im, pe + 20)[0]
    vs, rv = struct.unpack_from('<II', im, h + 8)
    return rv + vs


def mask(im, start, n):
    """Byte pattern for im[start:start+n] with address-like dwords and call/jmp rel32 operands wildcarded."""
    b = im[start:start + n]
    wild = [False] * n
    for i in range(n - 3):
        v = struct.unpack_from('<I', b, i)[0]
        if LO <= v < HI:
            wild[i:i + 4] = [True] * 4
    for i in range(n - 4):
        if b[i] in (0xe8, 0xe9) or (b[i] == 0x0f and i + 5 < n and 0x80 <= b[i + 1] <= 0x8f):
            j = i + (2 if b[i] == 0x0f else 1)
            wild[j:j + 4] = [True] * 4
    return b, wild[:n]


def to_regex(b, wild):
    return re.compile(b''.join(b'.' if w else re.escape(bytes([c])) for c, w in zip(b, wild)), re.S)


def find_code(src, dst, rva, dst_text):
    """Unique match of a growing window around rva; returns the rva in dst or None."""
    for before, after in ((16, 32), (32, 48), (48, 64), (8, 24), (0, 24), (64, 96)):
        start = max(0x1000, rva - before)
        b, w = mask(src, start, before + after)
        hits = [m.start() for m in to_regex(b, w).finditer(dst, 0x1000, dst_text)]
        if len(hits) == 1:
            return hits[0] + (rva - start)
    return None


def find_data(src, dst, rva, src_text, dst_text, refs_cache):
    """Votes from instructions that reference exactly rva; the operand at the same spot in dst is the answer."""
    votes = Counter()
    for at in refs_cache.get(rva, ()):
        got = find_code(src, dst, at, dst_text)
        if got is not None:
            votes[struct.unpack_from('<I', dst, got)[0] - 0x400000] += 1
    if not votes:
        return None, votes
    best, n = votes.most_common(1)[0]
    return (best if n >= 2 and n * 4 >= sum(votes.values()) * 3 else None), votes


def callers(src, src_text, rva):
    out = []
    for i in range(0x1000, src_text - 5):
        if src[i] == 0xe8 and (i + 5 + struct.unpack_from('<i', src, i + 1)[0]) & 0xffffffff == rva:
            out.append(i)
    return out


def find_by_callers(src, dst, rva, src_text, dst_text):
    """Function rva: map its call sites and vote on their call targets in dst."""
    votes = Counter()
    for at in callers(src, src_text, rva)[:40]:
        got = find_code(src, dst, at, dst_text)
        if got is not None and dst[got] == 0xe8:
            votes[(got + 5 + struct.unpack_from('<i', dst, got + 1)[0]) & 0xffffffff] += 1
    return (votes.most_common(1)[0][0] if votes else None), votes


def refs(src, src_text):
    out = {}
    for i in range(0x1000, src_text - 3):
        v = struct.unpack_from('<I', src, i)[0]
        if 0x900000 <= v < 0xe00000 or 0x4a8000 <= v < 0x900000:
            out.setdefault(v - 0x400000, []).append(i)
    return out


# Japanese addresses the mod uses (src/re1_map.c reads them through A()); tests/test_addrs.py keeps this list and the source in step.
CODE = [0x40b5c2, 0x40b6d6, 0x40b6ed, 0x40b91b, 0x40b958, 0x40b96b, 0x40b9e0, 0x40ba50, 0x40bb60, 0x414dd0, 0x414e60,
        0x4172c0, 0x43bbd0, 0x43bd30, 0x43be2a, 0x43be40, 0x43c158, 0x43c2bc, 0x43c491, 0x43c4f3, 0x43c53f, 0x43c5f5,
        0x43c620, 0x43c645, 0x43c704, 0x43c773, 0x43c784, 0x43c7c0, 0x43ca60, 0x43f2e0, 0x43f700, 0x43f950, 0x441920,
        0x465a10, 0x488310, 0x48d0a2, 0x48d0aa, 0x498040, 0x4983f0]
DATA = [0x4b1d58, 0xaa7a80, 0xb38de0, 0xc2e930, 0xc2e931, 0xc2e93d, 0xc2e940, 0xc33090, 0xc33098, 0xc330ac, 0xc351e8,
        0xc351f0, 0xc35228, 0xc3523e, 0xc386f0, 0xc386f1, 0xc38710, 0xc38712, 0xc38724, 0xc38744, 0xc3874c, 0xc3876c,
        0xc38790, 0xc387a0, 0xc3ab90, 0xc3f8e0]
JP_SLOT = (0x6977a8, 0x21c, 0)        # slot table base, stride, offset of the +0x1e0.. fields relative to Japanese


def call_target(im, at):
    return (at + 5 + struct.unpack_from('<i', im, at + 1)[0]) & 0xffffffff if im[at] == 0xe8 else None


def unique(found, what):
    if len(found) != 1:
        raise SystemExit(f'{what}: {len(found)} matches')
    return found[0]


def renderer(dst, m):
    """Build-specific pieces with no Japanese counterpart: Add_sprt submit (vtable call), slot table geometry, menu call site."""
    sprt = m[0x441920] - 0x400000
    sub = [x.start() for x in re.finditer(re.compile(rb'\x8b\x15(....)\x8b\xca\x8b\x02\xff\x50\x28', re.S), dst[sprt:sprt + 0x800])]
    site = sprt + unique(sub, 'submit site')
    this = struct.unpack_from('<I', dst, site + 2)[0]
    stride = unique([struct.unpack_from('<I', dst, sprt + x.start() + 2)[0] for x in
                     re.finditer(re.compile(rb'\x81[\xc0-\xc7](..\x00\x00)\x41\x81[\xf8-\xff]', re.S), dst[sprt:sprt + 0x200])], 'slot stride')
    up = m[0x43f700] - 0x400000
    dtor = m[0x498040] - 0x400000
    base = unique([struct.unpack_from('<I', dst, up + x.start() + 2)[0] for x in
                   re.finditer(re.compile(rb'\x81\xc1(....)\xe8', re.S), dst[up:up + 0x200])
                   if call_target(dst, up + x.start() + 6) == dtor], 'slot base')
    count = unique([struct.unpack_from('<I', dst, up + x.start() + 2)[0] for x in
                    re.finditer(re.compile(rb'\x39[\x81-\xbf](....)\x76', re.S), dst[up:up + 0x80])], 'slot count field')
    delta = count - base - 0x1e0
    menu = m[0x40b5c2] - 0x400000
    near = unique([a for a in range(menu - 0x40, menu) if call_target(dst, a) == m[0x4172c0] - 0x400000], 'menu call site')
    return dict(submit_site=site + 0x400000, submit_this=this, slot_base=base, slot_stride=stride, slot_delta=delta,
                menu_site=near + 0x400000)


def resolve(src, dst, rc):
    src_text, dst_text = text_end(src), text_end(dst)
    m, bad = {}, []
    for va in CODE:
        got = find_code(src, dst, va - 0x400000, dst_text)
        if got is None:
            got, _ = find_by_callers(src, dst, va - 0x400000, src_text, dst_text)
        (m.__setitem__(va, got + 0x400000) if got is not None else bad.append(hex(va)))
    for va in DATA:
        got, _ = find_data(src, dst, va - 0x400000, src_text, dst_text, rc)
        (m.__setitem__(va, got + 0x400000) if got is not None else bad.append(hex(va)))
    if bad:
        raise SystemExit(f'unresolved: {bad}')
    return m


def timestamp(im):
    return struct.unpack_from('<I', im, struct.unpack_from('<I', im, 60)[0] + 8)[0]


def header(builds):
    out = ['/* Generated by tools/port_addrs.py from the Steam ResidentEvil.exe image dumps: Japanese address -> this build. */',
           'typedef struct { uint32_t jp, va; } AddrPair;',
           'typedef struct { uint32_t timestamp; const AddrPair *map; unsigned count; uint32_t submit_site, submit_this,',
           '                 slot_base, slot_stride, slot_delta, menu_site; } Build;']
    for name, (ts, m, r) in builds.items():
        out.append(f'static const AddrPair addrs_{name}[] = {{' + ', '.join(f'{{{k:#x}, {v:#x}}}' for k, v in sorted(m.items())) + '};')
    out.append('static const Build builds[] = {')
    for name, (ts, m, r) in builds.items():
        out.append(f'    {{{ts:#x}, addrs_{name}, {len(m)}, {r["submit_site"]:#x}, {r["submit_this"]:#x}, {r["slot_base"]:#x}, '
                   f'{r["slot_stride"]:#x}, {r["slot_delta"]:#x}, {r["menu_site"]:#x}}},   /* {name} */')
    out.append('};')
    return '\n'.join(out) + '\n'


def main():
    src = image(EXE.read_bytes())
    rc = refs(src, text_end(src))
    builds = {}
    for dump in sys.argv[1:]:
        dst = Path(dump).read_bytes()
        m = resolve(src, dst, rc)
        r = renderer(dst, m)
        builds[Path(dump).stem] = (timestamp(dst), m, r)
        print(Path(dump).stem, hex(timestamp(dst)), {k: hex(v) for k, v in r.items()})
    (ROOT / 'src/addr_tables.h').write_text(header(builds))
    (ROOT / 'data/addrs.json').write_text(json.dumps({n: {'timestamp': hex(t), 'map': {hex(k): hex(v) for k, v in m.items()},
                                                          **{k: hex(v) for k, v in r.items()}} for n, (t, m, r) in builds.items()}, indent=1) + '\n')


if __name__ == '__main__':
    main()
