"""One worker per profile, independently of open chat/renderer. No listener.
An advisory SQLite gate in a separate file is held solely by workers. Nothing
holds the UI/dispatcher gate, or a calendar write transaction, during HTTP/STT/OCR.
"""
import json, os, sqlite3, sys, time
from contextlib import closing
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime import tick
def iteration(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(folder/'runtime-worker.sqlite',timeout=0)) as gate:
        try:gate.execute('BEGIN EXCLUSIVE')
        except sqlite3.OperationalError:return {'worked':False,'busy':True}
        calendar=folder/'calendar.sqlite'
        if not calendar.is_file():
            with profile(folder):pass
        with closing(sqlite3.connect(calendar,timeout=4)) as db:
            db.execute('PRAGMA foreign_keys=ON')
            if db.execute('PRAGMA user_version').fetchone()[0]!=12:return {'worked':False,'migrationPending':True}
            with db:return tick(db,folder)
def main():
    folder=Path(os.environ['ASTRID_DATA_DIR']).expanduser().resolve() if os.environ.get('ASTRID_DATA_DIR') else Path.home()/'.dsh/profiles/desktop/astrid-data'
    while True:
        result={}
        try:
            result=iteration(folder)
            if result.get('worked'):print('updated',flush=True)
        except (sqlite3.Error,OSError,RuntimeError,ValueError):
            # Do not log model text, tokens or local paths. A running action has a
            # committed marker; a successor will reconcile it according to its tier.
            pass
        time.sleep(0.3 if result.get('worked') else 2)
if __name__=='__main__':main()
