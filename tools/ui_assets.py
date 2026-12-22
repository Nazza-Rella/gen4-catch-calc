# 戦闘画面の素材を build/ui と build/bg に書き出す（日本版のプラチナ・ハートゴールド・ダイヤモンドの ROM と pokeplatinum の画像）
import json
import os
import struct

from PIL import Image

import ndsx
from ndsx import PT

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
UI = os.path.join(ROOT, 'build', 'ui')
BG = os.path.join(ROOT, 'build', 'bg')
os.makedirs(UI, exist_ok=True)
os.makedirs(BG, exist_ok=True)


def save_variant(im, path, base):
    """作品別の絵。プラチナと同じ絵なら置かない（画面側はプラチナの絵を使う）"""
    if os.path.exists(base):
        b = Image.open(base).convert('RGBA')
        a = im.convert('RGBA')
        if a.size == b.size and a.tobytes() == b.tobytes():
            if os.path.exists(path):
                os.remove(path)
            return
    im.save(path)


def raw_tiles(raw):
    tiles = []
    for t in range(len(raw) // 32):
        tile = []
        for b in raw[t * 32:(t + 1) * 32]:
            tile += [b & 15, b >> 4]
        tiles.append(tile)
    return tiles


# 作品ごとの書庫と番号。bg=戦闘の背景（画面2、タイル3+背景、パレット bgpal+背景×3+時間帯）、obj=台座・ゲージ、
# parts=体力ゲージの部品（オーバーレイ番号, 位置, タイル数）、box=メッセージ枠の書庫とパレット
SETS = {
    'pt': {'rom': 'Pt', 'bg': 'battle/graphic/pl_batt_bg.narc', 'bgpal': 172, 'obj': 'battle/graphic/pl_batt_obj.narc',
           'hb': (71, 187, 188), 'parts': (16, 0x34560, 78), 'box': ('graphic/pl_winframe.narc', 25),
           'back': 'poketool/trgra/trbgra.narc'},
    'dp': {'rom': 'D', 'bg': 'battle/graphic/batt_bg.narc', 'bgpal': 158, 'obj': 'battle/graphic/batt_obj.narc',
           'hb': (35, 123, 124), 'parts': (11, 0x33e0c, 70), 'box': ('graphic/winframe.narc', 25),
           'back': 'poketool/trgra/trbgra.narc'},
    'hg': {'rom': 'HG', 'bg': 'a/0/0/7', 'bgpal': 176, 'obj': 'a/0/0/8',
           'hb': (71, 187, 188), 'parts': (12, 0x35ddc, 78), 'box': ('a/0/3/8', 26),
           'back': 'a/0/0/6'},
}
OBJ = {k: ndsx.narc(v['obj'], v['rom']) for k, v in SETS.items()}

# ---- 背景：マップの背景種別（0〜11、17=やぶれたせかい）× 時間帯（昼・夕・夜）。画面に見える 256x144 だけ ----
BG_NAME = {'pt': 'b%d_%d.png', 'dp': 'dpb%d_%d.png', 'hg': 'hgb%d_%d.png'}
for tag, S in SETS.items():
    f = ndsx.narc(S['bg'], S['rom'])
    scr = ndsx.nscr(f[2])
    for b in list(range(12)) + ([] if tag == 'dp' else [17]):
        ch = ndsx.ncgr(f[3 + b])
        for t in range(3):
            pals = ndsx.nclr(f[S['bgpal'] + b * 3 + t])
            im = ndsx.render_screen(ch, pals, scr).crop((0, 0, 256, 144)).convert('RGB')
            path = os.path.join(BG, BG_NAME[tag] % (b, t))
            if tag == 'pt':
                im.save(path)
            else:
                save_variant(im, path, os.path.join(BG, BG_NAME['pt'] % (b, t)))

# ---- 台座：地形ごとの自分側・相手側（NCGR）とパレットの先頭（昼・夕・夜の3つ）。セルは (自分, 相手) ----
PLAT_HG = {'path': (0x87, 0x88, 7), 'sand': (0x91, 0x92, 0x16), 'grass': (0x7F, 0x82, 1), 'puddle': (0x97, 0x98, 0x1F),
           'rocky': (0x8B, 0x8C, 0xD), 'cave': (0x95, 0x96, 0x1C), 'snow': (0x8D, 0x8E, 0x10), 'water': (0x85, 0x86, 4),
           'ice': (0x89, 0x8A, 0xA), 'building': (0x8F, 0x90, 0x13), 'marsh': (0x93, 0x94, 0x19)}
PLAT_DP = {'path': (0x5F, 0x60, 7), 'sand': (0x69, 0x6A, 0x16), 'grass': (0x57, 0x5A, 1), 'puddle': (0x6F, 0x70, 0x1F),
           'rocky': (0x63, 0x64, 0xD), 'cave': (0x6D, 0x6E, 0x1C), 'snow': (0x65, 0x66, 0x10), 'water': (0x5D, 0x5E, 4),
           'ice': (0x61, 0x62, 0xA), 'building': (0x67, 0x68, 0x13), 'marsh': (0x6B, 0x6C, 0x19)}
PLATFORM = {'pt': ((128, 131), dict(PLAT_HG, distortion=(163, 164, 49))), 'dp': ((0x58, 0x5B), PLAT_DP), 'hg': ((0x80, 0x83), PLAT_HG)}
for tag, ((pc, ec), table) in PLATFORM.items():
    o = OBJ[tag]
    pcell, ecell = ndsx.ncer(o[pc])[0], ndsx.ncer(o[ec])[0]
    for name, (pg, eg, prow) in table.items():
        pch, ech = ndsx.ncgr(o[pg]), ndsx.ncgr(o[eg])
        for t in range(3):
            pal = ndsx.nclr(o[prow + t])[0]
            for side, im in (('p', ndsx.render_cell(pch, pal, pcell, 128, 16, 256, 32)), ('e', ndsx.render_cell(ech, pal, ecell, 64, 32, 128, 64))):
                base = os.path.join(BG, '%s_%s_%d.png' % (side, name, t))
                if tag == 'pt':
                    im.save(base)
                else:
                    save_variant(im, os.path.join(BG, '%s_%s_%s_%d.png' % (tag, side, name, t)), base)

# ---- 体力ゲージ：相手の枠と、ゲージ部品（状態アイコン入り。戦闘のオーバーレイに埋め込み） ----
# レベルの数字（特殊文字の 0〜9。3作とも同じ字）。文字=色14・影=色2（DP だけは色1）に置き換えて使われる（FontSpecialChars_Init(14, 2, 15)）
spc = ndsx.ncgr(ndsx.narc('graphic/pl_font.narc')[4])


def digits(pal, shadow):
    remap = {'tiles': [[{1: 14, 2: shadow}.get(v, 0) for v in t] for t in spc['tiles'][:10]], 'w': 10, 'bpp': 4}
    return ndsx.tiles_image(remap, pal, 10)


hbpals = {}
for tag, S in SETS.items():
    o = OBJ[tag]
    suf = '' if tag == 'pt' else '_' + tag
    pal = ndsx.nclr(o[S['hb'][0]])[0]
    ndsx.render_cell(ndsx.ncgr(o[S['hb'][2]]), pal, ndsx.ncer(o[S['hb'][1]])[0], 64, 28, 128, 64).save(os.path.join(UI, 'hb_enemy%s.png' % suf))
    ov, off, n = S['parts']
    tiles = raw_tiles(ndsx.rom(S['rom']).loadArm9Overlays()[ov].data[off:off + n * 32])
    ndsx.tiles_image({'tiles': tiles, 'w': n, 'bpp': 4}, pal, n).save(os.path.join(UI, 'hb_parts%s.png' % suf))
    digits(pal, 1 if tag == 'dp' else 2).save(os.path.join(UI, 'hb_digits%s.png' % suf))
    hbpals['hb' + suf] = pal
json.dump(hbpals, open(os.path.join(ROOT, 'build', 'hbpal.json'), 'w'))

# ---- ギラティナ（オリジンフォルム）。やぶれたせかいで出る ----
gdir = os.path.join(PT, 'res', 'pokemon', 'giratina', 'forms', 'origin')
gsrc = Image.open(os.path.join(gdir, 'front.png'))
for tag, palf in (('', 'normal.pal'), ('_s', 'shiny.pal')):
    pal = [tuple(int(v) for v in l.split()) for l in open(os.path.join(gdir, palf), encoding='utf-8').read().split('\n')[3:19]]
    out = Image.new('RGBA', gsrc.size, (0, 0, 0, 0))
    op, gp = out.load(), gsrc.load()
    for y in range(gsrc.height):
        for x in range(gsrc.width):
            v = gp[x, y] & 15
            if v:
                op[x, y] = pal[v] + (255,)
    out.save(os.path.join(UI, 'giratina_o%s.png' % tag))

# ---- メッセージ欄：枠（枠の種類0）で画面下の 256x48 を描く。中は白（フォントのパレット15）、枠の外は黒で台座や主人公を隠す ----
def message_box(fch, fpal, fill):
    box = Image.new('RGBA', (256, 48), (0, 0, 0, 0))
    bx = box.load()
    x0, w = 2, 27
    for tx in range(32):
        for ty in range(6):
            if ty == 0:
                k = 0 if tx == 0 else 1 if tx == 1 else 2 if tx < x0 + w else 3 + (tx - (x0 + w))
            elif ty == 5:
                k = 12 if tx == 0 else 13 if tx == 1 else 14 if tx < x0 + w else 15 + (tx - (x0 + w))
            else:
                k = 6 if tx == 0 else 7 if tx == 1 else None if tx < x0 + w else 9 + (tx - (x0 + w))
            if k is None:
                continue
            for y in range(8):
                for x in range(8):
                    v = fch['tiles'][k][y * 8 + x]
                    bx[tx * 8 + x, ty * 8 + y] = fpal[v] + (255,) if v else (0, 0, 0, 255)
    for y in range(8, 40):
        for x in range(16, 16 + w * 8):
            bx[x, y] = fill + (255,)
    return box


white = ndsx.nclr(ndsx.narc('graphic/pl_font.narc')[7])[0][15]
for tag, S in SETS.items():
    wf = ndsx.narc(S['box'][0], S['rom'])
    message_box(ndsx.ncgr(wf[2]), ndsx.nclr(wf[S['box'][1]])[0], white).save(os.path.join(UI, 'msgbox%s.png' % ('' if tag == 'pt' else '_' + tag)))

# ---- フォント：0=システム（ゲージの名前）、1=メッセージ。1文字16x16、値は 0〜3 を 64 倍した灰色 ----
fonts = ndsx.narc('graphic/pl_font.narc')
widths = {}
for fi, tag in ((0, 'sys'), (1, 'msg')):
    d = fonts[fi]
    go, wo, cnt, mw, mh, tw, th = struct.unpack_from('<IIIBBBB', d, 0)
    im = Image.new('L', (32 * 16, ((cnt + 31) // 32) * 16), 0)
    px = im.load()
    for g in range(cnt):
        base = go + g * 64
        for t in range(4):
            for y in range(8):
                row = struct.unpack_from('<H', d, base + t * 16 + y * 2)[0]
                for x in range(8):
                    v = (row >> (14 - 2 * x)) & 3
                    px[(g % 32) * 16 + (t % 2) * 8 + x, (g // 32) * 16 + (t // 2) * 8 + y] = v * 64
    im.save(os.path.join(UI, 'font_%s.png' % tag))
    widths[tag] = list(d[wo:wo + cnt])

# ---- 主人公の後ろ姿と投げる動き。1コマ 120x84 で、主人公の中心は (56, 40)。コマごとの横のずれはセルの位置どおり ----
#      動きの長さは 1/60 秒。DP は1コマ（1/30秒）に1ずつ、プラチナと HGSS は2ずつ進むので、DP は2倍にする
BACKS = {'lucas': ('pt', 0), 'dawn': ('pt', 1), 'lucas_dp': ('dp', 0), 'dawn_dp': ('dp', 1), 'ethan': ('hg', 0), 'lyra': ('hg', 1), 'lance': ('hg', 3)}
back_seq = {}
for name, (tag, t) in BACKS.items():
    f = ndsx.narc(SETS[tag]['back'], SETS[tag]['rom'])
    if tag == 'dp':
        o = OBJ['dp']
        ch, pal, cells, anim = ndsx.ncgr(o[195 + t]), ndsx.nclr(f[t * 2 + 1])[0], ndsx.ncer(o[203 + t]), ndsx.nanr(o[211 + t])[-1]
        seq = [[c, d * 2] for c, d in anim[:4]] + [[4, 16], [0, 0]]  # 振り切った姿で8コマ待って、立ち姿に戻る
    else:
        ch, pal, cells, anim = ndsx.ncgr(f[t * 5]), ndsx.nclr(f[t * 5 + 1])[0], ndsx.ncer(f[t * 5 + 2]), ndsx.nanr(f[t * 5 + 3])[-1]
        seq = [[c, d] for c, d in anim]
    sheet = Image.new('RGBA', (120, 84 * len(cells)), (0, 0, 0, 0))
    for k, objs in enumerate(cells):
        # 1コマは 100 タイル。コマごとにタイルを差し替えて描かれる
        sheet.paste(ndsx.render_cell(ch, pal, [(x, y, w, h, n + k * 100, hf, vf, p) for x, y, w, h, n, hf, vf, p in objs], 56, 40, 120, 84), (0, k * 84))
    sheet.save(os.path.join(UI, 'back_%s.png' % name))
    back_seq[name] = seq


def indexed_to_rgba(src, box):
    pal = src.getpalette()
    part = src.crop(box)
    out = Image.new('RGBA', part.size, (0, 0, 0, 0))
    op = out.load()
    pp = part.load()
    for y in range(part.height):
        for x in range(part.width):
            v = pp[x, y]
            if v:
                op[x, y] = tuple(pal[v * 3:v * 3 + 3]) + (255,)
    return out


# ---- 投げたボール（16x16 のコマ 0〜8 と開いたボール 32x32。区切り1ドットで縦に並ぶ）とアイテムのアイコン ----
BALLS = ['master', 'ultra', 'great', 'poke', 'safari', 'net', 'dive', 'nest', 'repeat', 'timer', 'luxury', 'premier', 'dusk',
         'heal', 'quick', 'cherish', 'park']
for b in BALLS:
    src = Image.open(os.path.join(PT, 'res', 'graphics', 'battle', 'ball_throws', b + '_ball.png'))
    strip = Image.new('RGBA', (16 * 9 + 32, 32), (0, 0, 0, 0))
    for f in range(9):
        strip.paste(indexed_to_rgba(src, (0, f * 17, 16, f * 17 + 16)), (f * 16, 0))
    strip.paste(indexed_to_rgba(src, (0, 9 * 17, 32, 9 * 17 + 32)), (144, 0))
    strip.save(os.path.join(UI, 'ball_%s_spr.png' % b))
    icp = os.path.join(PT, 'res', 'graphics', 'item_icons', b + '_ball.png')
    if not os.path.exists(icp):
        continue
    ic = Image.open(icp)
    palp = icp[:-4] + '.pal'
    if os.path.exists(palp):
        icpal = [tuple(int(v) for v in l.split()) for l in open(palp, encoding='utf-8').read().split('\n')[3:19]]
    else:
        pp = ic.getpalette()
        icpal = [tuple(pp[k * 3:k * 3 + 3]) for k in range(16)]
    out = Image.new('RGBA', ic.size, (0, 0, 0, 0))
    op = out.load()
    ip = ic.load()
    for y in range(ic.height):
        for x in range(ic.width):
            v = ip[x, y]
            if v:
                op[x, y] = icpal[v] + (255,)
    out.save(os.path.join(UI, 'ball_%s.png' % b))

# ---- HGSS だけのボール（ぼんぐり・コンペ・パーク）。アイコンは pokeheartgold の item_icon、
#      投げたボールの絵は HGSS の a/0/0/8。アイテム番号順（マスター〜プレシャス、スピード〜コンペ、パーク）に
#      絵が 261 から3つおき、パレットが 83 から並ぶ ----
HG_ICON = os.path.join(ndsx.HG, 'files', 'itemtool', 'itemdata', 'item_icon')
HG_BALLS = {'fast': (723, 724), 'level': (717, 718), 'lure': (715, 716), 'heavy': (721, 722), 'love': (727, 728),
            'friend': (725, 726), 'moon': (719, 720), 'sport': (731, 732), 'park': (729, 730)}


def ball_strip(f, img, pal):
    tiles, pal = ndsx.ncgr(f[img])['tiles'], ndsx.nclr(f[pal])[0]
    spr = Image.new('RGBA', (16 * 9 + 32, 32), (0, 0, 0, 0))
    for k in range(9):
        spr.paste(ndsx.tiles_image({'tiles': tiles[k * 4:k * 4 + 4]}, pal, 2), (k * 16, 0))
    spr.paste(ndsx.tiles_image({'tiles': tiles[36:52]}, pal, 4), (144, 0))
    return spr


def hg_only(im, name):
    base = os.path.join(UI, name + '.png')
    if name.startswith('ball_park'):  # プラチナにもあるので、絵が違うときだけ別に置く
        save_variant(im, os.path.join(UI, name + '_hg.png'), base)
    else:
        im.save(base)


for k, b in enumerate(HG_BALLS):
    ch = ndsx.ncgr(open(os.path.join(HG_ICON, 'item_icon_%03d.NCGR' % HG_BALLS[b][0]), 'rb').read())
    pal = ndsx.nclr(open(os.path.join(HG_ICON, 'item_icon_%03d.NCLR' % HG_BALLS[b][1]), 'rb').read())[0]
    hg_only(ndsx.tiles_image(ch, pal, 4), 'ball_%s' % b)
    hg_only(ball_strip(OBJ['hg'], 261 + 3 * (16 + k), 83 + 16 + k), 'ball_%s_spr' % b)

# ---- ポケモンの足元の影（小・中・大の 64x16 が縦に並ぶ。3作とも同じ絵と色） ----
OTHER = ndsx.narc('poketool/pokegra/pl_otherpoke.narc')
shadow = Image.new('RGBA', (160, 80), (0, 0, 0, 0))
shadow.putdata([tuple(ndsx.nclr(OTHER[252])[0][v][:3]) + (255,) if v else (0, 0, 0, 0) for v in ndsx.poke_pixels(OTHER[251], False)])
shadow.crop((0, 0, 64, 48)).save(os.path.join(UI, 'mon_shadow.png'))

codes = {}
for code, ch in ndsx.charmap().items():
    if 1 <= code <= 509 and len(ch) == 1:
        codes.setdefault(ch, code)
if '－' in codes:
    codes['ー'] = codes['－']
json.dump({'fontWidths': widths, 'fontCodes': codes, 'backSeq': back_seq}, open(os.path.join(ROOT, 'build', 'ui_meta.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print('ui ok')
