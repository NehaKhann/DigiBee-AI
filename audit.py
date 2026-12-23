import ipaddress
import socket
import time
from urllib.parse import urlsplit, urljoin
from urllib.robotparser import RobotFileParser

import urllib3
from bs4 import BeautifulSoup

from discovery import AGENT
from contacts import contacts
from opportunities import evaluate
from research import domain
import enrichment


def fetch(url):
    u = urlsplit(url)
    if u.scheme not in ("http","https") or u.username is not None or not u.hostname or u.port is not None:
        raise ValueError("Unsupported URL")
    host = u.hostname.encode("idna").decode()
    ip = ipaddress.ip_address(sorted(socket.getaddrinfo(host, None, type=socket.SOCK_STREAM), key=lambda a:a[0]!=socket.AF_INET)[0][4][0])
    if not ip.is_global or ip.is_multicast:
        raise ValueError("Non-public address")
    target = f"[{ip}]" if ip.version == 6 else str(ip)
    pool = (urllib3.HTTPSConnectionPool(target, server_hostname=host, assert_hostname=host)
            if u.scheme == "https" else urllib3.HTTPConnectionPool(target))
    with pool:
        with pool.urlopen("GET", (u.path or "/") + ("?" + u.query if u.query else ""),
                          headers={"Host":host, "User-Agent":AGENT,"Accept-Encoding":"identity"},
                          retries=False, redirect=False, preload_content=False,
                          timeout=urllib3.Timeout(connect=4,read=6)) as r:
            data = r.read(1500001, decode_content=False)
            if len(data)>1500000 or r.headers.get("Content-Encoding","identity") != "identity":
                raise ValueError("Oversized or encoded response")
            return r.status, r.headers, data


def inspect_html(data, url, offers=None,research=False,business=None):
    page = BeautifulSoup(data, "html.parser")
    html=str(page) if offers else ""
    for node in page(["style","script","template","noscript"]):
        node.decompose()
    visible = page.get_text(" ", strip=True)
    if len(visible)<180 or not page.body or any(x in visible.lower()[:500] for x in
        ["just a moment","verify you are human","access denied","captcha","under maintenance","please wait while","enable javascript","domain for sale"]):
        raise ValueError("Insufficient HTML or possible verification page")
    meta = {m.get("name","").lower() for m in page.find_all("meta") if m.get("content","").strip()}
    checks = [(30, not (page.title and page.title.get_text(strip=True)), "No populated title"),
              (25, "description" not in meta, "No populated meta description"),
              (20, not any(h.get_text(strip=True) for h in page.find_all("h1")), "No text H1"),
              (15, "viewport" not in meta, "No viewport metadata"),
              (10, url.startswith("http:"), "Page served via HTTP")]
    if research:
        result=evaluate(page,html,offers,checks)
        if isinstance(research,list):
            result["alternatives"]=evaluate(page,html,research,checks)["evidence"]
        result["technical_score"]=sum(n for n,b,_ in checks if b)
        headings=[int(h.name[1]) for h in page.select("h1,h2,h3,h4,h5,h6") if h.get_text(strip=True)]
        images=page.select("img[src]")
        anchors=[a["href"][1:] for a in page.select('a[href^="#"]') if len(a["href"])>1]
        missing=sum(not (page.find(id=t) or page.find("a",attrs={"name":t})) for t in anchors)
        result["page_checks"]={
            "Page title":"Found" if not checks[0][1] else "Missing or empty",
            "Search description":"Found" if not checks[1][1] else "Missing or empty",
            "Headings":f"{headings.count(1)} main headings, {sum(b>a+1 for a,b in zip(headings,headings[1:]))} skipped levels",
            "Mobile sizing":"No viewport instruction found" if checks[3][1] else "Sizing instruction found. Layout untested.",
            "Secure connection":"HTTPS used" if url.startswith("https:") else "HTTP used. HTTPS availability unknown.",
            "Page links":f"{missing} of {len(anchors)} jump links lack a matching target in the HTML. Other destinations untested.",
            "Images":f"{len(images)} found, {sum(not i.has_attr('alt') for i in images)} without alternative text attributes, {sum(not i.get('width') or not i.get('height') for i in images)} without dimensions. File sizes untested.",
            "Structured data":"Markup detected, validity untested" if any(k in html.lower() for k in ("application/ld+json","schema.org/")) else "No standard markup detected",
            "Enquiries":"Form or direct contact link found" if page.select_one('form,a[href^="mailto:"],a[href^="tel:"],a[href*="wa.me/"]') else "No form or direct contact link detected"}
        result["_records"]=[enrichment.parse(BeautifulSoup(data,"html.parser"),url,business)]
        return dict(audit="Checked",final_url=url,**result)
    if offers:
        return dict(**contacts(page),audit="Checked",final_url=url,**evaluate(page,html,offers,checks))
    return dict(**contacts(page), audit="Checked", final_url=url, score=sum(n for n,b,_ in checks if b),
                findings=" | ".join(label for _,b,label in checks if b))


def audit(url,offers=None,research=False,business=None):
    empty = dict(score=None, findings="", final_url="")
    if not url:
        return dict(empty, audit="No website listed")
    try:
        for _ in range(4):
            remote_ok=True
            status, headers, data = fetch(urljoin(url, "/robots.txt"))
            if status in (301,302,303,307,308):
                target=urljoin(url,headers.get("Location",""))
                if domain(target)!=domain(url) or urlsplit(target).scheme!="https" or urlsplit(target).path!="/robots.txt":
                    raise ValueError("Unverified robots redirect")
                time.sleep(1)
                status,headers,data=fetch(target)
            delay = 1
            if status == 200:
                if b"<html" in data.lower():
                    raise ValueError("Unclear robots policy")
                rules = RobotFileParser()
                rules.parse(data.decode("utf8","replace").splitlines())
                remote_ok=all(rules.can_fetch(agent,url) and not rules.request_rate(agent) and
                              (rules.crawl_delay(agent) or 0)<=3 for agent in ("FirecrawlAgent","Firecrawl","*"))
                delay = rules.crawl_delay(AGENT) or 1
                if not rules.can_fetch(AGENT,url) or delay>10 or rules.request_rate(AGENT):
                    raise ValueError("Skipped per robots policy")
            elif status not in (404,410):
                raise ValueError(f"Robots HTTP {status}")
            time.sleep(delay)
            status, headers, data = fetch(url)
            if status in (301,302,303,307,308) and headers.get("Location"):
                url = urljoin(url,headers["Location"])
                time.sleep(1)
                continue
            if status != 200 or "text/html" not in headers.get("Content-Type","").lower():
                raise ValueError(f"HTTP {status} or non-HTML")
            parsed=inspect_html(data,url,offers,research,business)
            if research:
                parsed["remote_allowed"]=remote_ok
            return parsed
        raise ValueError("Too many redirects")
    except ValueError as e:
        return dict(empty, audit=str(e)[:100])
    except Exception:
        return dict(empty, audit="Network, TLS or parsing failure")

