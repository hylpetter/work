# 知乎文章批量下载工具

一个用于批量下载知乎用户所有文章的工具。支持 **网页版** 和 **命令行** 两种使用方式。

只需粘贴知乎博主的主页链接，即可一键下载其全部文章。

## 功能特性

- **网页界面**: 打开浏览器就能用，无需任何技术基础
- **实时进度**: 下载过程实时显示进度和日志
- **一键打包**: 下载完成后自动打包为 ZIP，一键下载到本地
- **多种格式**: 支持 Markdown、HTML、JSON 三种输出格式
- **图片下载**: 可选下载文章中的所有图片到本地
- **文章索引**: 自动生成文章列表，一目了然

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动网页版（推荐）

```bash
python3 app.py
```

然后打开浏览器访问 **http://localhost:5000**

使用步骤：
1. 粘贴知乎用户的主页链接（例如 `https://www.zhihu.com/people/xxx`）
2. 选择输出格式（Markdown / HTML / JSON）
3. 点击「开始下载」
4. 等待下载完成，点击「下载 ZIP 压缩包」保存到本地

### 3. 命令行版

如果你更喜欢命令行，也可以直接运行：

```bash
python3 zhihu_downloader.py https://www.zhihu.com/people/xxx
```

更多命令行选项：

```bash
python3 zhihu_downloader.py https://www.zhihu.com/people/xxx -o ./output
python3 zhihu_downloader.py https://www.zhihu.com/people/xxx --format html --images
python3 zhihu_downloader.py https://www.zhihu.com/people/xxx --cookie 'your_cookie'
```

| 参数 | 说明 |
|------|------|
| `-o, --output` | 输出目录（默认: `./zhihu_articles`） |
| `--format` | 输出格式: `markdown` / `html` / `json` |
| `--images` | 同时下载文章中的图片 |
| `--cookie` | 知乎登录 Cookie |
| `--delay` | 请求间隔秒数（默认: 1.5） |

## 获取 Cookie（遇到 403 时使用）

如果提示需要登录才能访问：

1. 在浏览器中登录知乎
2. 按 **F12** 打开开发者工具
3. 切换到 **Network**（网络）标签
4. 刷新页面，点击任意一个请求
5. 在请求头中找到 `Cookie` 字段，复制其值
6. 粘贴到网页的「Cookie」输入框，或通过 `--cookie` 参数传入

## 输出结构

```
zhihu_articles/
└── 用户名/
    ├── INDEX.md                        # 文章索引
    ├── 2024-01-15_文章标题1.md         # 文章内容
    ├── 2024-01-10_文章标题2.md
    └── ...
```

## 注意事项

- 请合理使用，避免过于频繁的请求
- 下载的内容仅供个人学习使用，请尊重原作者版权
- 知乎可能随时更新其 API，如果工具失效请提交 issue

## 运行测试

```bash
python3 -m pytest test_zhihu_downloader.py -v
```
