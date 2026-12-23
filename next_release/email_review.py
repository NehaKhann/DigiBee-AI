"""Offline MIME packaging, approval history and suppression. No network transport."""
from email.message import EmailMessage
from email.policy import SMTP
import hashlib
import os
import re
import ssl
import smtplib

import streamlit as st
import company
import recipient
import research
import attachments


def address(value):
    value=(value or "").strip().casefold()
    if not re.fullmatch(r"[\w.+%-]+@[\w.-]+\.[a-z]{2,}",value):
        raise ValueError("Check the email address.")
    return value


def smtp_session(host,port):
    """Future authenticated transport, deliberately unreachable from UI or workflows."""
    if port!=465 or not os.getenv("DIGIBEE_SMTP_PASSWORD") or not os.getenv("DIGIBEE_SMTP_USERNAME"):
        raise ValueError("Secure SMTP is not configured")
    client=smtplib.SMTP_SSL(host,port,context=ssl.create_default_context(),timeout=10)
    try:
        client.login(os.environ["DIGIBEE_SMTP_USERNAME"],os.environ["DIGIBEE_SMTP_PASSWORD"])
        return client
    except Exception:
        client.close()
        raise


def package(x,subject,body,html,files,*,db=None,company_name=None):
    text=f"Subject: {subject}\n\n{body}"
    if not recipient.matches(x,text) or not subject.strip() or not body.strip():
        raise ValueError("Check the business and message.")
    msg=EmailMessage(policy=SMTP)
    msg["Subject"]=subject
    msg["X-Unsent"]="1"
    msg.set_content(body)
    msg.add_alternative(html,subtype="html")
    digest=hashlib.sha256((recipient.message_id(x,"Email",text)+html).encode())
    prefix=f"campaign-{x['campaign']}-{recipient.key(x)[:12]}"
    chosen={k:v for k,v in files.items() if k not in (prefix+".txt",prefix+".html")}
    if db is not None and chosen!=attachments.selected(db,x,company_name):
        raise ValueError("Attachment selection changed. Refresh the draft.")
    for filename,data in sorted(chosen.items()):
        if db is None and (filename not in (prefix+"-review.pdf",prefix+"-brochure.pdf") or not data.startswith(b"%PDF")):
            raise ValueError("Attachment identity mismatch")
        mime=attachments.MIME[filename.rsplit(".",1)[1].lower()]
        digest.update(hashlib.sha256(filename.encode()).digest())
        digest.update(hashlib.sha256(data).digest())
        msg.add_attachment(data,maintype=mime.split("/")[0],subtype=mime.split("/")[1],filename=filename)
    return msg.as_bytes(),digest.hexdigest()


def blocked(db,name,addr):
    return db.execute("SELECT 1 FROM email_suppression WHERE company=? AND address=?",(name,address(addr))).fetchone() is not None


def suppress(db,name,addr):
    addr=address(addr)
    with db:
        db.execute("INSERT OR IGNORE INTO email_suppression(company,address) VALUES(?,?)",(name,addr))
        db.execute("UPDATE mail_reviews SET status='Revoked' WHERE company=? AND address=?",(name,addr))


def belongs(db,name,x):
    return recipient.bound(db,x) and db.execute(
        "SELECT 1 FROM runs WHERE id=? AND json_extract(config,'$.company')=?",
        (x["campaign"],name)).fetchone() is not None


def approve(db,name,x,revision):
    addr=address(x.get("email"))
    if not (belongs(db,name,x) and recipient.verified(x,"email") and research.qualifies(x)):
        raise ValueError("Verify recipient identity and qualification first.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        if blocked(db,name,addr):
            raise ValueError("Opted out")
        db.execute("UPDATE mail_reviews SET status='Replaced' WHERE company=? AND prospect=? AND revision<>?",(name,recipient.key(x),revision))
        if db.execute("UPDATE mail_reviews SET status='Reviewed' WHERE revision=? AND company=? AND prospect=? AND status='Replaced'",(revision,name,recipient.key(x))).rowcount or db.execute("INSERT OR IGNORE INTO mail_reviews(revision,company,run,prospect,address,status) VALUES(?,?,?,?,?,'Reviewed')",
                      (revision,name,x["campaign"],recipient.key(x),addr)).rowcount:
            db.execute("INSERT INTO mail_events(company,revision,event) VALUES(?,?,'Content reviewed')",(name,revision))


def gate(db,name,x,revision):
    # This is a preview of blockers. A passing content review never grants permission.
    if not belongs(db,name,x) or not recipient.readiness(x)["email_ready"]:
        return "Verify recipient and sales fit"
    addr=address(x["email"])
    if blocked(db,name,addr):
        return "Opted out"
    if db.execute("SELECT 1 FROM mail_outbox WHERE revision=? OR (company=? AND run=? AND address=?)",
                  (revision,name,x["campaign"],addr)).fetchone():
        return "Duplicate blocked"
    if not db.execute("SELECT 1 FROM mail_reviews WHERE revision=? AND prospect=? AND company=? AND status='Reviewed'",
                      (revision,recipient.key(x),name)).fetchone():
        return "Review required"
    count=db.execute("SELECT count(*) FROM mail_outbox WHERE company=? AND date(created)=date('now')",(name,)).fetchone()[0]
    if count>=company.load(db,name).get("limit",0):
        return "Daily limit reached or set to zero"
    return "Permission unconfirmed · sending disabled"


def panel(db,c,x,subject,body,html,files,dirty=False):
    name=c["company"]
    with st.expander("Email review & offline test",key="offline_"+recipient.key(x)):
        st.caption("The test file contains no recipient. Nothing is sent or queued. Open it locally to review the layout and attachments.")
        with st.spinner("Preparing offline email…"):
            raw,revision=package(x,subject,body,html,files,db=db,company_name=name)
        with db:
            db.execute("UPDATE mail_reviews SET status='Replaced' WHERE prospect=? AND status='Reviewed' AND revision<>?",(recipient.key(x),revision))
        st.download_button("Download test email",raw,"test-"+revision[:12]+".eml","message/rfc822",key=revision+"test",on_click="ignore")
        if dirty:
            st.caption("Save your changes before approving content.")
            return
        reason=gate(db,name,x,revision)
        if reason=="Review required" and st.button("Approve content only",key=revision+"review"):
            try:
                approve(db,name,x,revision)
                reason=gate(db,name,x,revision)
            except ValueError as error:
                st.warning(str(error))
        if db.execute("SELECT 1 FROM mail_reviews WHERE revision=? AND status='Reviewed'",(revision,)).fetchone():
            st.success("Content reviewed · sending remains disabled")
        st.caption(reason)


def preferences(db,name):
    with st.expander("Email safety & history"):
        st.caption("Offline tests only. Future transport uses SMTP over TLS. Credentials stay outside the interface.")
        st.caption(f"Daily sending limit · {company.load(db,name).get('limit',0)} · Change under Automation Preferences.")
        with st.form("suppress"+name,clear_on_submit=True):
            addr=st.text_input("Business email to opt out")
            if st.form_submit_button("Record opt-out"):
                try:
                    suppress(db,name,addr)
                    st.success("Opt-out recorded. Existing approvals revoked.")
                except ValueError as exc:
                    st.warning(str(exc))
        st.caption(f"Suppressed addresses · {db.execute('SELECT count(*) FROM email_suppression WHERE company=?',(name,)).fetchone()[0]}")
        rows=db.execute("SELECT created,event,substr(revision,1,12) AS reference FROM mail_events WHERE company=? ORDER BY id DESC LIMIT 30",(name,)).fetchall()
        if rows:
            st.dataframe([dict(row) for row in rows],hide_index=True)
        history=db.execute("SELECT created,run AS campaign,status FROM mail_outbox WHERE company=? ORDER BY created DESC LIMIT 30",(name,)).fetchall()
        if history:
            st.dataframe([dict(row) for row in history],hide_index=True)
        st.caption("No delivery provider connected. Reviews are not deliveries.")
