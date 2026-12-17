"""Find candidates on public OSHWHub listings or read a supplied project page."""
import argparse
from html.parser import HTMLParser
import json
import re
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import urlopen

SITE = "https://oshwhub.com/"
NON_PROJECTS = {"activities", "article", "project", "page", "education", "recommend",
                "fantasy", "explore", "market", "user", "search"}


def project_url(raw):
    url = urlsplit(urljoin(SITE, raw))
    parts = url.path.strip("/").split("/")
    if (url.scheme != "https" or url.netloc != "oshwhub.com" or len(parts) != 2
            or parts[0] in NON_PROJECTS or any(not re.fullmatch(r"[\w.%~-]+", p) for p in parts)):
        return None
    return SITE + "/".join(parts)


class VisiblePage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.text = []
        self.links = {}
        self.link = None

    def handle_starttag(self, tag, attrs):
        if tag in {"style", "script", "svg", "noscript"}:
            self.skip += 1
        elif tag == "a" and not self.skip:
            self.link = project_url(dict(attrs).get("href") or "")
            self.start = len(self.text)

    def handle_endtag(self, tag):
        if tag in {"style", "script", "svg", "noscript"}:
            self.skip = max(0, self.skip - 1)
        if tag == "a" and self.link:
            title = " ".join(self.text[self.start:])
            if title:
                self.links.setdefault(self.link, title[:180])
            self.link = None

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.text.append(" ".join(data.split()))


def fetch(url):
    page = VisiblePage()
    with urlopen(url, timeout=10) as response:
        if urlsplit(response.url).netloc != "oshwhub.com":
            raise ValueError("页面跳转至其他站点")
        page.feed(response.read(4_000_000).decode("utf-8", "replace"))
    if not page.text or "访问被拦截" in page.text[0]:
        raise ValueError("页面不可用")
    return page


def discover(words):
    # Local matching keeps the user's search terms off the network.
    links = {}
    errors = []
    for url in (SITE, SITE + "explore"):
        try:
            links.update(fetch(url).links)
        except (OSError, ValueError) as error:
            errors.append(str(error))
    candidates = []
    for url, title in links.items():
        hits = [word for word in words if word.casefold() in title.casefold()]
        if hits:
            candidates.append(dict(title=title, url=url, matched=hits))
    candidates.sort(key=lambda item: len(item["matched"]), reverse=True)
    return {"scope": "仅首页和开源广场公开列表", "candidates": candidates[:8],
            "errors": errors, "search": SITE + "search?wd=" + quote(" ".join(words))}


def detail(raw):
    url = project_url(raw)
    if not url:
        raise ValueError("需要立创开源平台公开工程链接")
    page = fetch(url)
    text = " ".join(page.text)
    if "工程详情" not in text or "工程标签" not in text:
        raise ValueError("未能核实工程详情，请在浏览器打开核对")
    return {"url": url, "account_path": urlsplit(url).path.split("/")[1],
            "excerpt": text.split("工程详情", 1)[1][:2400]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("words", nargs="*")
    parser.add_argument("--project")
    args = parser.parse_args()
    if bool(args.project) == bool(args.words):
        parser.error("输入关键词或 --project 链接")
    try:
        output = detail(args.project) if args.project else discover(args.words)
        print(json.dumps(output, ensure_ascii=False, indent=2))
        if "candidates" in output and not output["candidates"]:
            raise SystemExit(1)
    except (ValueError, OSError) as error:
        parser.exit(2, f"项目页读取失败：{error}\n")
