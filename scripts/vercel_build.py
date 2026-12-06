"""Prepare the existing local assets for Vercel's public-directory CDN."""
from pathlib import Path
import shutil


def main():
    root = Path(__file__).resolve().parents[1]
    shutil.copytree(root / 'loan_app/static', root / 'public/static', dirs_exist_ok=True)
    print('Prepared public/static from the existing application assets.')


if __name__ == '__main__':
    main()
