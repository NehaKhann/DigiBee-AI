"""Small serial requests for interactive discovery. Cache only validated responses."""
import copy
import time
import threading
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import requests

AGENT = "DigiBeeResearch/1.1 (https://digibee.com.my/)"
_lock = threading.Lock()
_cache = {}
_next = {}


class Unavailable(Exception):
    pass


def retry_after(value):
    try:
        return max(0,int(value))
    except ValueError:
        try:
            return max(0,parsedate_to_datetime(value).timestamp()-time.time())
        except (ValueError,TypeError,OverflowError):
            return 60


def fetch(url, params, field, log, *, post=False, ttl=1800, attempts=2):
    host=urlsplit(url).hostname
    key=(url,field,post,tuple(sorted(params.items())))
    with _lock:
        if key in _cache and _cache[key][0]>time.monotonic():
            log("Using recent search results.",f"{host} cache hit")
            return copy.deepcopy(_cache[key][1])
        for attempt in range(attempts):
            delay=_next.get(host,0)-time.monotonic()
            if delay>4:
                log("This source needs a break.",f"{host} cooldown")
                raise Unavailable(host)
            if delay>0:
                time.sleep(delay)
            _next[host]=time.monotonic()+1.5
            status=None
            try:
                method=requests.post if post else requests.get
                r=method(url,headers={"User-Agent":AGENT},timeout=(4,14 if post else 9),
                         allow_redirects=False,**{"data" if post else "params":params})
                status=r.status_code
                if r.headers.get("Retry-After"):
                    _next[host]=max(_next[host],time.monotonic()+retry_after(r.headers["Retry-After"]))
                elif status==429:
                    _next[host]=time.monotonic()+60
                if status!=200:
                    raise Unavailable(f"HTTP {status}")
                data=r.json()
                log("Received a live response.",host)
                if not isinstance(data,dict) or not isinstance(data.get(field), (dict if field in ("parse","entities") else list)):
                    raise Unavailable("Invalid data structure")
                if not data.get("remark") and data[field]:
                    if len(_cache)>=96:
                        _cache.pop(next(iter(_cache)))
                    _cache[key]=(time.monotonic()+ttl,copy.deepcopy(data))
                return data
            except (requests.RequestException,ValueError,Unavailable) as exc:
                reason=str(exc) if isinstance(exc,Unavailable) else type(exc).__name__
                log("The listing service didn’t respond as expected.",f"{host} attempt {attempt+1}: {reason}")
                if status not in (None,200,408,429,500,502,503,504) or attempt+1==attempts or _next[host]-time.monotonic()>4:
                    break
                wait=2**(attempt+1)
                log(f"Trying again in {wait} seconds…",f"{host} backoff {wait}s")
                time.sleep(wait)
        if post and attempts>1:
            _next[host]=max(_next[host],time.monotonic()+60)
    raise Unavailable(host)
