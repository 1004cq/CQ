#!/usr/bin/env python3
"""Generate CQ's application/alternate icons from the checked-in, opaque artwork."""
import argparse
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

ALTERNATES = (
    'BlackIcon', 'BlackClassicIcon', 'BlackFilledIcon', 'BlueIcon',
    'BlueClassicIcon', 'BlueFilledIcon', 'WhiteFilledIcon', 'New1', 'New2',
    'Premium', 'PremiumBlack', 'PremiumTurbo',
)
ICON_SIZES = {
    'iphone': [('20', (2, 3)), ('29', (2, 3)), ('40', (2, 3)), ('60', (2, 3))],
    # iOS 15+ does not support the legacy 76pt iPad @1x home-screen icon.
    'ipad': [('20', (1, 2)), ('29', (1, 2)), ('40', (1, 2)), ('76', (2,)), ('83.5', (2,))],
    'ios-marketing': [('1024', (1,))],
}


def png_info(path):
    with path.open('rb') as stream:
        header = stream.read(33)
    if len(header) != 33 or header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:16] != b'IHDR':
        raise ValueError(f'Not a valid PNG: {path}')
    width, height, depth, color = struct.unpack('>IIBB', header[16:26])
    return width, height, depth, color


def resize(source, destination, width, height):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if (width, height) == (1024, 1024):
        shutil.copyfile(source, destination)
    elif shutil.which('sips'):
        subprocess.run(['sips', '-s', 'format', 'png', '-z', str(height), str(width),
                        str(source), '--out', str(destination)], check=True, stdout=subprocess.DEVNULL)
    else:
        # Linux development/preflight support. macOS uses the built-in sips tool.
        from PIL import Image
        with Image.open(source) as image:
            image.convert('RGB').resize((width, height), Image.Resampling.LANCZOS).save(destination, 'PNG')
    out_width, out_height, _, color = png_info(destination)
    if (out_width, out_height) != (width, height) or color not in (0, 2):
        raise ValueError(f'Generated icon must be opaque RGB/gray with expected size: {destination}')


def prepare_branding(root):
    source = root / 'build-system/CQ/CQ-AppIcon.png'
    if png_info(source) != (1024, 1024, 8, 2):
        raise ValueError('CQ-AppIcon.png must be an opaque 1024x1024 8-bit RGB PNG')
    app = root / 'Telegram/Telegram-iOS'
    catalog = app / 'CQAppIcon.xcassets'
    iconset = catalog / 'AppIcon.appiconset'
    iconset.mkdir(parents=True, exist_ok=True)
    # Remove the obsolete generated asset on repeated invocations as well.
    (iconset / 'CQ-ipad-76@1x.png').unlink(missing_ok=True)
    info = {'version': 1, 'author': 'xcode'}
    (catalog / 'Contents.json').write_text(json.dumps({'info': info}, indent=2) + '\n')
    sizes = {}
    entries = []
    for idiom, sizes_and_scales in ICON_SIZES.items():
        for size, scales in sizes_and_scales:
            for scale in scales:
                pixels = int(float(size) * scale)
                name = f'CQ-{idiom}-{size}@{scale}x.png'
                sizes[iconset / name] = (pixels, pixels)
                entries.append({'idiom': idiom, 'size': f'{size}x{size}',
                                'scale': f'{scale}x', 'filename': name})
    (iconset / 'Contents.json').write_text(json.dumps({'images': entries, 'info': info}, indent=2) + '\n')

    # Reuse the exact canonical CQ artwork in the welcome screen.
    sizes[app / 'CQWelcomeLogo.png'] = (336, 336)

    count = 0
    for name in ALTERNATES:
        directory = app / f'{name}.alticon'
        files = sorted(directory.glob('*.png'))
        if not files:
            raise ValueError(f'Missing expected alternate app icon resources: {directory}')
        for path in files:
            sizes[path] = png_info(path)[:2]
            count += 1
    # Preserve the filenames and pixel dimensions expected by the icon chooser,
    # notifications and legacy/default assets rather than breaking plist references.
    for name in ('AppIcons.xcassets', 'DefaultAppIcon.xcassets'):
        directory = app / name
        if not directory.is_dir():
            raise ValueError(f'Missing app icon catalog: {directory}')
        for path in sorted(directory.rglob('*.png')):
            sizes[path] = png_info(path)[:2]
    with tempfile.TemporaryDirectory(prefix='cq-icons-') as tmp:
        cache = {}
        for path, (width, height) in sizes.items():
            if (width, height) not in cache:
                rendered = Path(tmp) / f'{width}x{height}.png'
                resize(source, rendered, width, height)
                cache[(width, height)] = rendered
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(cache[(width, height)], path)
    shutil.copyfile(root / 'LICENSE', app / 'CQ-LICENSE.txt')
    print(f'CQ branding: generated {len(entries)} primary icons and replaced {count} alternate icons ({len(sizes)} PNGs total).')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    prepare_branding(parser.parse_args().root.resolve())
