from pathlib import Path
import os
import tempfile
BASE_DIR = Path(__file__).resolve().parent
RUNTIME_DIR = Path(tempfile.gettempdir()) / 'coop-ledger' if os.getenv('VERCEL') == '1' else BASE_DIR / 'instance'
DB_PATH = RUNTIME_DIR / 'cooperative.db'
