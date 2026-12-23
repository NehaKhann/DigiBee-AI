"""Display-only helpers. Draft and listing content is never executed as markup."""
import re
from html import escape
from urllib.parse import urlsplit,quote
from contacts import whatsapp_link

import streamlit as st


def reset_scroll():
    st.session_state.nav_id=st.session_state.get("nav_id",0)+1
    st.html("""<script>
    requestAnimationFrame(() => {
        const main = document.querySelector('[data-testid="stMain"]');
        if (main) main.scrollTo({top:0,behavior:"instant"});
        if (window.innerWidth <= 768)
            document.querySelector('[data-testid="stSidebar"][data-collapsed="false"] button[aria-label="Collapse sidebar"]')?.click();
    });
    </script>""".replace("<script>",f"<script>/* {st.session_state.nav_id} */"),unsafe_allow_javascript=True)


def contact(title,value,link=False):
    value=(value or "").strip()
    content=escape(value) if value else '<span class="muted">Not listed</span>'
    if link and value:
        try:
            parsed=urlsplit(value)
            if parsed.scheme in ("http","https") and parsed.hostname and not parsed.username:
                content=f'<a target="_blank" rel="noopener noreferrer" href="{escape(value)}">{content}</a>'
        except ValueError:
            pass
    st.html(f'<div class="contact"><small>{escape(title)}</small>{content}</div>')


def message(kind,text):
    subject=""
    body=text
    if kind=="Email":
        match=re.match(r"^\s*\**Subject\s*:\**\s*([^\r\n]+)",text,re.I)
        if match:
            subject=f'<div class="subject"><small>Subject</small><br>{escape(match[1].strip("* "))}</div>'
            body=text[match.end():].strip()
    style="chat" if kind=="WhatsApp" else "email"
    st.html(f"""<article class="message {style}">{subject}<div class="body">{escape(body)}</div>
    <button type="button" class="copyDraft" data-message="{escape(text)}">Copy {kind}</button>
    <span role="status"></span></article>""")
    clipboard()


def clipboard():
    st.html("""<script>
    if (!window.digiBeeCopyV3) {
        if (window.digiBeeCopy) document.removeEventListener('click',window.digiBeeCopy);
        window.digiBeeCopyV3=true;
        window.digiBeeCopy = async event => {
            const button=event.target.closest('button.copyDraft,button.contactCopy');
            if (!button) return;
            const status=button.nextElementSibling;
            try {
                const payload=button.dataset.b64
                    ? new TextDecoder().decode(Uint8Array.from(atob(button.dataset.b64),c=>c.charCodeAt(0)))
                    : button.dataset.message;
                if (!payload) throw new Error("No copy data");
                if (button.dataset.formatted) {
                    if (!window.ClipboardItem || !navigator.clipboard.write) {
                        status.textContent='Use Copy HTML in this browser.';
                        return;
                    }
                    const plain=new TextDecoder().decode(Uint8Array.from(atob(button.dataset.formatted),c=>c.charCodeAt(0)));
                    await navigator.clipboard.write([new ClipboardItem({
                        'text/html':new Blob([payload],{type:'text/html'}),
                        'text/plain':new Blob([plain],{type:'text/plain'})
                    })]);
                } else await navigator.clipboard.writeText(payload);
                status.textContent='Copied ✓';
            } catch {
                status.textContent=button.dataset.formatted?'Use Copy HTML in this browser.':'Select the text to copy manually.';
            }
            setTimeout(()=>status.textContent='',4000);
        };
        document.addEventListener('click',window.digiBeeCopy);
    }
    </script>""",unsafe_allow_javascript=True)


def public_contacts(row):
    parts=[]
    for field,title in (("email","Email"),("phone","Phone"),("whatsapp_link","WhatsApp"),("website","Website")):
        value=(row.get(field) or "").strip()
        link=""
        if field=="email" and re.fullmatch(r"[^\s@?<>]+@[^\s@?<>]+\.[^\s@?<>]+",value):
            link="mailto:"+quote(value,safe="@.+-_")
        elif field=="phone" and re.fullmatch(r"\+?[0-9 ().-]{5,32}",value):
            link="tel:"+re.sub(r"[^+0-9]","",value)
        elif field=="whatsapp_link":
            link=whatsapp_link(value)
        elif field=="website":
            try:
                u=urlsplit(value)
                if u.scheme in ("https","http") and u.hostname and not u.username and not re.search(r"[\s\\]",value):
                    link=value
            except ValueError:
                pass
        source=row.get("verification",{}).get(field,"Public listing")
        if row.get("provider")=="Manual" and source=="Public listing":
            source="User supplied"
        if source=="Business site":
            source="Matched site" if field=="website" else "Published on matched site"
        elif source=="Public listing":
            source="Directory · unverified"
        text=escape(value) if value else "Not found"
        if link:
            text=f'<a href="{escape(link)}" target="_blank" rel="noopener noreferrer">{text}</a>'
        copy=""
        if value:
            copy=f'<button type="button" class="contactCopy" aria-label="Copy {title} for {escape(row["name"])}" data-message="{escape(value)}">Copy</button><span role="status"></span>'
        parts.append(f'<div class="reach"><strong>{title}</strong>{copy}<div>{text}</div><small>{escape(source) if value else "Unknown"}</small></div>')
    st.html('<div class="reachGrid">'+''.join(parts)+'</div>')


def performance(data):
    columns=["Campaign","Status","Discovered","Qualified","Email ready","WhatsApp ready","Needs contact research","Drafts","Contactable"]
    st.dataframe(data,column_order=columns,hide_index=True,width="stretch",
                 column_config={"Campaign":st.column_config.TextColumn(width=240)},
                 row_height=42)
