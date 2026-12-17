"""Check package integrity and extract to a fresh folder for Windows CI."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile
from alpha.build_alpha import allowed_path


def extract_verified(archive, destination):
    dest = Path(destination)
    if dest.exists():
        raise ValueError('Extraction destination must not exist')
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if len(set(n.casefold() for n in names)) != len(names):
            raise ValueError('Duplicate ZIP paths')
        sums = json.loads(z.read('ALPHA-SHA256.json'))
        if set(names) != set(sums) | {'ALPHA-SHA256.json'}:
            raise ValueError('Unexpected ZIP contents')
        if not {'app/main.py', 'app/LICENSE', 'app/requirements.txt', 'Launch-BATMAN.cmd'} <= set(sums):
            raise ValueError('Missing application files')
        for name, digest in sums.items():
            if name not in ('Launch-BATMAN.cmd', 'README-ALPHA.txt'):
                allowed_path(name)
                if any(':' in part or part.endswith(('.', ' ')) for part in PurePosixPath(name).parts):
                    raise ValueError('Unsafe Windows path')
            if hashlib.sha256(z.read(name)).hexdigest() != digest:
                raise ValueError(f'Checksum mismatch: {name}')
        dest.mkdir(parents=True)
        for name in names:
            target = dest.joinpath(*PurePosixPath(name).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(name))
    return dest


if __name__ == '__main__':
    import sys
    print(extract_verified(sys.argv[1], sys.argv[2]))
