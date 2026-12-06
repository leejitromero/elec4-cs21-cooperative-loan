"""Create a clean handoff ZIP; runtime credentials/databases are never included."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


def main():
    root=Path(__file__).resolve().parents[1]
    destination=Path.home()/'Downloads'/'ELEC4_CS21_CoopLedger_Improved.zip'
    destination.parent.mkdir(parents=True,exist_ok=True)
    ignored={'.venv','venv','__pycache__','.git','.pytest_cache','instance','public','.vercel'}
    with ZipFile(destination,'w',ZIP_DEFLATED) as archive:
        for path in sorted(root.rglob('*')):
            relative=path.relative_to(root)
            if not path.is_file() or any(part in ignored for part in relative.parts):continue
            if path.name.startswith('.env') and path.name!='.env.example':continue
            if path.suffix in {'.pyc','.log','.db','.sqlite','.sqlite3','.key','.pem'}:continue
            if any(marker in path.name for marker in ('.db-','.sqlite-','.sqlite3-')):continue
            if relative.parts[:2]==('data','processed') or path.name=='browser-console.txt':continue
            archive.write(path,Path('elec4-cs21')/relative)
    with ZipFile(destination) as archive:
        assert archive.testzip() is None
        assert not any('/instance/' in name or '/.venv/' in name or '/.vercel/' in name
                       or (Path(name).name.startswith('.env') and Path(name).name!='.env.example')
                       for name in archive.namelist())
        print(f'{destination}: {len(archive.namelist())} files; {destination.stat().st_size:,} bytes; CRC verified.')


if __name__ == '__main__':main()
