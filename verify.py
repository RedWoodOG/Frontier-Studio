"""Compatibility entry point for the installed ledger."""
from pathlib import Path
import sys,subprocess
base=Path(__file__).resolve().parent
if len(sys.argv)!=2: raise SystemExit('Usage: python verify.py NEW_BACKUP_NAME')
(base/'backups').mkdir(exist_ok=True)
sys.exit(subprocess.call([sys.executable,str(base/'restore_check.py'),'workbench.sqlite3',sys.argv[1]]))
