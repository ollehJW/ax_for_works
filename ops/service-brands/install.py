"""Install sidebar artwork into a service's Vite public assets and current release."""
import argparse
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile

ART = Path(__file__).resolve().parent
SERVICES = ('wiaassist', 'wiacoding', 'wiameet', 'wianews', 'wiareport', 'wiavoice')


def install(frontend, service):
    css = (ART / 'sidebar.css').read_bytes()
    mark = (ART / f'{service}.svg').read_bytes()
    version = hashlib.sha256(css + mark).hexdigest()[:12]
    folder = f'assets/sidebar-{version}'
    for assets, index, base in [
        (frontend / 'public', frontend / 'index.html', '%BASE_URL%'),
        (frontend / 'dist', frontend / 'dist/index.html', f'/{service}/' if service in ('wiaassist', 'wiavoice') else './'),
    ]:
        if not index.exists() and assets.name == 'dist':
            continue
        target = assets / folder
        target.mkdir(parents=True, exist_ok=True)
        (target / 'sidebar.css').write_bytes(css)
        (target / 'mark.svg').write_bytes(mark)
        original = index.read_text()
        link = f'<link id="ax-sidebar-art" rel="stylesheet" href="{base}{folder}/sidebar.css">'
        start = original.find('<link id="ax-sidebar-art"')
        if start >= 0:
            updated = original[:start] + link + original[original.index('>', start) + 1:]
        else:
            if '</head>' not in original:
                raise ValueError(f'Missing head in {index}')
            updated = original.replace('</head>', link + '\n</head>', 1)
        if updated != original:
            with NamedTemporaryFile('w', dir=index.parent, delete=False) as tmp:
                tmp.write(updated)
            staging = Path(tmp.name)
            staging.chmod(index.stat().st_mode)
            staging.replace(index)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('service', choices=SERVICES)
    parser.add_argument('frontend', type=Path)
    args = parser.parse_args()
    install(args.frontend, args.service)
