#!/usr/bin/env python3
"""Cuts the full-page screenshots into reviewable tiles (QA aid; not part of the build).

  python3 scripts/tiles.py [name-filter ...]

Desktop pages become 1440 x 1000 slices; phone pages are laid out as columns side by side
(four 390 x 1300 slices per image). Output: screenshots/_tiles/.
"""
import glob, os, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'screenshots')
OUT = os.path.join(SRC, '_tiles')
os.makedirs(OUT, exist_ok=True)
filters = sys.argv[1:]

for f in sorted(glob.glob(os.path.join(SRC, '*.png'))):
    name = os.path.splitext(os.path.basename(f))[0]
    if filters and not any(x in name for x in filters):
        continue
    if name.endswith('-fold'):
        continue
    for old in glob.glob(os.path.join(OUT, name + '_*.png')):
        os.remove(old)
    im = Image.open(f).convert('RGB')
    w, h = im.size
    if w > 600:
        step = 1000
        for i, y in enumerate(range(0, h, step)):
            im.crop((0, y, w, min(h, y + step))).save(os.path.join(OUT, f'{name}_{i + 1:02d}.png'))
    else:
        step, per = 1300, 4
        cols = [im.crop((0, y, w, min(h, y + step))) for y in range(0, h, step)]
        for i in range(0, len(cols), per):
            group = cols[i:i + per]
            sheet = Image.new('RGB', (len(group) * (w + 10) - 10, step), (128, 0, 128))
            for j, c in enumerate(group):
                sheet.paste(c, (j * (w + 10), 0))
            sheet.save(os.path.join(OUT, f'{name}_{i // per + 1:02d}.png'))
# The first-screen phone shots (with the bottom navigation) side by side, one sheet per theme.
for theme in ('dark', 'light'):
    folds = sorted(glob.glob(os.path.join(SRC, f'{theme}-390-*-fold.png')))
    if not folds or (filters and not any(x in 'fold' for x in filters) and not any(x in theme for x in filters)):
        continue
    ims = [Image.open(f).convert('RGB') for f in folds]
    w, h = ims[0].size
    per = 4
    for i in range(0, len(ims), per):
        group = ims[i:i + per]
        sheet = Image.new('RGB', (len(group) * (w + 10) - 10, h), (128, 0, 128))
        for j, c in enumerate(group):
            sheet.paste(c, (j * (w + 10), 0))
        sheet.save(os.path.join(OUT, f'{theme}-390-folds_{i // per + 1:02d}.png'))
print(len(os.listdir(OUT)), 'tiles in', os.path.relpath(OUT))
