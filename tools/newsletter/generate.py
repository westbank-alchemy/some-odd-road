#!/usr/bin/env python3
"""Generate The Standing Order from a TOML issue file. Python 3.11+."""
import argparse, base64, hashlib, html, io, json, re, sys, tomllib
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image, ImageDraw, ImageFont, ImageOps
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REFERENCE = 'STORY Nº 2 · KENYA (2025)'

def data_image(data, mime):
    return 'data:image/' + mime + ';base64,' + base64.b64encode(data).decode('ascii')

def italics(text):
    parts = text.split('*')
    if len(parts) % 2 == 0:
        raise ValueError('Unpaired asterisk in message or excerpt; use *text* for italics.')
    return ''.join(html.escape(p) if i % 2 == 0 else '<i>' + html.escape(p) + '</i>' for i, p in enumerate(parts))

def label_image(text):
    if text == REFERENCE:
        return (HERE/'reference-label.txt').read_text().strip(), 287, 16
    # 3x rasterization with fixed Special Elite size, red ink and tracking.
    font = TTFont(ROOT/'assets/fonts/special-elite-400.woff2')
    font.flavor = None
    buffer = io.BytesIO(); font.save(buffer); buffer.seek(0)
    ft = ImageFont.truetype(buffer, 48)
    tracking = 10.8
    width = sum(ft.getlength(c) for c in text) + tracking * (len(text)-1)
    image = Image.new('RGBA', (round(width)+24, 100), (0,0,0,0))
    draw = ImageDraw.Draw(image); x=8.0
    for c in text:
        draw.text((round(x), 22), c, font=ft, fill=(148,44,36,255), stroke_width=0)
        x += ft.getlength(c) + tracking
    box=image.getbbox()
    if not box: raise ValueError('Empty story label')
    image=image.crop((max(0,box[0]-8),max(0,box[1]-2),min(image.width,box[2]+7),min(image.height,box[3]+4)))
    out=io.BytesIO(); image.save(out,format='PNG')
    return data_image(out.getvalue(),'png'), round(image.width/3), round(image.height/3)

HOSTED_BUDGET = 350_000  # bytes, strict decimal KB limit
MASTHEAD_DIGEST = '1c75e50f48113f40b04c34b8'

def optimize_hosted(raw, mime, width=1200, quality=80):
    with Image.open(io.BytesIO(raw)) as image:
        out = io.BytesIO()
        if mime == 'jpeg':
            image = ImageOps.exif_transpose(image).convert('RGB')
            image.thumbnail((width, width), Image.Resampling.LANCZOS)
            image.save(out, format='JPEG', quality=quality, optimize=True, progressive=True)
        else:
            # Match the approved palette optimization for the masthead only.
            if hashlib.sha256(raw).hexdigest()[:24] == MASTHEAD_DIGEST:
                image = image.quantize(colors=256, dither=Image.Dither.NONE)
            image.save(out, format='PNG', optimize=True)
        return out.getvalue()

def host_images(document):
    pattern = r'src="data:image/(png|jpeg);base64,([A-Za-z0-9+/=]+)"'
    matches = list(re.finditer(pattern, document))
    if not matches or document.count('src="data:image/') != len(matches):
        raise ValueError('Hosted image conversion incomplete.')
    originals = {m.group(0): (m.group(1), base64.b64decode(m.group(2), validate=True)) for m in matches}
    optimized = {key: optimize_hosted(raw, mime) for key, (mime, raw) in originals.items()}
    def total_bytes():
        return sum(len(data) for data in set(optimized.values()))
    # For unusually detailed photos, reduce JPEG size from the original,
    # not from a previously compressed image. Never change displayed dimensions.
    for width, quality in [(1200, 76), (1100, 78), (1100, 74), (1000, 74), (960, 70)]:
        if total_bytes() < HOSTED_BUDGET:
            break
        for key, (mime, raw) in originals.items():
            if mime == 'jpeg':
                optimized[key] = optimize_hosted(raw, mime, width, quality)
    if total_bytes() >= HOSTED_BUDGET:
        raise ValueError(f'Hosted image payload {total_bytes()/1000:.1f} KB exceeds budget. Review images before publishing.')
    folder = ROOT/'assets/newsletter'
    folder.mkdir(parents=True, exist_ok=True)
    def replace(match):
        mime = match.group(1)
        raw = optimized[match.group(0)]
        # Hash the final compressed bytes: changed assets receive fresh URLs.
        digest = hashlib.sha256(raw).hexdigest()[:24]
        ext = 'jpg' if mime == 'jpeg' else 'png'
        filename = f'{digest}.{ext}'
        path = folder/filename
        if not path.exists() or path.read_bytes() != raw:
            path.write_bytes(raw)
        return 'src="https://someoddroad.com/assets/newsletter/' + filename + '"'
    result = re.sub(pattern, replace, document)
    print(f'Optimized hosted image payload: {total_bytes()/1000:.1f} KB ({len(matches)} image references; target <350 KB).')
    print('Prepared assets/newsletter/ files. Publish only on release day, before testing hosted HTML.')
    return result


def gmail_code(document, subject, final):
    # Preserve the API-tested HTML exactly, excluding browser-only copy controls.
    match = re.search(r'(<table\b[^>]*\bid="newsletter"[^>]*>.*?</table>)\s*<script\b', document, flags=re.S)
    if not match:
        raise ValueError('Could not isolate the newsletter table for Gmail.')
    table = match.group(1)
    if 'src="data:' in table or not re.search(r'src="https://someoddroad\.com/assets/newsletter/', table):
        raise ValueError('Gmail export requires hosted image URLs.')
    email = ('<!DOCTYPE html>\n<html lang="en">\n'
             '<head><meta charset="utf-8"><meta name="color-scheme" content="light only">'
             '<meta name="viewport" content="width=device-width,initial-scale=1"></head>\n'
             '<body style="margin:0;padding:0;background-color:#ffffff;">\n'
             + table + '\n</body></html>')
    return ('// Generated by The Standing Order. Replace Newsletter.gs with this entire file.\n'
            '// No recipient addresses or sending code are stored here.\n'
            + 'function newsletterSubject() { return ' + json.dumps(subject, ensure_ascii=True) + '; }\n'
            + 'function newsletterIsFinal() { return ' + ('true' if final else 'false') + '; }\n'
            + 'function newsletterHtml() {\n  return ' + json.dumps(email, ensure_ascii=True) + ';\n}\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('issue',type=Path,help='Issue TOML file, e.g. _newsletter/002.toml')
    parser.add_argument('--final',action='store_true',help='Require a non-homepage story URL before generating')
    parser.add_argument('--hosted',action='store_true',help='Create public image assets and use HTTPS image URLs')
    args=parser.parse_args()
    with args.issue.open('rb') as f: issue=tomllib.load(f)
    number=issue['number']; year=issue['year']; title=issue['title'].strip(); country=issue['country'].strip()
    if not isinstance(number,int) or number<1 or not title or not country or not isinstance(year,int): raise ValueError('Check number, country, year, title.')
    url=issue.get('story_url','').strip()
    if url:
        u=urlsplit(url)
        if u.scheme!='https' or u.hostname not in ('someoddroad.com','www.someoddroad.com') or not u.path.strip('/'):
            raise ValueError('Use the real HTTPS story permalink on someoddroad.com, not the homepage.')
    elif args.final:
        raise ValueError('Final output requires story_url. Do not send the preview.')
    else:
        print('PREVIEW ONLY: Read story link points to homepage until story_url is supplied.')
        url='https://someoddroad.com/'
    label=f'STORY Nº {number} · {country.upper()} ({year})'
    label_src,w,h=label_image(label)
    path=ROOT/issue['hero']
    with Image.open(path) as im:
        im.verify()
    if path.suffix.lower() in ('.jpg','.jpeg'):
        hero=data_image(path.read_bytes(),'jpeg')
    else:
        with Image.open(path) as im:
            im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((1600,1600)); b=io.BytesIO();im.save(b,format='JPEG',quality=92);hero=data_image(b.getvalue(),'jpeg')
    paras=re.split(r'\n\s*\n',issue['excerpt'].strip())
    if not issue['message'].strip() or not paras[0].strip(): raise ValueError('Message and excerpt are required.')
    excerpt='\n'.join(f'<p style="text-indent:16px;font-family:Georgia,\'Times New Roman\',serif;margin:{"0;" if i==len(paras)-1 else "0 0 8px;"}">{italics(p.replace(chr(10)," "))}</p>' for i,p in enumerate(paras))
    subject=f'Some Odd Road | Story Nº {number} | {title}'
    values={'SUBJECT':html.escape(subject),'LABEL_TEXT':html.escape(label),'LABEL_SRC':label_src,'LABEL_WIDTH':str(w),'LABEL_HEIGHT':str(h),'HERO_SRC':hero,'HERO_ALT':html.escape(issue.get('hero_alt',title),quote=True),'TITLE':html.escape(title),'MESSAGE':italics(issue['message'].strip()),'EXCERPT':excerpt,'STORY_URL':html.escape(url,quote=True)}
    template=(HERE/'template.html').read_text()
    result=re.sub(r'\{\{([A-Z_]+)\}\}',lambda m:values[m.group(1)],template)
    if args.hosted:
        result=host_images(result)
    outdir=ROOT/'_newsletter/output';outdir.mkdir(parents=True,exist_ok=True)
    output=outdir/f'standing-order-{number:03d}{"-final" if args.final else "-preview"}{"-hosted" if args.hosted else ""}.html'
    output.write_text(result,encoding='utf-8')
    print(f'Subject: {subject}\nCreated: {output.relative_to(ROOT)}')
    if args.hosted:
        export=outdir/f'standing-order-{number:03d}{"-final" if args.final else "-preview"}-gmail-code.txt'
        export.write_text(gmail_code(result, subject, args.final), encoding='utf-8')
        print(f'Gmail API code: {export.relative_to(ROOT)}')
        print('Replace Newsletter.gs with the exported code. Publish referenced images and test before sending.')
    else:
        print('Private browser preview only. No Gmail code exported.')

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,KeyError,TypeError) as e: sys.exit(f'Error: {e}')
