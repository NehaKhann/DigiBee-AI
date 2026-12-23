"""Local visual smoke test. Run with uv run --with playwright --with pillow python review_ui.py"""
from playwright.sync_api import sync_playwright
from PIL import Image
from io import BytesIO
from pathlib import Path

pages = ["Dashboard","AI Agent","Campaigns","Leads","Inbox","Reports","Settings"]
out=Path(".ui-review")
out.mkdir(exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome")
    w=b.new_page(viewport={"width":1200,"height":940})
    w.goto("http://127.0.0.1:8501")
    def ready(name):
        w.get_by_role("heading",name=name,exact=True).first.wait_for(timeout=18000)
        w.wait_for_timeout(1100)
        assert not w.locator('[data-testid=stException]').count()
    ready("Dashboard")
    for width in (1200,820,390):
        w.set_viewport_size({"width":width,"height":940})
        w.wait_for_timeout(750)
        sheet=Image.new("RGB",(min(460,width)*4,2*int(940*min(460,width)/width)), "white")
        for i,name in enumerate(pages):
            nav=w.locator('[data-testid=stSidebar]').get_by_role("button",name=name,exact=True)
            if not nav.is_visible() or nav.bounding_box()["x"]<0:
                w.locator('[data-testid=stExpandSidebarButton]').first.click(timeout=2500)
                w.wait_for_timeout(450)
            nav.click(timeout=4000)
            ready(name)
            if width<768 and nav.bounding_box() and nav.bounding_box()["x"]>0:
                w.get_by_role('button',name='Collapse sidebar').first.click(timeout=3000)
                w.wait_for_timeout(450)
            offsets=w.locator('[data-testid=stMain]').evaluate('e=>[e.scrollWidth-e.clientWidth,e.scrollTop]')
            print(width,name,offsets,flush=True)
            assert offsets==[0,0]
            if name in ("Dashboard","Reports","Campaigns"):
                labels=w.locator('[data-testid=stMetricLabel] p')
                assert labels.all_text_contents()==["Discovered","Qualified","Contactable","Drafts"]
                assert labels.evaluate_all("els=>els.every(el=>el.scrollWidth<=el.clientWidth)")
            img=Image.open(BytesIO(w.screenshot()))
            img.thumbnail((460,940))
            sheet.paste(img,(i%4*img.width,i//4*img.height))
            w.locator('[data-testid=stMain]').evaluate("e=>e.scrollTop=400")
        sheet.save(out/f"{width}.png")
    b.close()

