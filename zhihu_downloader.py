#!/usr/bin/env python3
"""
知乎文章批量下载工具

使用方法:
    python zhihu_downloader.py <知乎用户主页链接> [选项]

示例:
    python zhihu_downloader.py https://www.zhihu.com/people/excited-vibe
    python zhihu_downloader.py https://www.zhihu.com/people/excited-vibe -o ./my_articles
    python zhihu_downloader.py https://www.zhihu.com/people/excited-vibe --images
    python zhihu_downloader.py https://www.zhihu.com/people/excited-vibe --format html
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path

import html2text
import requests
from bs4 import BeautifulSoup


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
REQUEST_DELAY = 1.5  # seconds between requests to avoid rate limiting


def extract_url_token(profile_url: str) -> str:
    """从知乎用户主页链接中提取 url_token。

    支持格式:
        https://www.zhihu.com/people/xxx
        https://zhihu.com/people/xxx
        https://www.zhihu.com/people/xxx/posts
        https://www.zhihu.com/people/xxx/answers
        或者直接传入 url_token
    """
    profile_url = profile_url.strip().rstrip("/")

    pattern = r"(?:https?://)?(?:www\.)?zhihu\.com/people/([^/?#]+)"
    match = re.search(pattern, profile_url)
    if match:
        return match.group(1)

    if re.match(r"^[\w\-]+$", profile_url):
        return profile_url

    raise ValueError(
        f"无法从链接中提取用户标识: {profile_url}\n"
        "请提供正确的知乎用户主页链接，例如: https://www.zhihu.com/people/xxx"
    )


def sanitize_filename(name: str) -> str:
    """将字符串转为安全的文件名。"""
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = re.sub(r"\s+", " ", name).strip()
    if len(name) > 200:
        name = name[:200]
    return name or "untitled"


class ZhihuDownloader:
    def __init__(
        self,
        url_token: str,
        output_dir: str = "./zhihu_articles",
        download_images: bool = False,
        output_format: str = "markdown",
        cookie: str = "",
    ):
        self.url_token = url_token
        self.output_dir = Path(output_dir)
        self.download_images = download_images
        self.output_format = output_format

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

        self.author_name = ""

    def _get(self, url: str, params: dict = None) -> dict:
        """发送 GET 请求并返回 JSON 数据，带有重试逻辑。"""
        for attempt in range(3):
            try:
                resp = self.session.get(url, params=params, timeout=30)
                if resp.status_code == 404:
                    raise ValueError(f"用户不存在或页面未找到: {url}")
                if resp.status_code == 403:
                    raise PermissionError(
                        "请求被拒绝 (403)。知乎可能需要登录才能访问此内容。\n"
                        "请使用 --cookie 参数提供你的知乎登录 Cookie。"
                    )
                if resp.status_code == 429:
                    wait = 10 * (attempt + 1)
                    print(f"  ⏳ 请求频率过快，等待 {wait} 秒后重试...")
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                return resp.json()
            except requests.exceptions.JSONDecodeError:
                if attempt < 2:
                    time.sleep(3)
                    continue
                raise
            except requests.exceptions.ConnectionError:
                if attempt < 2:
                    wait = 3 * (attempt + 1)
                    print(f"  ⏳ 连接失败，等待 {wait} 秒后重试...")
                    time.sleep(wait)
                    continue
                raise
        raise RuntimeError("请求失败，已达最大重试次数")

    def fetch_user_info(self) -> dict:
        """获取用户基本信息。"""
        url = f"{ZHIHU_API_BASE}/members/{self.url_token}"
        params = {"include": "articles_count,description,headline"}
        data = self._get(url, params)
        self.author_name = data.get("name", self.url_token)
        return data

    def fetch_articles_list(self) -> list[dict]:
        """获取用户的所有文章列表。"""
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

            print(f"  已获取 {len(articles)}/{total} 篇文章信息...")

            if is_end or not batch:
                break

            offset += PAGE_SIZE
            time.sleep(REQUEST_DELAY)

        return articles

    def fetch_article_content(self, article_id: int) -> str:
        """获取单篇文章的完整 HTML 内容。"""
        url = f"{ZHIHU_API_BASE}/articles/{article_id}"
        data = self._get(url)
        return data.get("content", "")

    def download_image(self, img_url: str, save_dir: Path) -> str | None:
        """下载单张图片，返回本地路径。"""
        try:
            parsed = urllib.parse.urlparse(img_url)
            ext = Path(parsed.path).suffix or ".jpg"
            filename = sanitize_filename(Path(parsed.path).stem) + ext
            local_path = save_dir / filename

            if local_path.exists():
                return str(local_path.relative_to(self.output_dir.parent))

            resp = self.session.get(img_url, timeout=30, stream=True)
            resp.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in resp.iter_content(8192):
                    f.write(chunk)
            return str(local_path.relative_to(save_dir.parent))
        except Exception as e:
            print(f"    ⚠️  图片下载失败: {img_url} ({e})")
            return None

    def process_images_in_html(self, html_content: str, article_dir: Path) -> str:
        """下载 HTML 中的图片并替换链接为本地路径。"""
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
        """将 HTML 内容转为 Markdown。"""
        return self.h2t.handle(html_content).strip()

    def save_article(self, article: dict, index: int, total: int):
        """保存单篇文章。"""
        article_id = article.get("id")
        title = article.get("title", "无标题")
        created = article.get("created", 0)
        updated = article.get("updated", 0)
        voteup = article.get("voteup_count", 0)
        comment_count = article.get("comment_count", 0)
        url = article.get("url", ZHIHU_ARTICLE_URL.format(article_id=article_id))

        date_str = ""
        if created:
            date_str = time.strftime("%Y-%m-%d", time.localtime(created))

        safe_title = sanitize_filename(title)
        if date_str:
            filename_base = f"{date_str}_{safe_title}"
        else:
            filename_base = safe_title

        print(f"  [{index}/{total}] 正在下载: {title}")

        content_html = article.get("content", "")
        if not content_html:
            try:
                content_html = self.fetch_article_content(article_id)
                time.sleep(REQUEST_DELAY)
            except Exception as e:
                print(f"    ⚠️  获取文章内容失败: {e}")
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

        metadata_html = (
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
                f"{metadata_html}\n{content_html}\n"
                "</body></html>"
            )
            filepath = save_dir / (filename_base + ".html")
        else:  # json
            data = {
                "id": article_id,
                "title": title,
                "author": self.author_name,
                "created": created,
                "updated": updated,
                "voteup_count": voteup,
                "comment_count": comment_count,
                "url": url,
                "content_html": content_html,
            }
            full_content = json.dumps(data, ensure_ascii=False, indent=2)
            filepath = save_dir / (filename_base + ".json")

        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_text(full_content, encoding="utf-8")

    def run(self):
        """执行批量下载。"""
        print("=" * 60)
        print("  知乎文章批量下载工具")
        print("=" * 60)

        # Step 1: fetch user info
        print(f"\n📋 正在获取用户信息: {self.url_token}")
        try:
            user_info = self.fetch_user_info()
        except ValueError:
            print(f"❌ 用户不存在: {self.url_token}")
            return
        except PermissionError as e:
            print(f"❌ {e}")
            return

        name = user_info.get("name", self.url_token)
        headline = user_info.get("headline", "")
        articles_count = user_info.get("articles_count", "未知")

        print(f"   用户名: {name}")
        if headline:
            print(f"   简介: {headline}")
        print(f"   文章数: {articles_count}")

        # Step 2: fetch article list
        print(f"\n📑 正在获取文章列表...")
        articles = self.fetch_articles_list()

        if not articles:
            print("   该用户没有发布任何文章。")
            return

        print(f"   共找到 {len(articles)} 篇文章")

        # Step 3: setup output directory
        author_dir_name = sanitize_filename(name)
        self.output_dir = self.output_dir / author_dir_name
        self.output_dir.mkdir(parents=True, exist_ok=True)
        print(f"\n📁 保存目录: {self.output_dir.resolve()}")

        # Step 4: download articles
        print(f"\n⬇️  开始下载文章...\n")
        success_count = 0
        fail_count = 0

        for i, article in enumerate(articles, 1):
            try:
                self.save_article(article, i, len(articles))
                success_count += 1
            except Exception as e:
                print(f"    ❌ 下载失败: {article.get('title', '未知')} - {e}")
                fail_count += 1

            if i < len(articles):
                time.sleep(REQUEST_DELAY)

        # Step 5: save index
        self._save_index(articles)

        # Summary
        print(f"\n{'=' * 60}")
        print(f"  下载完成!")
        print(f"  成功: {success_count} 篇")
        if fail_count:
            print(f"  失败: {fail_count} 篇")
        print(f"  保存位置: {self.output_dir.resolve()}")
        print(f"{'=' * 60}")

    def _save_index(self, articles: list[dict]):
        """保存文章索引文件。"""
        lines = [f"# {self.author_name} 的知乎文章\n\n"]
        lines.append(f"共 {len(articles)} 篇文章\n\n")
        lines.append("| # | 日期 | 标题 | 赞同 | 评论 |\n")
        lines.append("|---|------|------|------|------|\n")

        for i, a in enumerate(articles, 1):
            title = a.get("title", "无标题")
            created = a.get("created", 0)
            date_str = time.strftime("%Y-%m-%d", time.localtime(created)) if created else "未知"
            voteup = a.get("voteup_count", 0)
            comments = a.get("comment_count", 0)
            url = a.get("url", "")
            lines.append(f"| {i} | {date_str} | [{title}]({url}) | {voteup} | {comments} |\n")

        index_path = self.output_dir / "INDEX.md"
        index_path.write_text("".join(lines), encoding="utf-8")
        print(f"\n📄 文章索引已保存至: {index_path}")


def main():
    parser = argparse.ArgumentParser(
        description="知乎文章批量下载工具 - 下载指定用户的所有知乎文章",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例:\n"
            "  python zhihu_downloader.py https://www.zhihu.com/people/excited-vibe\n"
            "  python zhihu_downloader.py https://www.zhihu.com/people/excited-vibe -o ./output\n"
            "  python zhihu_downloader.py https://www.zhihu.com/people/excited-vibe --images\n"
            "  python zhihu_downloader.py https://www.zhihu.com/people/excited-vibe --format html\n"
            "  python zhihu_downloader.py https://www.zhihu.com/people/excited-vibe --cookie 'your_cookie_here'\n"
        ),
    )
    parser.add_argument(
        "url",
        help="知乎用户主页链接，例如: https://www.zhihu.com/people/excited-vibe",
    )
    parser.add_argument(
        "-o", "--output",
        default="./zhihu_articles",
        help="输出目录 (默认: ./zhihu_articles)",
    )
    parser.add_argument(
        "--format",
        choices=["markdown", "html", "json"],
        default="markdown",
        help="输出格式 (默认: markdown)",
    )
    parser.add_argument(
        "--images",
        action="store_true",
        help="同时下载文章中的图片到本地",
    )
    parser.add_argument(
        "--cookie",
        default="",
        help="知乎登录后的 Cookie (可选，某些内容可能需要登录才能访问)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.5,
        help="请求间隔时间，单位为秒 (默认: 1.5)",
    )

    args = parser.parse_args()

    try:
        url_token = extract_url_token(args.url)
    except ValueError as e:
        print(f"❌ {e}")
        sys.exit(1)

    global REQUEST_DELAY
    REQUEST_DELAY = args.delay

    downloader = ZhihuDownloader(
        url_token=url_token,
        output_dir=args.output,
        download_images=args.images,
        output_format=args.format,
        cookie=args.cookie,
    )
    downloader.run()


if __name__ == "__main__":
    main()
