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

def balances(db,estimate=0,apify=False,simulated=None):
    if simulated is None:
        simulated=os.getenv("DIGIBEE_FIXTURE")=="isolated" and os.path.basename(os.getenv("DIGIBEE_DB",""))=="fixture.db"
    used,daily,cycle,cap=fc.usage(db)
    cached=fc.snapshot(db)
    left=max(0,min(daily-used,cap-cycle))
    if cached:
        left=min(left,max(0,cached["remaining"]-cached["reserve"]))
    if estimate:
        st.caption(f"Firecrawl · up to {estimate} credits before caching" + (" in a comparable live search. Simulation uses zero." if simulated else f" · {left} available locally" if left else " · budget exhausted, continuing locally"))
    if estimate and estimate*4>=left and not simulated:
        st.warning(f"Research could use about {estimate} credits before caching. Local allowance remaining · {left}. Research continues locally at the limit.")
    if apify:
        st.caption("Apify · simulated dataset, no live run" if simulated else "Apify · one dataset read" if providers.dataset() else "Apify · one search operation. Cost varies. Free allowance is checked first.")
    with st.expander("Provider usage · saved balances",key="usage_"+st.session_state.get("page","")):
        if simulated:
            st.info("Simulation only. Counters belong to this test workspace. Live account balances are not queried.")
        st.write(f"Firecrawl · {used}/{daily} credits reserved today · {cycle}/{cap} this cycle")
        st.caption(f"{left} available within both limits · daily reset at 00:00 UTC. "+("" if cached else "No confirmed billing period end here."))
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
        elif not simulated:
            st.caption("No saved Apify balance yet. Use Test Apify in Settings to check the account.")
        st.caption("Gemini quota unavailable. No automatic refresh or assumed renewal dates. Daily usage follows UTC.")

def downloads(rows,name,leads):
    with st.spinner("Preparing downloads…",show_time=True):
        prepare_files(rows,name,leads)


def prepare_files(rows,name,leads):
    if not rows:
        st.info("No matching records to download.")
        return
    st.caption("Excel preserves phone formatting. CSV may show a protective apostrophe. See the column guide for definitions.")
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
    query,picked="",[]
    if not leads or key=="report-leads":
        a,b=st.columns([2,1])
        query=a.text_input("Search table",key=key+"query",live="250ms",type="search",persist_state="session").strip().casefold()
        field="Qualification" if leads else "Status"
        picked=b.multiselect(field,sorted({r[field] for r in rows}),key=key+"status",placeholder="All",persist_state="session")
    cols=st.multiselect("Visible columns",list(rows[0]),default=main,key=key+"cols",persist_state="session",help="Click any column heading to sort. Downloads include all matching rows in their saved order.") or main
    filtered=[r for r in rows if (not picked or r[field] in picked) and (not query or any(query in str(v).casefold() for v in r.values()))]
    if not filtered:
        st.info("No matching records. Clear search or remove a filter to see more.")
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
            d[k]=v
        view.append(d)
    selectable=key=="prospects"
    options={}
    if selectable:
        import hashlib
        ids=[r["Lead ID"] for r in filtered]
        revision=st.session_state.get("grid_revision",0)
        key+=str(revision)+hashlib.sha256(repr(ids).encode()).hexdigest()[:16]
        options=dict(on_select="rerun",selection_mode="single-row")
    event=st.dataframe(view,**options,column_config=cfg,hide_index=True,width="stretch",placeholder="—",row_height=40,key=key+"grid")
    if selectable:
        positions=event.selection.rows
        if positions and 0<=positions[0]<len(ids):
            st.session_state.pending_detail=ids[positions[0]]
            st.session_state.grid_revision=revision+1
            st.rerun()
    if not leads:
        st.caption(f"{len(filtered)} of {len(rows)} entries · Blank numbers or links are unavailable. See the detailed export for status.")
    return filtered

def campaign_label(r):
    c=r["config"]
    from activity import local_time
    return f"#{r['id']} · {c['category']} · {c['city']} · {local_time(r)[:10]}"


def campaigns(db,runs,key):
    paid=dict(db.execute("SELECT run,sum(credits) FROM campaign_receipts GROUP BY run"))
    rows=[files.campaign_row(r) for r in runs]
    for row in rows:
        if row["Campaign ID"] in paid:
            row["API usage"]=f"Firecrawl receipts · {paid[row['Campaign ID']]} credits"
    campaign_grid(rows,key)


@st.fragment
def campaign_grid(rows,key):
    filtered=grid(rows,key,False)
    if filtered:
        downloads(filtered,key,False)

def leads(db,runs,rows,key,all_rows=None,picked=None,rid=None):
    suppressed=set(map(tuple,db.execute("SELECT company,address FROM email_suppression")))
    lead_grid(suppressed,runs,rows,key,all_rows,picked,rid)


@st.fragment
def lead_grid(suppressed,runs,rows,key,all_rows,picked,rid):
    def convert(x):
        r=runs[x["campaign"]]
        return files.entry(x,r,(r["config"]["company"],(x.get("email") or "").strip().casefold()) in suppressed)
    filtered=grid(list(map(convert,rows)),key,True)
    panel="downloads_"+key
    def remember():
        st.session_state["open_"+panel]=st.session_state[panel]
    with st.expander("Downloads",expanded=st.session_state.get("open_"+panel,False),key=panel,on_change=remember):
        export_scope(filtered,key,all_rows,picked,rid,runs,convert)


def export_scope(filtered,key,all_rows,picked,rid,runs,convert):
    scope=["Filtered results"]+([] if key=="report-leads" else ["Selected business"])
    if all_rows is not None:
        scope+=["All leads","All qualified leads","Selected campaign"]
    selected=st.radio("Download scope",scope,horizontal=True,key=key+"scope",persist_state="session")
    if selected=="Selected business":
        filtered=[r for r in filtered if r["Lead ID"]==picked]
        if not filtered:
            return st.info("Choose a business in the matching results first.")
        st.text(filtered[0]["Business name"]+" · #"+str(filtered[0]["Campaign ID"]))
    elif selected=="Selected campaign":
        if rid is None:
            rid=st.selectbox("Campaign for download",sorted(runs,reverse=True),index=None,format_func=lambda n:campaign_label(runs[n]),key=key+"campaign",persist_state="session")
        if rid is None:
            return st.info("Choose a campaign to download.")
        filtered=list(map(convert,runs[rid]["leads"]))
    elif selected!="Filtered results":
        filtered=[convert(x) for x in all_rows if selected=="All leads" or research.qualifies(x)]
    key+="-"+selected.lower().replace(" ","-")
    if filtered:
        st.caption("1 entry in export" if len(filtered)==1 else f"{len(filtered)} entries in export")
        downloads(filtered,key,True)
    else:
        st.info("No records in this export scope.")
