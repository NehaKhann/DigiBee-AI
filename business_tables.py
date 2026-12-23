"""Saved-record table views. Rendering must never make a provider request."""
import os
import streamlit as st
import business_files as files
import firecrawl_client as fc
import providers
import research

SIMPLE=["Business name","Industry","City or region","Country","Official website","Business email","Business phone","WhatsApp",
        "Contact verification","Sales score / 100","Qualification","Recommended services","Next action","Email readiness",
        "WhatsApp readiness","Outreach permission","Drafts available","Company profile","Campaign name","Campaign ID","Lead ID"]

def balances(db,estimate=0,apify=False):
    used,daily,cycle,cap=fc.usage(db)
    cached=fc.snapshot(db)
    left=max(0,min(daily-used,cap-cycle))
    if cached:
        left=min(left,max(0,cached["remaining"]-cached["reserve"]))
    if estimate and estimate*4>=left:
        st.warning(f"Research could use about {estimate} credits before caching. Local allowance remaining · {left}. Research continues locally at the limit.")
    if apify:
        st.warning("Apify operations count against the monthly allowance. The account is checked before a new run.")
    with st.expander("Provider usage · saved balances"):
        st.write(f"Firecrawl · {used}/{daily} credits reserved today · {cycle}/{cap} this cycle")
        if cached:
            st.caption(f"Last account reading · {cached['remaining']} remaining · {cached['plan']} plan credits · checked {cached['checked']} · reported period ends {cached['end']}")
        try:
            ops=min(100,max(0,int(os.getenv("APIFY_DAILY_LIMIT","10"))))
            budget=max(0,min(1,float(os.getenv("APIFY_MONTHLY_BUDGET_USD","1"))))
        except ValueError:
            ops=budget=0
        st.write(f"Apify · {providers.used(db,'Apify')}/{ops} operations reserved today · monthly limit USD {budget:.2f}")
        info=db.execute("SELECT * FROM apify_balance WHERE slot=1").fetchone()
        if info:
            remaining=max(0,min(budget,info["cap"])-info["spent"])
            st.caption(f"Apify · USD {info['spent']:.4f} used of {info['included']:.2f} included · app headroom USD {remaining:.4f} at {info['checked']} UTC")
        else:
            st.caption("No saved Apify balance yet. Use Test Apify in Settings to check the account.")
        st.caption("Gemini quota unavailable. No automatic refresh or assumed renewal dates. Daily usage follows UTC.")

def downloads(rows,name,leads):
    with st.spinner("Preparing downloads…",show_time=True):
        prepare_files(rows,name,leads)


def prepare_files(rows,name,leads):
    if not rows:
        st.info("No matching records to download.")
        return
    st.caption(f"{len(rows)} records · Excel preserves phone formatting. CSV may show a protective apostrophe. Unknown means no saved value. Not found means the check returned no value.")
    buttons=st.columns(4 if leads else 3)
    def offer(label,data,suffix,kind="text/csv"):
        buttons.pop(0).download_button(label,data,name+suffix,kind,key=name+suffix,on_click="ignore")
    if leads:
        offer("Simple CSV",files.csv_file([{k:x[k] for k in SIMPLE} for x in rows]),"-simple.csv")
    offer("Evidence CSV" if leads else "Campaign CSV",files.csv_file(rows),"-details.csv")
    try:
        offer("Excel",files.workbook(rows),".xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    except ImportError:
        st.caption("Excel export requires openpyxl.")
    offer("Column guide",files.csv_file(files.guide(rows)),"-guide.csv")

def grid(rows,key,leads):
    if not rows:
        return []
    main=(["Business name","Qualification","Sales score / 100","Business email","Business phone","Official website","WhatsApp","Campaign ID"] if leads else
          ["Campaign ID","Campaign name","Status","Requested","Saved entries","Unique businesses","Assessed","Qualified","Qualification rate","Drafts generated"])
    a,b=st.columns([2,1])
    query=a.text_input("Search table",key=key+"query").strip().casefold()
    field="Qualification" if leads else "Status"
    picked=b.multiselect(field,sorted({r[field] for r in rows}),key=key+"status",placeholder="All")
    cols=st.multiselect("Visible columns",list(rows[0]),default=main,key=key+"cols",help="Click any column heading to sort. Downloads include all matching rows in their saved order.") or main
    filtered=[r for r in rows if (not picked or r[field] in picked) and (not query or any(query in str(v).casefold() for v in r.values()))]
    if not filtered:
        st.caption("No matches. Clear the table filters.")
        return []
    cfg={}
    for k in cols:
        if k in ("Official website","Listed website","WhatsApp"):
            cfg[k]=st.column_config.LinkColumn(help=files.GUIDE[k])
        else:
            cfg[k]=st.column_config.Column(help=files.GUIDE[k])
    numeric={k for k in cols if any(isinstance(other[k],(int,float)) for other in rows)}
    view=[]
    for row in filtered:
        d={}
        for k in cols:
            v=row[k]
            if k in ("Official website","Listed website","WhatsApp") and not files.link(v):
                v=None
            elif k in numeric and isinstance(v,str):
                v=None
            d[k]=files.safe(v) if isinstance(v,str) else v
        view.append(d)
    st.dataframe(view,column_config=cfg,hide_index=True,width="stretch",row_height=40,key=key+"grid")
    st.caption(f"{len(filtered)} of {len(rows)} entries · Blank numbers or links are unavailable. See the detailed export for status.")
    return filtered

def campaign_label(r):
    c=r["config"]
    return f"#{r['id']} · {files.ui.title(r)} · {c['service']} · {r['started'][:10]} · {c.get('provider','Unknown')} · {len(r['leads'])} results"


def campaigns(db,runs,key):
    paid=dict(db.execute("SELECT run,sum(credits) FROM campaign_receipts GROUP BY run"))
    rows=[files.campaign_row(r) for r in runs]
    for row in rows:
        if row["Campaign ID"] in paid:
            row["API usage"]=f"Firecrawl receipts · {paid[row['Campaign ID']]} credits"
    filtered=grid(rows,key,False)
    downloads(filtered,key,False)

def leads(db,runs,rows,key,all_rows=None):
    suppressed=set(map(tuple,db.execute("SELECT company,address FROM email_suppression")))
    def convert(x):
        r=runs[x["campaign"]]
        return files.entry(x,r,(r["config"]["company"],(x.get("email") or "").strip().casefold()) in suppressed)
    filtered=grid(list(map(convert,rows)),key,True)
    scope=["Filtered results"]
    if all_rows is not None:
        scope+=["All leads","All qualified leads","Selected campaign"]
        selected=st.radio("Download scope",scope,horizontal=True,key=key+"scope")
        if selected=="Selected campaign":
            rid=st.selectbox("Campaign for download",sorted(runs,reverse=True),format_func=lambda n:campaign_label(runs[n]),key=key+"campaign")
            filtered=list(map(convert,runs[rid]["leads"]))
        elif selected!="Filtered results":
            filtered=[convert(x) for x in all_rows if selected=="All leads" or research.qualifies(x)]
        key+="-"+selected.lower().replace(" ","-")
    downloads(filtered,key,True)
