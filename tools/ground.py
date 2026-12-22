# 出会う場所の足元（台座の種類）を、日本版 ROM の地図のマスから決める。
# 本物は立っているマスの種類で台座を選び、決まりの無いマスはマップの背景で選ぶ（CalcTerrain）
import collections
import json
import os
import re
import struct
import ndsx
from ndsx import PT, HG, DP

# マスの種類 → 台座
TILE = {0x02: 'grass', 0x03: 'grass', 0x08: 'cave', 0x20: 'ice', 0x21: 'sand',
        0xA4: 'marsh', 0xA5: 'marsh', 0xA6: 'marsh', 0xA7: 'marsh', 0xA8: 'snow'}
WATER = (0x10, 0x11, 0x12, 0x13, 0x14, 0x15)
# 歩いて出会うマス（草むら・洞窟の床・もりのようかんの床・草の生えた泥・洞窟や草の上の橋）
WALK = (0x02, 0x03, 0x05, 0x06, 0x08, 0x0B, 0x24, 0x25, 0x72, 0x77, 0x7B, 0xA6, 0xA7)
DEFAULT = {'GENERAL': 'path', 'PLAIN': 'path', 'OCEAN': 'water', 'WATER': 'water', 'CITY': 'building', 'FOREST': 'grass',
           'MOUNTAIN': 'rocky', 'SNOW': 'snow'}
DP_BG = ['PLAIN', 'WATER', 'CITY', 'FOREST', 'MOUNTAIN', 'SNOW', 'INDOORS_1', 'INDOORS_2', 'INDOORS_3', 'CAVE_1', 'CAVE_2', 'CAVE_3']
GAME = {'Pt': ('Pt', 'fielddata/mapmatrix/map_matrix.narc', 'fielddata/land_data/land_data.narc'),
        'D': ('D', 'fielddata/mapmatrix/map_matrix.narc', 'fielddata/land_data/land_data.narc'),
        'HG': ('HG', 'a/0/4/1', 'a/0/6/5')}
_maps = {}


def terrain(tile, bg):
    return TILE.get(tile) or DEFAULT.get(bg) or ('cave' if bg.startswith('CAVE') else 'building')


def read(path):
    return open(path, encoding='utf-8').read()


def headers(game):
    """マップ番号 → (名前, 行列の番号, 背景)"""
    out = {}
    if game == 'HG':
        ids = dict(re.findall(r'#define (MAP_\w+)\s+\(?(\d+)', read(os.path.join(HG, 'include', 'constants', 'maps.h'))))
        for name, b in re.findall(r'\[(MAP_\w+)\]\s*=\s*\{(.*?)\n\s*\},', read(os.path.join(HG, 'src', 'data', 'map_headers.h')), re.S):
            out[int(ids[name])] = (name, int(re.search(r'matrix_(\d{4})', b).group(1)), re.search(r'BATTLE_BG_(\w+)', b).group(1))
    elif game == 'Pt':
        order = read(os.path.join(PT, 'generated', 'map_headers.txt')).split()
        for name, b in re.findall(r'\[(MAP_HEADER_\w+)\]\s*=\s*\{(.*?)\n    \},', read(os.path.join(PT, 'include', 'data', 'map_headers.h')), re.S):
            out[order.index(name)] = (name, int(re.search(r'map_matrix_(\d+)', b).group(1)), re.search(r'BACKGROUND_(\w+)', b).group(1))
    else:
        rows = [l for l in read(os.path.join(DP, 'arm9', 'src', 'map_header.c')).split('\n') if re.match(r'\s+\{ NARC_area_data', l)]
        for i, l in enumerate(rows):
            m = re.search(r'// (MAP_\w+)', l)
            bg = int(re.search(r'MAPSEC_\w+, \d+, \d+, \d+, (\d+),', l).group(1))
            out[i] = (m.group(1) if m else str(i), int(re.search(r'map_matrix_narc_(\d+)', l).group(1)), DP_BG[bg] if bg < 12 else 'OTHER')
    return out


class Maps:
    def __init__(self, game):
        rom, m, l = GAME[game]
        self.matrix, self.land, self.hg = ndsx.narc(m, rom), ndsx.narc(l, rom), game == 'HG'
        self.head = headers(game)
        self.by_name = {v[0]: k for k, v in self.head.items()}
        self.grids, self.tiles = {}, {}

    def grid(self, i):
        """行列 = (横, 縦, 区画ごとのマップ番号か None, 区画ごとの地形の番号)"""
        if i not in self.grids:
            d = self.matrix[i]
            w, h, ids, alt, n = d[:5]
            p, k = 5 + n, w * h
            own = struct.unpack_from('<%dH' % k, d, p) if ids else None
            p += (k * 2 if ids else 0) + (k if alt else 0)
            self.grids[i] = w, h, own, struct.unpack_from('<%dH' % k, d, p)
        return self.grids[i]

    def chunk(self, i):
        """32x32 マス。下位8ビットが種類、最上位が通れない印"""
        if i not in self.tiles:
            d = self.land[i]
            self.tiles[i] = struct.unpack_from('<1024H', d, 20 + struct.unpack_from('<H', d, 18)[0] if self.hg else 16)
        return self.tiles[i]

    def walk(self, name):
        """そのマップを歩いて出会うときに一番多い台座。出会うマスが無ければ None"""
        i = self.by_name[name]
        _, m, bg = self.head[i]
        w, h, own, land = self.grid(m)
        c = collections.Counter()
        for k in range(w * h):
            if land[k] != 0xFFFF and (own is None or own[k] == i):
                for t in self.chunk(land[k]):
                    if t & 0xFF in WALK and not t & 0x8000:
                        c[terrain(t & 0xFF, bg)] += 1
        return c.most_common(1)[0][0] if c else None

    def beside(self, name, spots):
        """木や岩（マスの集まりの一覧）の隣に立ったときに一番多い台座"""
        _, m, bg = self.head[self.by_name[name]]
        w, h, _, land = self.grid(m)
        c = collections.Counter()
        for spot in spots:
            for x, y in spot:
                for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    k = p[1] // 32 * w + p[0] // 32
                    if p in spot or min(p) < 0 or p[0] >= w * 32 or p[1] >= h * 32 or land[k] == 0xFFFF:
                        continue
                    t = self.chunk(land[k])[p[1] % 32 * 32 + p[0] % 32]
                    if not t & 0x8000 and t & 0xFF not in WATER:
                        c[terrain(t & 0xFF, bg)] += 1
        return c.most_common(1)[0][0] if c else terrain(0, bg)


def maps(game):
    if game not in _maps:
        _maps[game] = Maps(game)
    return _maps[game]


def rocks(events):
    """HGSS のマップの、いわくだきで壊せる岩の場所"""
    d = json.load(open(os.path.join(HG, 'files', 'fielddata', 'eventdata', 'zone_event', events + '.json'), encoding='utf-8'))
    return [{(o['x'], o['z'])} for o in d.get('objects', []) if o['spriteId'] == 'SPRITE_BREAKROCK']
