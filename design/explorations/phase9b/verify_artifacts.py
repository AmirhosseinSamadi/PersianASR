"""Verify exploration boundaries, links, screenshot dimensions, and palette pairs."""
from pathlib import Path
from html.parser import HTMLParser
import hashlib
import json
import struct

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[2]


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.refs, self.links = [], [], []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if 'id' in values:
            self.ids.append(values['id'])
        if 'for' in values:
            self.refs.append(values['for'])
        for attr in ['src', 'href']:
            link = values.get(attr, '')
            if link and not link.startswith(('data:', '#', 'http:', 'https:')):
                self.links.append(link)


def jpeg_size(path):
    data = path.read_bytes()
    offset = 2
    while offset < len(data):
        if data[offset] != 255:
            offset += 1
            continue
        marker = data[offset + 1]
        offset += 2
        if marker in (0xD8, 0xD9):
            continue
        length = struct.unpack('>H', data[offset:offset + 2])[0]
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack('>HH', data[offset + 3:offset + 7])
            return width, height
        offset += length
    raise ValueError(path)


def luminance(color):
    rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
    return sum(v * weight for v, weight in zip(linear, [.2126, .7152, .0722]))


def contrast(a, b):
    light, dark = sorted([luminance(a), luminance(b)], reverse=True)
    return round((light + .05) / (dark + .05), 2)


baseline = json.loads((ROOT / 'source-before.json').read_text(encoding='utf-8'))
changed = [name for name, digest in baseline.items() if not (PROJECT / name).is_file() or hashlib.sha256((PROJECT / name).read_bytes()).hexdigest() != digest]
pages = {}
for path in ROOT.glob('*.html'):
    page = Page()
    page.feed(path.read_text(encoding='utf-8'))
    pages[path.name] = {
        'duplicate_ids': sorted({name for name in page.ids if page.ids.count(name) > 1}),
        'missing_labels': [ref for ref in page.refs if ref not in page.ids],
        'missing_local_links': [link for link in page.links if not (ROOT / link).is_file()],
    }
screenshots = {p.name: jpeg_size(p) for p in (ROOT / 'screenshots').glob('*.jpg')}
result = {
    'protected_files': len(baseline),
    'changed_existing_files': changed,
    'pages': pages,
    'screenshots': screenshots,
    'contrast': {
        'ink_on_canvas': contrast('#243b33', '#f3f1e9'),
        'secondary_on_canvas': contrast('#59665d', '#f3f1e9'),
        'white_on_pine': contrast('#ffffff', '#256c54'),
        'pine_on_wash': contrast('#256c54', '#e7eee5'),
        'control_edge_on_canvas': contrast('#78867d', '#f3f1e9'),
        'paper_on_dark_dock': contrast('#fdfcf7', '#243b33'),
        'dock_secondary_on_dark': contrast('#d7e2d6', '#243b33'),
        'dirty_state_on_canvas': contrast('#805b1d', '#f3f1e9'),
    },
}
(ROOT / 'artifact-verification.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
assert not changed, changed
assert all(not errors for page in pages.values() for errors in page.values()), pages
assert len(screenshots) >= 9, screenshots
for prefix in ['a-editorial', 'b-workstation', 'c-hybrid']:
    for size in [(1366, 768), (1440, 900), (390, 844)]:
        name = f'{prefix}-{size[0]}x{size[1]}.jpg'
        width, height = screenshots[name]
        # Browser capture exports a uniformly scaled raster at the client width.
        # The requested CSS viewport is verified separately, not inferred from JPEG size.
        assert .95 <= width / size[0] <= 1 and .95 <= height / size[1] <= 1
        assert abs(width / size[0] - height / size[1]) < .002
        metrics = json.loads((ROOT / 'browser-metrics.json').read_text(encoding='utf-8'))
        entry = next(item for item in metrics if item['screenshot'] == name)
        assert entry['viewport'] == {'width': size[0], 'height': size[1]}
print(json.dumps(result, indent=2))
