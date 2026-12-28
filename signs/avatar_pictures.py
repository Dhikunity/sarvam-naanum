"""The pictures of the person who signs: without the maker's logo, and small enough for a phone.
Usage: uv run --no-project --with pillow python signs/avatar_pictures.py <folder with the pictures> naanum/static"""

import hashlib, json, pathlib, sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter

come, to = map(pathlib.Path, sys.argv[1:3])
load = lambda name: Image.open(come / f'{name}.webp').convert('RGB')

body = load('body_color')
# The chest has a black stripe with the maker's name on it. Hands are hard to see in front of black, and that is where most signs are,
# so the stripe becomes as blue as the rest of the jacket, on the front and on the back.
name = (534, 508, 578, 532)
piece = body.crop(name)
piece.paste((22, 23, 22), mask=piece.split()[0].point(lambda v: 255 if v > 38 else 0).filter(ImageFilter.MaxFilter(3)))
body.paste(piece, name)
for box, jacket in (((374, 478, 652, 612), (430, 474, 500, 492)), ((374, 220, 652, 320), (430, 322, 600, 340))):
    piece = body.crop(box)
    tone = body.crop(jacket).resize((1, 1), Image.BOX).getpixel((0, 0))
    grain = piece.split()[1]
    dark = piece.split()[2].point(lambda v: 255 if v < 78 else 0).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(0.8))
    zip_ = Image.new('L', piece.size)
    ImageDraw.Draw(zip_).line((510.5 - box[0], 480 - box[1], 505 - box[0], 620 - box[1]), fill=255, width=6)
    dark = ImageChops.subtract(dark, zip_)  # the zip stays as wide as it was
    blue = Image.merge('RGB', [grain.point(lambda v, t=t: max(0, min(255, t + round((min(v, 40) - 22) * 0.4)))) for t in tone])
    body.paste(Image.composite(blue, piece, dark), box)
body.save(to / 'person-body.webp', quality=84, method=6)
load('body_normal').save(to / 'person-body-shape.webp', quality=72, method=6)
load('head_color').save(to / 'person-head.webp', quality=88, method=6)
# red and green: which way the skin faces. blue: how rough it is
r, g, _ = load('head_normal').split()
Image.merge('RGB', (r, g, load('head_roughness').split()[1])).save(to / 'person-head-shape.webp', quality=78, method=6)

index = json.loads((to / 'person.json').read_text())
index.pop('version', None)
files = ['person.bin', *sorted(p.name for p in to.glob('person-*.webp'))]
index['version'] = hashlib.sha256(b''.join((to / f).read_bytes() for f in files) + json.dumps(index, sort_keys=True).encode()).hexdigest()[:10]
(to / 'person.json').write_text(json.dumps(index, separators=(',', ':')))
print({f: (to / f).stat().st_size for f in files})
