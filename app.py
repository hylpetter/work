#!/usr/bin/env python3
"""
知乎文章批量下载工具 - Web 版

启动方式:
    python3 app.py

然后打开浏览器访问 http://localhost:5000
"""

import io
import json
import os
import queue
import re
import shutil
import tempfile
import threading
import time
import urllib.parse
import uuid
import zipfile
from pathlib import Path

import html2text
import requests
from bs4 import BeautifulSoup
from flask import (
    Flask,
    Response,
    jsonify,
    render_template,
    request,
    send_file,
)

app = Flask(__name__)

ZHIHU_API_BASE = "https://www.zhihu.com/api/v4"
ZHIHU_ARTICLE_URL = "https://zhuanlan.zhihu.com/p/{article_id}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.zhihu.com/",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Origin": "https://www.zhihu.com",
    "DNT": "1",
    "x-requested-with": "fetch",
}

PAGE_SIZE = 20
REQUEST_DELAY = 1.5

tasks: dict[str, dict] = {}

DOWNLOAD_DIR = Path(tempfile.gettempdir()) / "zhihu_downloads"
DOWNLOAD_DIR.mkdir(exist_ok=True)


def sanitize_filename(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = re.sub(r"\s+", " ", name).strip()
    if len(name) > 200:
        name = name[:200]
    return name or "untitled"


def extract_url_token(profile_url: str) -> str:
    profile_url = profile_url.strip().rstrip("/")
    pattern = r"(?:https?://)?(?:www\.)?zhihu\.com/people/([^/?#]+)"
    match = re.search(pattern, profile_url)
    if match:
        return match.group(1)
    if re.match(r"^[\w\-]+$", profile_url):
        return profile_url
    raise ValueError(f"无法从链接中提取用户标识: {profile_url}")


class WebZhihuDownloader:
    """Downloader that pushes progress events to a queue for SSE streaming."""

    def __init__(self, url_token: str, task_id: str, output_format: str = "markdown",
                 download_images: bool = False, cookie: str = ""):
        self.url_token = url_token
        self.task_id = task_id
        self.output_format = output_format
        self.download_images = download_images
        self.author_name = ""
        self.output_dir = DOWNLOAD_DIR / task_id

        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        if cookie:
            self.session.headers["Cookie"] = cookie

        self.h2t = html2text.HTML2Text()
        self.h2t.ignore_links = False
        self.h2t.ignore_images = False
        self.h2t.body_width = 0
        self.h2t.unicode_snob = True
        self.h2t.images_to_alt = False
        self.h2t.default_image_alt = "image"

        self.event_queue: queue.Queue = queue.Queue()
        self.articles_data: list[dict] = []

    def emit(self, event_type: str, data: dict):
        self.event_queue.put({"event": event_type, "data": data})

    def _get(self, url: str, params: dict = None) -> dict:
        for attempt in range(3):
            try:
                resp = self.session.get(url, params=params, timeout=30)
                if resp.status_code == 404:
                    raise ValueError("用户不存在或页面未找到")
                if resp.status_code == 403:
                    raise PermissionError(
                        "请求被拒绝 (403)。知乎可能需要登录才能访问。请在「Cookie」字段中填写你的知乎 Cookie。"
                    )
                if resp.status_code == 429:
                    wait = 10 * (attempt + 1)
                    self.emit("log", {"message": f"请求频率过快，等待 {wait} 秒后重试..."})
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                return resp.json()
            except (requests.exceptions.JSONDecodeError, requests.exceptions.ConnectionError):
                if attempt < 2:
                    time.sleep(3 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("请求失败，已达最大重试次数")

    def fetch_user_info(self) -> dict:
        url = f"{ZHIHU_API_BASE}/members/{self.url_token}"
        params = {"include": "articles_count,description,headline,avatar_url"}
        data = self._get(url, params)
        self.author_name = data.get("name", self.url_token)
        return data

    def fetch_articles_list(self) -> list[dict]:
        articles = []
        offset = 0
        url = f"{ZHIHU_API_BASE}/members/{self.url_token}/articles"
        while True:
            params = {
                "include": "data[*].comment_count,voteup_count,created,updated,"
                           "content,excerpt,title,id,image_url",
                "limit": PAGE_SIZE,
                "offset": offset,
                "sort_by": "created",
            }
            data = self._get(url, params)
            batch = data.get("data", [])
            articles.extend(batch)
            paging = data.get("paging", {})
            is_end = paging.get("is_end", True)
            total = paging.get("totals", len(articles))
            self.emit("progress", {
                "phase": "fetch_list",
                "current": len(articles),
                "total": total,
                "message": f"正在获取文章列表... {len(articles)}/{total}",
            })
            if is_end or not batch:
                break
            offset += PAGE_SIZE
            time.sleep(REQUEST_DELAY)
        return articles

    def fetch_article_content(self, article_id: int) -> str:
        url = f"{ZHIHU_API_BASE}/articles/{article_id}"
        data = self._get(url)
        return data.get("content", "")

    def download_image(self, img_url: str, save_dir: Path) -> str | None:
        try:
            parsed = urllib.parse.urlparse(img_url)
            ext = Path(parsed.path).suffix or ".jpg"
            filename = sanitize_filename(Path(parsed.path).stem) + ext
            local_path = save_dir / filename
            if local_path.exists():
                return f"images/{filename}"
            resp = self.session.get(img_url, timeout=30, stream=True)
            resp.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in resp.iter_content(8192):
                    f.write(chunk)
            return f"images/{filename}"
        except Exception:
            return None

    def process_images_in_html(self, html_content: str, article_dir: Path) -> str:
        img_dir = article_dir / "images"
        img_dir.mkdir(parents=True, exist_ok=True)
        soup = BeautifulSoup(html_content, "html.parser")
        for img_tag in soup.find_all("img"):
            src = img_tag.get("data-original") or img_tag.get("data-actualsrc") or img_tag.get("src")
            if not src:
                continue
            if src.startswith("//"):
                src = "https:" + src
            if not src.startswith("http"):
                continue
            local = self.download_image(src, img_dir)
            if local:
                img_tag["src"] = local
        return str(soup)

    def html_to_markdown(self, html_content: str) -> str:
        return self.h2t.handle(html_content).strip()

    def save_article(self, article: dict, index: int, total: int):
        article_id = article.get("id")
        title = article.get("title", "无标题")
        created = article.get("created", 0)
        updated = article.get("updated", 0)
        voteup = article.get("voteup_count", 0)
        comment_count = article.get("comment_count", 0)
        url = article.get("url", ZHIHU_ARTICLE_URL.format(article_id=article_id))

        date_str = time.strftime("%Y-%m-%d", time.localtime(created)) if created else ""
        safe_title = sanitize_filename(title)
        filename_base = f"{date_str}_{safe_title}" if date_str else safe_title

        self.emit("progress", {
            "phase": "download",
            "current": index,
            "total": total,
            "message": f"正在下载 [{index}/{total}]: {title}",
            "title": title,
        })

        content_html = article.get("content", "")
        if not content_html:
            try:
                content_html = self.fetch_article_content(article_id)
                time.sleep(REQUEST_DELAY)
            except Exception:
                content_html = article.get("excerpt", "（内容获取失败）")

        if self.download_images and content_html:
            article_dir = self.output_dir / filename_base
            article_dir.mkdir(parents=True, exist_ok=True)
            content_html = self.process_images_in_html(content_html, article_dir)
            save_dir = article_dir
        else:
            save_dir = self.output_dir

        metadata_md = (
            f"# {title}\n\n"
            f"> 作者: {self.author_name}  \n"
            f"> 发布日期: {date_str or '未知'}  \n"
            f"> 赞同数: {voteup} | 评论数: {comment_count}  \n"
            f"> 原文链接: {url}\n\n---\n\n"
        )

        metadata_html_str = (
            f"<h1>{title}</h1>\n"
            f"<p>作者: {self.author_name} | "
            f"发布日期: {date_str or '未知'} | "
            f"赞同数: {voteup} | 评论数: {comment_count}<br>"
            f'原文链接: <a href="{url}">{url}</a></p>\n<hr>\n'
        )

        if self.output_format == "markdown":
            content_md = self.html_to_markdown(content_html)
            full_content = metadata_md + content_md
            filepath = save_dir / (filename_base + ".md")
        elif self.output_format == "html":
            full_content = (
                "<!DOCTYPE html>\n<html><head>"
                f'<meta charset="utf-8"><title>{title}</title>'
                "<style>body{max-width:800px;margin:40px auto;padding:0 20px;"
                "font-family:sans-serif;line-height:1.8;color:#333}"
                "img{max-width:100%;height:auto}"
                "blockquote{border-left:4px solid #ddd;margin:0;padding:0 16px;color:#666}"
                "</style></head><body>\n"
                f"{metadata_html_str}\n{content_html}\n"
                "</body></html>"
            )
            filepath = save_dir / (filename_base + ".html")
        else:
            data = {
                "id": article_id, "title": title, "author": self.author_name,
                "created": created, "updated": updated,
                "voteup_count": voteup, "comment_count": comment_count,
                "url": url, "content_html": content_html,
            }
            full_content = json.dumps(data, ensure_ascii=False, indent=2)
            filepath = save_dir / (filename_base + ".json")

        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_text(full_content, encoding="utf-8")

        self.articles_data.append({
            "title": title,
            "date": date_str,
            "voteup": voteup,
            "comments": comment_count,
            "url": url,
        })

    def run(self):
        try:
            self.emit("status", {"status": "running", "message": "正在获取用户信息..."})

            try:
                user_info = self.fetch_user_info()
            except ValueError:
                self.emit("error", {"message": f"用户不存在: {self.url_token}"})
                return
            except PermissionError as e:
                self.emit("error", {"message": str(e)})
                return

            name = user_info.get("name", self.url_token)
            headline = user_info.get("headline", "")
            articles_count = user_info.get("articles_count", 0)
            avatar = user_info.get("avatar_url", "")

            self.emit("user_info", {
                "name": name,
                "headline": headline,
                "articles_count": articles_count,
                "avatar": avatar,
            })

            if articles_count == 0:
                self.emit("error", {"message": "该用户没有发布任何文章。"})
                return

            self.emit("status", {"status": "running", "message": "正在获取文章列表..."})
            articles = self.fetch_articles_list()

            if not articles:
                self.emit("error", {"message": "未获取到任何文章。"})
                return

            self.output_dir.mkdir(parents=True, exist_ok=True)

            success = 0
            fail = 0
            for i, article in enumerate(articles, 1):
                try:
                    self.save_article(article, i, len(articles))
                    success += 1
                except Exception as e:
                    self.emit("log", {"message": f"下载失败: {article.get('title', '?')} - {e}"})
                    fail += 1
                if i < len(articles):
                    time.sleep(REQUEST_DELAY)

            zip_path = DOWNLOAD_DIR / f"{self.task_id}.zip"
            self.emit("status", {"status": "running", "message": "正在打包文件..."})
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for file in self.output_dir.rglob("*"):
                    if file.is_file():
                        arcname = f"{sanitize_filename(name)}/{file.relative_to(self.output_dir)}"
                        zf.write(file, arcname)

            self.emit("complete", {
                "message": f"下载完成！成功 {success} 篇" + (f"，失败 {fail} 篇" if fail else ""),
                "success": success,
                "fail": fail,
                "total": len(articles),
                "task_id": self.task_id,
                "articles": self.articles_data,
            })

        except Exception as e:
            self.emit("error", {"message": f"发生错误: {str(e)}"})
        finally:
            self.emit("done", {})
            if self.output_dir.exists():
                shutil.rmtree(self.output_dir, ignore_errors=True)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/start", methods=["POST"])
def start_download():
    data = request.get_json()
    url = data.get("url", "").strip()
    output_format = data.get("format", "markdown")
    download_images = data.get("images", False)
    cookie = data.get("cookie", "")

    if not url:
        return jsonify({"error": "请输入知乎用户主页链接"}), 400

    try:
        url_token = extract_url_token(url)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    task_id = str(uuid.uuid4())[:8]
    downloader = WebZhihuDownloader(
        url_token=url_token,
        task_id=task_id,
        output_format=output_format,
        download_images=download_images,
        cookie=cookie,
    )
    tasks[task_id] = {
        "downloader": downloader,
        "thread": None,
    }

    thread = threading.Thread(target=downloader.run, daemon=True)
    tasks[task_id]["thread"] = thread
    thread.start()

    return jsonify({"task_id": task_id})


@app.route("/api/events/<task_id>")
def stream_events(task_id):
    if task_id not in tasks:
        return jsonify({"error": "任务不存在"}), 404

    downloader = tasks[task_id]["downloader"]

    def generate():
        while True:
            try:
                event = downloader.event_queue.get(timeout=60)
                yield f"event: {event['event']}\ndata: {json.dumps(event['data'], ensure_ascii=False)}\n\n"
                if event["event"] == "done":
                    break
            except queue.Empty:
                yield f"event: ping\ndata: {{}}\n\n"

    return Response(generate(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.route("/api/download/<task_id>")
def download_zip(task_id):
    zip_path = DOWNLOAD_DIR / f"{task_id}.zip"
    if not zip_path.exists():
        return jsonify({"error": "文件不存在或已过期"}), 404
    return send_file(zip_path, as_attachment=True, download_name="zhihu_articles.zip")


@app.route("/api/cleanup/<task_id>", methods=["POST"])
def cleanup(task_id):
    zip_path = DOWNLOAD_DIR / f"{task_id}.zip"
    if zip_path.exists():
        zip_path.unlink()
    tasks.pop(task_id, None)
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
