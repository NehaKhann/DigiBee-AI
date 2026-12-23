"""Local backup and explicit campaign-only reset. Never invoke remote adapters."""
import hashlib
import sqlite3
import threading
from datetime import datetime,timezone
from pathlib import Path
from contextlib import contextmanager

LOCK=threading.RLock()
TABLES=("email_designs","inbox_files","inbox_choices","workflow_state","workflow_requests","research_history","campaign_receipts","draft_edits",
        "mail_events","mail_reviews","site_search_cache","leads","runs")
CONFIRM="RESET TEST DATA"


def signature(db):
    result={}
    for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        safe=name.replace('"','""')
        digest=hashlib.sha256()
        for row in db.execute(f'SELECT * FROM "{safe}" ORDER BY rowid'):
            digest.update(repr(tuple(row)).encode())
        result[name]=digest.digest()
    return result


def backup(db):
    path=Path(db.execute("PRAGMA database_list").fetchone()[2]).resolve()
    if not path.is_file():
        raise ValueError("A saved database is required.")
    directory=path.parent/"local_backups"
    directory.mkdir(exist_ok=True)
    dest=directory/(path.stem+"-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".db")
    dest.touch(exist_ok=False)
    source=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=4)
    target=sqlite3.connect(dest)
    restore=sqlite3.connect(":memory:")
    try:
        source.backup(target)
        target.close()
        target=sqlite3.connect(dest.as_uri()+"?mode=ro",uri=True)
        target.backup(restore)
        if (restore.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or
            restore.execute("PRAGMA foreign_key_check").fetchone() or signature(restore)!=signature(db)):
            raise ValueError("Backup verification failed or records changed. No data cleared.")
        return dest
    finally:
        target.close()
        source.close()
        restore.close()


@contextmanager
def exclusive():
    if not LOCK.acquire(blocking=False):
        raise ValueError("Another operation is running. Please wait.")
    try:
        yield
    finally:
        LOCK.release()


def delete_campaign(db,run,phrase):
    confirmation=f"DELETE CAMPAIGN {run}"
    if phrase!=confirmation:
        raise ValueError("Type the campaign confirmation exactly.")
    if not db.execute("SELECT 1 FROM runs WHERE id=?",(run,)).fetchone():
        raise ValueError("Campaign no longer exists.")
    with exclusive(), db:
        db.execute("BEGIN IMMEDIATE")
        path=backup(db)
        tickets=[row[0] for row in db.execute("SELECT ticket FROM workflow_requests WHERE run=?",(run,))]
        if tickets:
            placeholders=",".join("?" for _ in tickets)
            db.execute("DELETE FROM workflow_state WHERE ticket IN ("+placeholders+")",tickets)
        db.execute("DELETE FROM workflow_requests WHERE run=?",(run,))
        db.execute("DELETE FROM campaign_receipts WHERE run=?",(run,))
        db.execute("DELETE FROM draft_edits WHERE run=?",(run,))
        db.execute("DELETE FROM research_history WHERE run=?",(run,))
        db.execute("DELETE FROM mail_reviews WHERE run=?",(run,))
        db.execute("DELETE FROM mail_outbox WHERE run=?",(run,))
        db.execute("DELETE FROM leads WHERE run=?",(run,))
        db.execute("DELETE FROM runs WHERE id=?",(run,))
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Campaign deletion failed integrity checks.")
        return path


def reset(db,phrase,expected):
    if phrase!=CONFIRM:
        raise ValueError("Type the confirmation exactly.")
    with exclusive(), db:
        db.execute("BEGIN IMMEDIATE")
        if signature(db)!=expected:
            raise ValueError("Records changed. Review the latest totals first.")
        path=backup(db)
        high=db.execute("SELECT coalesce(max(id),0) FROM runs").fetchone()[0]
        db.execute("INSERT OR REPLACE INTO run_floor VALUES(1,max(?,coalesce((SELECT last_id FROM run_floor),0)))",(high,))
        for name in TABLES:
            db.execute("DELETE FROM "+name)
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Unable to verify reset.")
        return path


def panel(db):
    import streamlit as st
    with st.expander("Reset test data"):
        st.warning("Applies to every company. Clears campaigns, leads, research versions, drafts and workflow previews after a verified backup. Only continue when all campaigns have stopped.")
        st.caption("Company profiles, services, branding, files, settings, opt-outs, delivery safeguards and provider usage stay in place. No remote resources are removed.")
        counts=[db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("runs","leads","research_history")]
        st.write(f"{counts[0]} campaigns · {counts[1]} entries · {counts[2]} previous research versions")
        if st.checkbox("I understand this clears local test history",key="reset_arm"):
            if "reset_version" not in st.session_state:
                st.session_state.reset_version=signature(db)
            phrase=st.text_input("Type RESET TEST DATA to confirm",key="reset_phrase")
            if st.button("Reset test data",disabled=phrase!=CONFIRM or not counts[0]):
                try:
                    with st.spinner("Backing up and checking the restore…",show_time=True):
                        path=reset(db,phrase,st.session_state.reset_version)
                except (ValueError,sqlite3.Error,OSError):
                    st.session_state.pop("reset_version",None)
                    st.error("Nothing cleared. Check that campaigns have stopped and backup storage is available.")
                    return
                st.session_state.clear()
                st.query_params.clear()
                st.session_state.reset_done=path.name
                st.rerun()
        else:
            st.session_state.pop("reset_version",None)
