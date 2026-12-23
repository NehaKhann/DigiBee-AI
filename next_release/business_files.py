"""Explicit public fields only. No provider calls or raw record serialization."""
import csv
import io
import re
from urllib.parse import urlsplit
import pycountry
import presentation as ui
import research
import recipient

UNKNOWN="Unknown"
NA="Not applicable"
NR="Not researched"
GUIDE={}
def define(lines):
    for line in lines.strip().splitlines():
        label,help_text=line.split("|",1)
        GUIDE[label]=help_text

define("""
Lead ID|Stable reference for one listing in one campaign. Repeat campaigns have different IDs.
Business name|Business as named in the public listing.
Industry|Campaign target industry.
Category|More specific classification supplied with the listing, when recorded.
Country|Campaign target country.
City or region|Area chosen for the campaign.
Address|Public business address as recorded.
Official website|Site matched to the business during research.
Listed website|Website candidate. Check identity before relying on it.
Rating|Public rating in the source scale.
Reviews|Public review count at discovery.
Business email|Published role or business-name mailbox. Ambiguous addresses are withheld. Verify permission before use.
Business phone|Public phone as recorded. This does not establish WhatsApp availability.
WhatsApp|Published WhatsApp link. Does not imply consent.
Contact person|Only confirmed public business representatives are eligible. Currently not collected.
Designation|Confirmed professional title. Currently not collected.
Social links|Public profile links found on the business site.
Contact verification|Business site means published on a matched website. Delivery has not been tested.
Campaign ID|Saved campaign number.
Campaign name|Recorded name or a label based on industry and location.
Company profile|Company offering the services.
Selected services|Services offered by this campaign.
Discovered|Listing discovery time when recorded.
Discovery provider|Source of the listing or selected campaign source.
Research provider|Research tools recorded for this entry. Additional providers are shown only when used.
Last research|Recorded time of the most recent saved check.
Business needs|Observations used in scoring. Limited evidence does not establish buying intent.
Supporting evidence|Services paired with their recorded observations.
Recommended services|Campaign services supported by meaningful evidence.
Business fit / 40|Awarded points for matching the target customer.
Service need / 40|Awarded points for evidence relevant to selected services.
Contact score / 20|Awarded points for contact availability, independent of permission.
Sales score / 100|Stored sales qualification score. Separate from website audit scores.
Threshold|Minimum sales score set for the campaign. Evidence is also required.
Qualification|Current sales assessment. Unassessed entries have no sales score.
Explanation|Why the business met criteria or needs review.
Next action|Suggested manual step based on the saved result.
Email readiness|Requires qualification and a business-site email. Permission is separate.
WhatsApp readiness|Requires qualification, a confirmed WhatsApp contact and consent.
Outreach permission|No permission is inferred from a public listing. Check recorded opt-outs separately.
Drafts available|Saved draft channels. No message has been sent by DigiBee.
Outreach|Current delivery capability of the app.
Follow-up|No follow-up integration enabled.
Customer response|No incoming message tracking enabled.
Meeting|No meeting integration enabled.
Website verification|Whether the website matched the business identity.
Research coverage|Matched research, incomplete checks or no recorded research.
Sources|Public supporting links without query strings or embedded credentials.
Attribution|Credit for public listing sources.
Research limitations|Missing verification, incomplete checks or limited evidence.
Campaign date (UTC)|Campaign start in UTC.
Status|Campaign execution outcome. Completion does not guarantee qualification.
Requested|Number of prospects requested.
Listings checked|Raw discovery candidates before exclusions when measured.
Duplicates|Repeated candidates excluded during discovery. Unknown if no counter was saved.
Saved entries|All listing records saved to this campaign.
Unique businesses|Distinct relevant businesses within this campaign.
Researched|Unique businesses with matched research under the current report rules.
Assessed|Unique businesses with a sales score.
Qualified|Assessed businesses meeting the evidence and score rules.
Qualification rate|Qualified divided by assessed businesses.
Verified contacts|Unique businesses with at least one site-confirmed contact.
Email ready|Qualified businesses with a verified business email.
WhatsApp ready|Businesses eligible for WhatsApp including recorded permission.
Drafts generated|Number of saved messages across both channels and all entries.
API usage|Campaign-specific measured usage only. Account totals are never allocated to campaigns.
""")

def clean(value):
    if not isinstance(value,str):
        return value if type(value) in (float,int) else UNKNOWN
    text=re.sub(r"[\x00-\x1f\x7f]"," ",value).strip()
    if re.search(r"(?i)(?:api[_ -]?key|token|password|secret|authorization)\s*[:=]|bearer\s+|AIza[\w-]{20,}|apify_api_|fc-[a-z0-9]{20,}|://[^/\s]*@",text):
        return "Withheld"
    return text[:32767] or UNKNOWN

def link(value):
    try:
        p=urlsplit(value or "")
        if p.scheme in ("https","http") and p.hostname and not p.username and not p.password:
            return clean(p._replace(query="",fragment="").geturl())
    except (TypeError,ValueError,AttributeError):
        pass
    return ""

def join(items,missing=UNKNOWN):
    return " • ".join(dict.fromkeys(str(t) for t in items if t)) or missing

def common(r):
    c=r["config"]
    country=pycountry.countries.get(alpha_2=c["country"])
    return {"Campaign ID":r["id"],"Campaign name":c.get("campaign_name") or ui.title(r),
            "Company profile":c["company"],"Industry":c["category"],"Country":country.name if country else c["country"],
            "City or region":c["city"],"Selected services":c["service"]}

def mailbox(x):
    from enrichment import ROLE_EMAIL
    from site_match import core
    addr=x.get("email") or ""
    if not addr or ROLE_EMAIL.fullmatch(addr):
        return addr
    brand=core(x["name"])
    if len(brand)>=4 and brand in core(addr.partition("@")[0]) and re.fullmatch(r"[\w.+%-]+@[\w.-]+\.[a-zA-Z]{2,}",addr):
        return addr
    return "Withheld"


def entry(x,r,opted=False):
    import insights
    if x["campaign"]!=r["id"]:
        raise ValueError("Campaign mismatch")
    checked=bool(x.get("checked_at") or x.get("audit")=="Checked")
    missing="Not found" if checked else NR
    matched=x.get("identity_verified")
    web=link(x.get("website"))
    evidence=x.get("sales_evidence",{})
    points=x.get("need_points",{})
    strong=research.meaningful(points)
    outcome=insights.bucket(x)
    yes=outcome=="Qualified"
    ready=recipient.readiness(x)
    reason=join([re.sub(r"\s*\(\+\d+\)","",s) for s in x.get("rationale",[])],
                "No sales assessment recorded" if outcome=="Unassessed" else outcome)
    if points and not strong:
        reason="Minor website checks alone do not establish a sales need. "+reason
    if outcome=="Below criteria" and x.get("threshold") is not None and x["sales_score"]<x["threshold"]:
        reason=f"Score below the campaign minimum of {x['threshold']}. "+reason
    limitation=NR if not checked else ("No website confirmed" if not web else "Website identity unconfirmed" if not matched else
               "Insufficient evidence of need" if not strong else "No additional limitation recorded")
    if outcome=="Unassessed":
        action="Complete sales assessment"
    elif yes:
        action="Confirm permission before outreach" if not ready["needs"] else "Verify missing channel contacts"
    elif not matched:
        action="Check official website and business identity"
    else:
        action="Review customer fit and evidence of need"
    if opted:
        action="Respect email opt-out"
    sources=x.get("sources",{})
    fields={"Email":"email","Phone":"phone","WhatsApp":"whatsapp_link"}
    verify=join((label+" — "+("Business site" if recipient.verified(x,k) or
        (k=="phone" and matched and sources.get(k) and x.get("verification",{}).get(k)=="Business site")
        else "Unverified") for label,k in fields.items() if x.get(k)),missing)
    row={"Lead ID":recipient.key(x),"Business name":x["name"],"Category":x.get("listing_category"),
         "Address":x.get("address"),"Official website":web if matched and web else missing,
         "Listed website":web or missing,"Rating":x.get("rating"),"Reviews":x.get("reviews"),
         "Business email":mailbox(x) or missing,"Business phone":x.get("phone") or missing,
         "WhatsApp":link(x.get("whatsapp_link")) or missing,"Contact person":UNKNOWN,"Designation":UNKNOWN,
         "Social links":join(map(link,x.get("social_links",[])),missing),"Contact verification":verify,
         **common(r),"Discovered":x.get("discovered_at"),"Discovery provider":x.get("provider"),
         "Research provider":("Local website checks"+(" + Firecrawl" if x.get("extra_provider")=="Firecrawl" else "")) if web and checked else NR,
         "Last research":x.get("checked_at") or (UNKNOWN if checked else NR),
         "Business needs":join((ui.FINDINGS.get(k,k) for k in points),missing),
         "Supporting evidence":join((s+" — "+ui.FINDINGS.get(v,v) for s,items in evidence.items() for v in items),missing),
         "Recommended services":join(evidence) if strong else "Review needed",
         "Business fit / 40":x.get("fit"),"Service need / 40":x.get("need"),"Contact score / 20":x.get("contact_points"),
         "Sales score / 100":x.get("sales_score"),"Threshold":x.get("threshold"),"Qualification":outcome,
         "Explanation":reason,"Next action":action,"Email readiness":"Ready" if ready["email_ready"] else "Not ready",
         "WhatsApp readiness":"Ready" if ready["whatsapp_ready"] else "Consent required" if ready["whatsapp"] else "Not verified",
         "Outreach permission":"Email opted out" if opted else "No permission recorded",
         "Drafts available":join([ch for ch,k in [("Email","draft"),("WhatsApp","whatsapp_draft")] if x.get(k)],"None"),
         "Outreach":"Sending disabled","Follow-up":NA,"Customer response":"Not tracked","Meeting":"Not tracked",
         "Website verification":"Matched" if matched else "Unconfirmed" if web else missing,
         "Research coverage":"Matched" if x.get("researched") else "Incomplete" if checked else NR,
         "Sources":join(map(link,[x["source"],x.get("corroboration"),*sources.values(),*x.get("checked_pages",[])])),
         "Attribution":x.get("attribution"),"Research limitations":limitation}
    return {k:clean(v) for k,v in row.items()}

def campaign_row(r):
    import insights
    m=insights.stats([r])
    c=r["config"]
    stats=c.get("research_stats",{})
    state={"Saved":"Completed","Incomplete":"Interrupted"}.get(r["status"],r["status"])
    action=("Review discovery and retry" if state!="Completed" else "Research missing details" if
        m["Unique businesses"]>m["Matched website"] else "Review qualified prospects" if m["Qualified"] else "Review offer fit")
    row={**common(r),"Campaign date (UTC)":r["started"],"Status":state,"Discovery provider":c.get("provider"),
         "Requested":c.get("limit"),"Listings checked":stats.get("candidates"),"Duplicates":stats.get("duplicates"),
         "Saved entries":len(r["leads"]),"Unique businesses":m["Unique businesses"],"Researched":m["Matched website"],
         "Assessed":m["Assessed"],"Qualified":m["Qualified"],"Qualification rate":insights.rate(m),
         "Verified contacts":m["Site-confirmed contact"],"Email ready":m["Email ready"],"WhatsApp ready":m["WhatsApp ready"],
         "Drafts generated":sum(map(ui.count,r["leads"])),"API usage":"Not attributed","Next action":action}
    return {k:clean(v) for k,v in row.items()}

def safe(value):
    v=clean(value)
    if isinstance(v,str) and re.match(r"^[\s\u200b-\u200f\ufeff]*[=+\-@＝＋－＠]|^0\d|^\d{12,}",v):
        return "'"+v
    return v

def csv_file(rows):
    buf=io.StringIO(newline="")
    writer=csv.writer(buf,quoting=csv.QUOTE_ALL)
    writer.writerow(rows[0])
    for row in rows:
        writer.writerow(safe(row[k]) for k in rows[0])
    return buf.getvalue().encode("utf-8-sig")

def guide(rows):
    return [{"Column":k,"Meaning":GUIDE[k]} for k in rows[0]]

def workbook(rows):
    from openpyxl import Workbook
    from openpyxl.styles import PatternFill,Font,Alignment
    wb=Workbook()
    for i,(name,data) in enumerate([("Results",rows),("Column guide",guide(rows))]):
        ws=wb.create_sheet(name) if i else wb.active
        ws.title=name
        ws.freeze_panes="B2"
        ws.sheet_view.showGridLines=False
        for n,values in enumerate([list(data[0])]+[[row[k] for k in data[0]] for row in data],1):
            for j,v in enumerate(values,1):
                cell=ws.cell(n,j,clean(v))
                if isinstance(cell.value,str):
                    cell.data_type="s"
                    cell.number_format="@"
                cell.font=Font(name="Calibri",bold=n==1,color="FFDC63" if n==1 else "16483B")
                cell.fill=PatternFill("solid",fgColor="075C48" if n==1 else "EFF8F4" if n%2==0 else "FFFFFF")
                cell.alignment=Alignment(vertical="center",wrap_text=True)
                if n==1:
                    ws.column_dimensions[cell.column_letter].width=88 if v=="Meaning" else 48 if v in ("Explanation","Supporting evidence","Next action","Sources","Business needs") else 28
            ws.row_dimensions[n].height=32 if n==1 else 54
        ws.auto_filter.ref=ws.dimensions
    buf=io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
