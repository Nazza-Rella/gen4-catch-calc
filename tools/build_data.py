# 逆アセのソースと日本版の ROM から、計算機で使うデータと画像を build/ に書き出す
import json
import os
import re
import struct
import sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ndsx
from ndsx import PT

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
BUILD = os.path.join(ROOT, 'build')
os.makedirs(BUILD, exist_ok=True)
N = 493

TYPES = {
    'NORMAL': 'ノーマル', 'FIRE': 'ほのお', 'WATER': 'みず', 'ELECTRIC': 'でんき', 'GRASS': 'くさ', 'ICE': 'こおり',
    'FIGHTING': 'かくとう', 'POISON': 'どく', 'GROUND': 'じめん', 'FLYING': 'ひこう', 'PSYCHIC': 'エスパー', 'BUG': 'むし',
    'ROCK': 'いわ', 'GHOST': 'ゴースト', 'DRAGON': 'ドラゴン', 'DARK': 'あく', 'STEEL': 'はがね', 'MYSTERY': '？？？',
}
GENDER = {
    'GENDER_RATIO_MALE_ONLY': 0, 'GENDER_RATIO_FEMALE_12_5': 31, 'GENDER_RATIO_FEMALE_25': 63, 'GENDER_RATIO_FEMALE_50': 127,
    'GENDER_RATIO_FEMALE_75': 191, 'GENDER_RATIO_FEMALE_87_5': 223, 'GENDER_RATIO_FEMALE_ONLY': 254, 'GENDER_RATIO_NO_GENDER': 255,
}

# ---- 種族 ----
SPECIES_CONST = [l.strip() for l in open(os.path.join(PT, 'generated', 'species.txt'), encoding='utf-8') if l.strip()]
DIR = {}
for i in range(1, N + 1):
    DIR[i] = SPECIES_CONST[i].replace('SPECIES_', '').lower()
CONST_TO_DEX = {c: i for i, c in enumerate(SPECIES_CONST[:N + 1])}


def jp(s):
    return s.replace('－', 'ー')


species = [None]
for i in range(1, N + 1):
    d = json.load(open(os.path.join(PT, 'res', 'pokemon', DIR[i], 'data.json'), encoding='utf-8'))
    types = []
    for t in d['types']:
        n = TYPES[t.replace('TYPE_', '')]
        if n not in types:
            types.append(n)
    species.append({
        'name': jp(d['pokedex_data']['jp']['name']),
        'types': types,
        'rate': d['catch_rate'],
        'hp': d['base_stats']['hp'],
        'spd': d['base_stats']['speed'],
        'wt': d['pokedex_data']['weight'],
        'g': GENDER[d['gender_ratio']],
        'sf': d['safari_flee_rate'],
    })


# サファリでの逃げやすさ。プラチナと違う種族だけ、作品別の値（種族データの25バイト目）を持つ
for key, f in (('sfh', ndsx.narc('a/0/0/2', 'HG')), ('sfd', ndsx.narc('poketool/personal/personal.narc', 'D'))):
    for i in range(1, N + 1):
        if f[i][24] != species[i]['sf']:
            species[i][key] = f[i][24]

# パルパークで放たれる場所（ppark.narc。3作とも同じ）。1=くさむら、2=みずべ
pp = ndsx.narc('arc/ppark.narc')[0]
park = [0] + [2 if pp[(i - 1) * 6 + 1] else 1 for i in range(1, 387)]


# ---- 正面スプライト（日本版の3本の ROM。パレット番号のまま灰色で詰めた画像と、通常色・色違いのパレット）。
#      書庫は1種につき6つ：♀背面・♂背面・♀正面・♂正面・通常色・色違い ----
GRA = {'pt': ('Pt', 'poketool/pokegra/pl_pokegra.narc', 'poketool/pokegra/height.narc'),
       'dp': ('D', 'poketool/pokegra/pokegra.narc', 'poketool/pokegra/height.narc'),
       'hg': ('HG', 'a/0/0/4', 'a/0/0/5')}
COLS = 25


def pal_hex(f):
    return ''.join('%02x%02x%02x' % tuple(c[:3]) for c in ndsx.nclr(f)[0][:16])


def frames(f, tag):
    """160x80 の絵を2コマに分ける。中身が無ければ None"""
    if not f:
        return None
    im = Image.frombytes('L', (160, 80), bytes(v * 16 for v in ndsx.poke_pixels(f, tag == 'dp')))
    fr = [im.crop((k * 80, 0, k * 80 + 80, 80)) for k in range(2)]
    return fr if fr[0].getbbox() else None


def save_atlas(path, pics):
    atlas = Image.new('L', (COLS * 80, ((len(pics) + COLS - 1) // COLS) * 80), 0)
    for k, fr in enumerate(pics):
        atlas.paste(fr, ((k % COLS) * 80, (k // COLS) * 80))
    atlas.save(path, optimize=True)


# 作品別の、姿の高さと影と動き。pos = [♂の高さ, ♀の高さ, 上へのずらし, 影の横のずれ, 影の大きさ 0〜3]、
# an = [動作スクリプト番号, 開始までの待ち, 鳴き声の待ち, コマ送り [コマ, 待ち, 横ずれ]]
s8 = lambda v: v - 256 if v > 127 else v
EDIT = {'pt': ndsx.narc('poketool/poke_edit/pl_poke_data.narc')[0], 'hg': ndsx.narc('a/1/8/0', 'HG')[0]}
DP_ANM = ndsx.narc('poketool/pokeanm/pokeanm.narc', 'D')[0]
DP_POS = [ndsx.narc('poketool/pokegra/%s.narc' % k, 'D')[0] for k in ('poke_yofs', 'poke_shadow_ofx', 'poke_shadow')]


def placement(tag, i):
    if tag == 'dp':
        r = DP_ANM[i * 28:i * 28 + 28]
        return [s8(DP_POS[0][i]), s8(DP_POS[1][i]), DP_POS[2][i]], \
            [r[0], r[1], 0, [[s8(r[8 + k * 2]), r[9 + k * 2], 0] for k in range(10)]]
    r = EDIT[tag][i * 89:i * 89 + 89]
    return [s8(r[86]), s8(r[87]), r[88]], \
        [r[1], r[2], r[0], [[s8(r[3 + k * 4]), r[4 + k * 4], s8(r[5 + k * 4])] for k in range(10)]]


palettes, females, pos, motion = {}, {}, {}, {}
for tag, (r, path, hpath) in GRA.items():
    g, h = ndsx.narc(path, r), ndsx.narc(hpath, r)
    pics, fpics = [], []
    palettes[tag], females[tag], pos[tag], motion[tag] = {}, {}, [0], [0]
    for i in range(1, N + 1):
        f, m = frames(g[i * 6 + 2], tag), frames(g[i * 6 + 3], tag)
        pics += m or f
        # ♀の絵が♂と違う種族だけ、別の画像に入れる
        if m and f and any(x.tobytes() != y.tobytes() for x, y in zip(m, f)):
            females[tag][i] = len(fpics) // 2
            fpics += f
        palettes[tag][i] = [pal_hex(g[i * 6 + 4]), pal_hex(g[i * 6 + 5])]
        hf, hm = h[i * 4 + 2], h[i * 4 + 3]
        p, a = placement(tag, i)
        pos[tag].append([(hm or hf)[0], (hf or hm)[0]] + p)
        motion[tag].append(a)
    save_atlas(os.path.join(BUILD, 'sprites_%s.png' % tag), pics)
    save_atlas(os.path.join(BUILD, 'sprites_%s_f.png' % tag), fpics)
    print('sprites', tag, len(females[tag]))

# ---- アイコン（2コマ目は使わない） ----
icons = Image.new('RGBA', (32 * 32, ((N + 31) // 32) * 32), (0, 0, 0, 0))
for i in range(1, N + 1):
    im = Image.open(os.path.join(PT, 'res', 'pokemon', DIR[i], 'icon.png'))
    im = im.convert('RGBA') if im.mode == 'RGBA' else im.copy()
    if im.mode == 'P':
        im.info['transparency'] = 0
        im = im.convert('RGBA')
    icons.paste(im.crop((0, 0, 32, 32)), ((i - 1) % 32 * 32, (i - 1) // 32 * 32))
icons.save(os.path.join(BUILD, 'icons.png'), optimize=True)

# ---- 出現 ----
import encounters
import specials
games = {}
for g in ('D', 'P', 'Pt', 'HG', 'SS'):
    extra, dailies = specials.build_extra(g, CONST_TO_DEX)
    if g in ('HG', 'SS'):
        locs = encounters.build_hgss(g, CONST_TO_DEX)
    else:
        locs = encounters.build_sinnoh(g, CONST_TO_DEX, dailies)
    games[g] = {'locs': locs + extra, 'statics': specials.build_statics(g)}
    print('encounters', g, len(games[g]['locs']), len(games[g]['statics']))

# ポケモンの動作スクリプト（4バイトずつの命令列）。DP・HGSS はプラチナと違う物だけ持つ
read_anims = lambda path, r: [list(struct.unpack('<%di' % (len(f) // 4), f)) for f in ndsx.narc(path, r)]
anims = {'pt': read_anims('pokeanime/pl_poke_anm.narc', 'Pt')}
for tag, path, r in (('dp', 'pokeanime/poke_anm.narc', 'D'), ('hg', 'a/0/9/0', 'HG')):
    anims[tag] = {k: c for k, c in enumerate(read_anims(path, r)) if c != anims['pt'][k]}
data = {'species': species, 'palettes': palettes, 'females': females, 'pos': pos, 'motion': motion, 'games': games, 'park': park, 'anims': anims}
json.dump(data, open(os.path.join(BUILD, 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok', os.path.getsize(os.path.join(BUILD, 'data.json')))
