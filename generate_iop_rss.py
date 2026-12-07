import datetime
import email.utils
import html
import json
import os
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET


GITHUB_USER = "Litangd"
REPO_NAME = "IOP-RSS"
BRANCH = "main"
ITEMS_PER_FEED = 30
OUTPUT_DIR = "feeds"
JOURNALS = [
    {
        "issn": "0026-1394",
        "slug": "metrologia",
        "title": "Metrologia",
        "homepage": "https://iopscience.iop.org/journal/0026-1394",
    },
    {
        "issn": "0957-0233",
        "slug": "mst",
        "title": "Measurement Science and Technology (MST)",
        "homepage": "https://iopscience.iop.org/journal/0957-0233",
    },
    {
        "issn": "1361-6382",
        "slug": "cqg",
        "title": "Classical and Quantum Gravity (CQG)",
        "homepage": "https://iopscience.iop.org/journal/1361-6382",
    },
    {
        "issn": "2631-7990",
        "slug": "ijem",
        "title": "International Journal of Extreme Manufacturing (IJEM)",
        "homepage": "https://iopscience.iop.org/journal/2631-7990",
    },
]

USER_AGENT = (
    f"Zotero-IOP-RSS/1.0 (https://github.com/{GITHUB_USER}/{REPO_NAME}; "
    "mailto:academic-rss@users.noreply.github.com)"
)
MAX_RETRIES = 3
REQUEST_TIMEOUT = 30
DC_NAMESPACE = "http://purl.org/dc/elements/1.1/"
ATOM_NAMESPACE = "http://www.w3.org/2005/Atom"
DC_CREATOR = f"{{{DC_NAMESPACE}}}creator"


def fetch_works(issn):
    url = (
        f"https://api.crossref.org/journals/{issn}/works"
        f"?filter=type:journal-article&sort=created&order=desc&rows={ITEMS_PER_FEED}"
    )
    # Request 接收 URL 和 headers，返回携带指定 User-Agent 的请求对象，默认使用 GET。
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(MAX_RETRIES + 1):
        try:
            # urlopen 接收请求对象，按 timeout（秒）限制阻塞操作，返回可读取的 HTTP 响应。
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                data = json.load(response)
            return data["message"]["items"]
        except urllib.error.HTTPError as error:
            error.close()
            if not 500 <= error.code <= 599 or attempt == MAX_RETRIES:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == MAX_RETRIES:
                raise
        print(f"Crossref request failed for {issn}. Retrying ({attempt + 1}/{MAX_RETRIES}).")
        time.sleep(2)


def clean_text(value):
    # 块级标签之间留空格，行内标签则保留相邻文字的原有位置。
    value = re.sub(r"</?(?:jats:)?(?:p|br|div|sec|title|li)\b[^>]*>", " ", value, flags=re.IGNORECASE)
    value = re.sub(r"<[^>]+>", "", value)
    return " ".join(html.unescape(value).split())


def publication_date(work):
    for field in ("published-online", "published-print", "issued", "created"):
        date_info = work.get(field) or {}
        date_parts = date_info.get("date-parts") or []
        if date_parts and date_parts[0]:
            parts = date_parts[0]
            year = parts[0]
            month = 1
            day = 1
            if len(parts) > 1:
                month = parts[1]
            if len(parts) > 2:
                day = parts[2]
            try:
                return datetime.datetime(year, month, day, tzinfo=datetime.timezone.utc)
            except (TypeError, ValueError):
                pass

        if field == "created" and date_info.get("date-time"):
            timestamp = date_info["date-time"].replace("Z", "+00:00")
            try:
                date = datetime.datetime.fromisoformat(timestamp)
            except ValueError:
                continue
            if date.tzinfo is None:
                date = date.replace(tzinfo=datetime.timezone.utc)
            return date.astimezone(datetime.timezone.utc)
    return None


def author_names(work):
    names = []
    for author in work.get("author") or []:
        given = author.get("given") or ""
        family = author.get("family") or ""
        name = clean_text(f"{given} {family}")
        if not name:
            name = clean_text(author.get("name") or "")
        if name:
            names.append(name)
    return names


def add_item(channel, work):
    titles = work.get("title") or []
    title = ""
    if titles:
        title = clean_text(titles[0] or "")
    doi = (work.get("DOI") or "").strip()
    if not title and not doi:
        return

    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = title or doi

    if doi:
        link = f"https://doi.org/{doi}"
    else:
        link = (work.get("URL") or "").strip()
    if link:
        ET.SubElement(item, "link").text = link
    if doi:
        ET.SubElement(item, "guid", {"isPermaLink": "true"}).text = link

    date = publication_date(work)
    if date is not None:
        # format_datetime 接收带时区的 UTC 时间，usegmt=True 让 RFC 2822 日期字符串以 GMT 结尾。
        ET.SubElement(item, "pubDate").text = email.utils.format_datetime(date, usegmt=True)

    names = author_names(work)
    for name in names:
        ET.SubElement(item, DC_CREATOR).text = name

    abstract = work.get("abstract") or ""
    abstract = re.sub(
        r"^\s*<jats:title\b[^>]*>\s*Abstract\s*</jats:title\s*>",
        "",
        abstract,
        count=1,
        flags=re.IGNORECASE,
    )
    abstract = html.escape(clean_text(abstract))
    authors = html.escape(", ".join(names))
    display_doi = html.escape(doi)
    ET.SubElement(item, "description").text = (
        f"<p><b>Authors:</b> {authors}</p>"
        f"<p><b>DOI:</b> {display_doi}</p>"
        f"<p>{abstract}</p>"
    )


def build_feed(journal, works):
    ET.register_namespace("dc", DC_NAMESPACE)
    ET.register_namespace("atom", ATOM_NAMESPACE)
    # Element 接收标签名和属性字典，返回 RSS 根元素，version 属性指定 RSS 2.0。
    rss_elem = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss_elem, "channel")
    ET.SubElement(channel, "title").text = journal["title"]
    ET.SubElement(channel, "link").text = journal["homepage"]
    ET.SubElement(channel, "description").text = f"Recent Crossref articles from {journal['title']}."
    # ttl 单位为分钟，1440 分钟（24 小时）提示阅读器无需高频重复拉取。
    ET.SubElement(channel, "ttl").text = "1440"
    raw_url = (
        f"https://raw.githubusercontent.com/{GITHUB_USER}/{REPO_NAME}/{BRANCH}"
        f"/{OUTPUT_DIR}/{journal['slug']}.xml"
    )
    ET.SubElement(
        channel,
        f"{{{ATOM_NAMESPACE}}}link",
        {"href": raw_url, "rel": "self", "type": "application/rss+xml"},
    )
    for work in works:
        add_item(channel, work)

    # ElementTree 只自动声明用到的命名空间，无作者时手动保留 dc 声明。
    if channel.find(f"item/{DC_CREATOR}") is None:
        rss_elem.set("xmlns:dc", DC_NAMESPACE)
    ET.indent(rss_elem, space="  ")

    # tostring 将元素树序列化为 UTF-8 字节，xml_declaration=True 会添加 XML 声明。
    xml_data = ET.tostring(rss_elem, encoding="utf-8", xml_declaration=True)
    _, body = xml_data.split(b"\n", 1)
    return b'<?xml version="1.0" encoding="utf-8"?>\n' + body + b"\n"


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for journal in JOURNALS:
        works = fetch_works(journal["issn"])
        xml_data = build_feed(journal, works)
        path = os.path.join(OUTPUT_DIR, f"{journal['slug']}.xml")
        with open(path, "wb") as feed_file:
            feed_file.write(xml_data)
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
