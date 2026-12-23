"""Local, immutable attachment copies, scoped to an original email and recipient."""
import hashlib,io,re,zipfile
from pathlib import PurePath
from PIL import Image
import recipient,materials

OFFICE={"docx":("word/document.xml","wordprocessingml.document"),
        "xlsx":("xl/workbook.xml","spreadsheetml.sheet"),
        "pptx":("ppt/presentation.xml","presentationml.presentation")}
MIME={"pdf":"application/pdf","jpg":"image/jpeg","jpeg":"image/jpeg","png":"image/png",
      **{k:"application/vnd.openxmlformats-officedocument."+v[1] for k,v in OFFICE.items()}}
TOTAL=25_000_000

def limit(db,company):
    row=db.execute("SELECT mb FROM inbox_limits WHERE company=?",(company,)).fetchone()
    return max(1,min(20,row[0])) if row else 10

def validate(name,data,mb):
    ext=PurePath(name).suffix[1:].lower()
    if (not 0<len(data)<=mb*1_000_000 or ext not in MIME or len(name)>130 or
        not re.fullmatch(r"[\w][\w .()&+-]*\.\w+",name) or ".." in name or
        re.match(r"(?i)(con|nul|prn|aux|com\d|lpt\d)\.",name)):
        raise ValueError("Use a simple filename and a supported file within the size limit.")
    try:
        if ext=="pdf":
            if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:] or re.search(
                    rb"/(JS|JavaScript|Launch|OpenAction|EmbeddedFile|RichMedia|XFA|Encrypt)\b",data,re.I):
                raise ValueError()
            with materials.LOCK:
                doc=materials.pdfium.PdfDocument(data)
                try:
                    if not 0<len(doc)<=300 or any(max(doc.get_page_size(i))>4000 for i in range(len(doc))):
                        raise ValueError()
                finally:
                    doc.close()
        elif ext in OFFICE:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                items=z.infolist()
                if (len(items)>2000 or sum(i.file_size for i in items)>60_000_000 or
                    len(set(z.namelist()))!=len(items) or OFFICE[ext][0] not in z.namelist() or
                    OFFICE[ext][1].encode() not in z.read("[Content_Types].xml")):
                    raise ValueError()
                for i in items:
                    path=i.filename.lower()
                    if re.search(r"(^/|\\|\.\.|vbaproject|activex|embeddings/|externallinks/|\.(exe|bat|cmd|js|bin)$)",path):
                        raise ValueError()
                    if path.endswith((".rels",".xml")) and re.search(rb'macroEnabled|<!DOCTYPE|TargetMode\s*=\s*["\x27]External',z.read(i),re.I):
                        raise ValueError()
                if z.testzip():
                    raise ValueError()
        else:
            with Image.open(io.BytesIO(data)) as image:
                if image.format!=("PNG" if ext=="png" else "JPEG") or image.width*image.height>12_000_000:
                    raise ValueError()
                image.verify()
    except Exception as exc:
        raise ValueError("Choose a readable, non-encrypted document without macros, external Office links or active content.") from exc
    return MIME[ext]

def draft(x):
    return recipient.message_id(x,"Email",x["draft"])

def invalidate(db,x):
    db.execute("UPDATE mail_reviews SET status='Replaced' WHERE prospect=? AND status='Reviewed'",(recipient.key(x),))

def check(db,x,company):
    if not recipient.bound(db,x) or not db.execute("SELECT 1 FROM runs WHERE id=? AND json_extract(config,'$.company')=?",(x["campaign"],company)).fetchone():
        raise ValueError("This draft changed. Refresh before continuing.")

def store(db,x,company,name,data,origin="Upload"):
    validate(name,data,limit(db,company))
    key=draft(x)
    asset=hashlib.sha256(name.encode()+b"\0"+data).hexdigest()
    with db:
        db.execute("BEGIN IMMEDIATE")
        check(db,x,company)
        count,total=db.execute("SELECT count(*),coalesce(sum(length(content)),0) FROM inbox_files WHERE draft=? AND asset<>?",(key,asset)).fetchone()
        if count>=20 or total+len(data)>50_000_000:
            raise ValueError("This draft can store 20 files or 50 MB. Remove an unused file first.")
        db.execute("INSERT OR IGNORE INTO inbox_files VALUES(?,?,?,?,?)",(key,asset,name,data,origin))
    return asset

def items(db,x):
    return db.execute("""SELECT f.asset,f.name,f.content,f.origin,c.asset IS NOT NULL AS picked
        FROM inbox_files f LEFT JOIN inbox_choices c USING(draft,asset)
        WHERE f.draft=? ORDER BY f.rowid""",(draft(x),)).fetchall()

def select(db,x,company,asset,on,remove=False):
    key=draft(x)
    with db:
        db.execute("BEGIN IMMEDIATE")
        check(db,x,company)
        rows=items(db,x)
        target=next((r for r in rows if r["asset"]==asset),None)
        if not target:
            raise ValueError("This file is no longer available for this draft.")
        if on and not remove:
            others=[r for r in rows if r["picked"] and r["asset"]!=asset]
            if any(r["name"].casefold()==target["name"].casefold() for r in others):
                raise ValueError("Deselect the other file with this name first.")
            if len(target["content"])>limit(db,company)*1_000_000 or sum(len(r["content"]) for r in others)+len(target["content"])>TOTAL:
                raise ValueError("The file or selected attachments exceed your limit.")
            db.execute("INSERT OR IGNORE INTO inbox_choices VALUES(?,?)",(key,asset))
        else:
            db.execute("DELETE FROM inbox_choices WHERE draft=? AND asset=?",(key,asset))
        if remove:
            db.execute("DELETE FROM inbox_files WHERE draft=? AND asset=?",(key,asset))
        if bool(target["picked"])!=bool(on and not remove):
            invalidate(db,x)

def selected(db,x,company):
    check(db,x,company)
    rows=[r for r in items(db,x) if r["picked"]]
    if any(len(r["content"])>limit(db,company)*1_000_000 for r in rows):
        raise ValueError("Deselect files above the new size limit before downloading.")
    return {r["name"]:r["content"] for r in rows}
