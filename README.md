# 知乎文章批量下载工具

一个用于批量下载知乎用户所有文章的命令行工具。只需提供知乎博主的主页链接，即可自动下载其全部文章。

## 功能特性

- **批量下载**: 自动获取并下载指定用户的所有知乎文章
- **多种输出格式**: 支持 Markdown、HTML、JSON 三种格式
- **图片下载**: 可选下载文章中的所有图片到本地
- **文章索引**: 自动生成文章索引文件（INDEX.md），包含标题、日期、赞同数等信息
- **断点友好**: 已下载的图片不会重复下载
- **速率控制**: 内置请求延迟，避免触发知乎反爬机制

## 安装

```bash
pip install -r requirements.txt
```

依赖包：
- `requests` - HTTP 请求
- `beautifulsoup4` - HTML 解析
- `html2text` - HTML 转 Markdown

## 使用方法

### 基本用法

```bash
python3 zhihu_downloader.py <知乎用户主页链接>
```

### 完整参数

```
python3 zhihu_downloader.py <url> [选项]

位置参数:
  url                   知乎用户主页链接

可选参数:
  -h, --help            显示帮助信息
  -o, --output DIR      输出目录 (默认: ./zhihu_articles)
  --format FORMAT       输出格式: markdown/html/json (默认: markdown)
  --images              同时下载文章中的图片到本地
  --cookie COOKIE       知乎登录 Cookie (某些内容需要登录)
  --delay SECONDS       请求间隔秒数 (默认: 1.5)
```

### 使用示例

下载某用户的所有文章为 Markdown：

```bash
python3 zhihu_downloader.py https://www.zhihu.com/people/excited-vibe
```

指定输出目录：

```bash
python3 zhihu_downloader.py https://www.zhihu.com/people/excited-vibe -o ./my_articles
```

下载为 HTML 格式并包含图片：

```bash
python3 zhihu_downloader.py https://www.zhihu.com/people/excited-vibe --format html --images
```

使用 Cookie 访问需要登录的内容：

```bash
python3 zhihu_downloader.py https://www.zhihu.com/people/excited-vibe --cookie 'your_cookie_string'
```

导出为 JSON 格式（方便程序化处理）：

```bash
python3 zhihu_downloader.py https://www.zhihu.com/people/excited-vibe --format json
```

## 输出结构

```
zhihu_articles/
└── 用户名/
    ├── INDEX.md                           # 文章索引
    ├── 2024-01-15_文章标题1.md            # 文章内容
    ├── 2024-01-10_文章标题2.md
    └── ...
```

如果启用了 `--images`，每篇文章会有单独的文件夹存放图片：

```
zhihu_articles/
└── 用户名/
    ├── INDEX.md
    ├── 2024-01-15_文章标题1/
    │   ├── 2024-01-15_文章标题1.md
    │   └── images/
    │       ├── image1.jpg
    │       └── image2.png
    └── ...
```

## 获取 Cookie

如果遇到 403 错误或需要下载仅登录可见的内容，可以提供知乎 Cookie：

1. 在浏览器中登录知乎
2. 按 F12 打开开发者工具
3. 切换到 Network (网络) 标签
4. 刷新页面，找到任意一个请求
5. 在请求头中找到 `Cookie` 字段，复制其值
6. 使用 `--cookie` 参数传入

## 注意事项

- 请合理使用，避免过于频繁的请求
- 下载的内容仅供个人学习使用，请尊重原作者的版权
- 知乎可能随时更新其 API，如果工具失效请提交 issue

## 运行测试

```bash
python3 -m pytest test_zhihu_downloader.py -v
```
