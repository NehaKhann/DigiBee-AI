import re
from urllib.parse import urlsplit, unquote, parse_qs


def whatsapp_link(value):
    """Keep only published direct links, dropping tracking and prefilled text."""
    try:
        url = urlsplit(value.strip())
        if url.scheme != "https" or url.username or url.port:
            return ""
        if url.hostname == "wa.me" and re.fullmatch(r"/(?:\+?\d{7,15}|message/[A-Za-z0-9_-]+)/?", url.path):
            return "https://wa.me" + url.path
        if url.hostname in ("api.whatsapp.com", "web.whatsapp.com") and url.path.rstrip("/") == "/send":
            phone = parse_qs(url.query).get("phone", [""])[0].strip()
            if re.fullmatch(r"\+?\d{7,15}", phone):
                return f"https://{url.hostname}/send?phone={phone.lstrip('+')}"
    except ValueError:
        pass
    return ""


def contacts(page):
    result = {}
    for tag in page.select("a[href]"):
        href = tag["href"].strip()
        if href.lower().startswith("tel:"):
            number = unquote(href[4:]).split("?")[0].strip()
            if re.fullmatch(r"\+?[\d ()-]{7,30}", number):
                result.setdefault("phone", number)
        link = whatsapp_link(href)
        if link:
            result.setdefault("whatsapp_link", link)
    return result
