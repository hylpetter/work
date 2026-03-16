#!/usr/bin/env python3
"""知乎文章批量下载工具 - 单元测试"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from zhihu_downloader import (
    ZhihuDownloader,
    extract_url_token,
    sanitize_filename,
)


class TestExtractUrlToken(unittest.TestCase):
    def test_standard_url(self):
        self.assertEqual(
            extract_url_token("https://www.zhihu.com/people/excited-vibe"),
            "excited-vibe",
        )

    def test_url_without_www(self):
        self.assertEqual(
            extract_url_token("https://zhihu.com/people/test-user"),
            "test-user",
        )

    def test_url_with_subpath(self):
        self.assertEqual(
            extract_url_token("https://www.zhihu.com/people/test-user/posts"),
            "test-user",
        )

    def test_url_with_trailing_slash(self):
        self.assertEqual(
            extract_url_token("https://www.zhihu.com/people/test-user/"),
            "test-user",
        )

    def test_bare_token(self):
        self.assertEqual(extract_url_token("my-token"), "my-token")

    def test_http_url(self):
        self.assertEqual(
            extract_url_token("http://www.zhihu.com/people/abc123"),
            "abc123",
        )

    def test_invalid_url_raises(self):
        with self.assertRaises(ValueError):
            extract_url_token("https://www.google.com/search?q=test")

    def test_url_with_query_params(self):
        self.assertEqual(
            extract_url_token("https://www.zhihu.com/people/test-user?tab=articles"),
            "test-user",
        )


class TestSanitizeFilename(unittest.TestCase):
    def test_normal_name(self):
        self.assertEqual(sanitize_filename("hello world"), "hello world")

    def test_special_chars(self):
        self.assertEqual(sanitize_filename('he<>:"/\\|?*llo'), "he_________llo")

    def test_long_name(self):
        long_name = "a" * 300
        result = sanitize_filename(long_name)
        self.assertLessEqual(len(result), 200)

    def test_empty_string(self):
        self.assertEqual(sanitize_filename(""), "untitled")

    def test_whitespace_collapse(self):
        self.assertEqual(sanitize_filename("hello    world"), "hello world")


class TestZhihuDownloader(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.downloader = ZhihuDownloader(
            url_token="test-user",
            output_dir=self.tmpdir,
            output_format="markdown",
        )
        self.downloader.author_name = "测试用户"

    def test_html_to_markdown(self):
        html = "<h1>标题</h1><p>这是一段测试文本。</p>"
        md = self.downloader.html_to_markdown(html)
        self.assertIn("标题", md)
        self.assertIn("测试文本", md)

    def test_save_article_markdown(self):
        self.downloader.output_dir = Path(self.tmpdir)
        article = {
            "id": 12345,
            "title": "测试文章",
            "created": 1700000000,
            "updated": 1700000000,
            "voteup_count": 42,
            "comment_count": 5,
            "content": "<p>这是文章内容</p>",
            "url": "https://zhuanlan.zhihu.com/p/12345",
        }
        self.downloader.save_article(article, 1, 1)

        md_files = list(Path(self.tmpdir).glob("*.md"))
        self.assertTrue(len(md_files) > 0, "Should have created a markdown file")

        content = md_files[0].read_text(encoding="utf-8")
        self.assertIn("测试文章", content)
        self.assertIn("文章内容", content)

    def test_save_article_html(self):
        self.downloader.output_format = "html"
        self.downloader.output_dir = Path(self.tmpdir)
        article = {
            "id": 12345,
            "title": "HTML测试",
            "created": 1700000000,
            "updated": 1700000000,
            "voteup_count": 10,
            "comment_count": 2,
            "content": "<p>HTML内容</p>",
            "url": "https://zhuanlan.zhihu.com/p/12345",
        }
        self.downloader.save_article(article, 1, 1)

        html_files = list(Path(self.tmpdir).glob("*.html"))
        self.assertTrue(len(html_files) > 0)
        content = html_files[0].read_text(encoding="utf-8")
        self.assertIn("HTML测试", content)
        self.assertIn("HTML内容", content)

    def test_save_article_json(self):
        self.downloader.output_format = "json"
        self.downloader.output_dir = Path(self.tmpdir)
        article = {
            "id": 12345,
            "title": "JSON测试",
            "created": 1700000000,
            "updated": 1700000000,
            "voteup_count": 10,
            "comment_count": 2,
            "content": "<p>JSON内容</p>",
            "url": "https://zhuanlan.zhihu.com/p/12345",
        }
        self.downloader.save_article(article, 1, 1)

        json_files = list(Path(self.tmpdir).glob("*.json"))
        self.assertTrue(len(json_files) > 0)
        data = json.loads(json_files[0].read_text(encoding="utf-8"))
        self.assertEqual(data["title"], "JSON测试")
        self.assertEqual(data["id"], 12345)

    @patch.object(ZhihuDownloader, "_get")
    def test_fetch_user_info(self, mock_get):
        mock_get.return_value = {
            "name": "测试用户",
            "headline": "一句话介绍",
            "articles_count": 10,
        }
        info = self.downloader.fetch_user_info()
        self.assertEqual(info["name"], "测试用户")
        self.assertEqual(self.downloader.author_name, "测试用户")

    @patch.object(ZhihuDownloader, "_get")
    def test_fetch_articles_list_single_page(self, mock_get):
        mock_get.return_value = {
            "data": [
                {"id": 1, "title": "文章1"},
                {"id": 2, "title": "文章2"},
            ],
            "paging": {"is_end": True, "totals": 2},
        }
        articles = self.downloader.fetch_articles_list()
        self.assertEqual(len(articles), 2)

    @patch.object(ZhihuDownloader, "_get")
    def test_fetch_articles_list_multi_page(self, mock_get):
        page1_data = [{"id": i, "title": f"文章{i}"} for i in range(20)]
        page2_data = [{"id": i, "title": f"文章{i}"} for i in range(20, 25)]
        mock_get.side_effect = [
            {"data": page1_data, "paging": {"is_end": False, "totals": 25}},
            {"data": page2_data, "paging": {"is_end": True, "totals": 25}},
        ]
        articles = self.downloader.fetch_articles_list()
        self.assertEqual(len(articles), 25)

    def test_save_index(self):
        self.downloader.output_dir = Path(self.tmpdir)
        articles = [
            {
                "id": 1,
                "title": "第一篇",
                "created": 1700000000,
                "voteup_count": 10,
                "comment_count": 2,
                "url": "https://zhuanlan.zhihu.com/p/1",
            },
            {
                "id": 2,
                "title": "第二篇",
                "created": 1700100000,
                "voteup_count": 20,
                "comment_count": 5,
                "url": "https://zhuanlan.zhihu.com/p/2",
            },
        ]
        self.downloader._save_index(articles)
        index_path = Path(self.tmpdir) / "INDEX.md"
        self.assertTrue(index_path.exists())
        content = index_path.read_text(encoding="utf-8")
        self.assertIn("第一篇", content)
        self.assertIn("第二篇", content)


if __name__ == "__main__":
    unittest.main()
