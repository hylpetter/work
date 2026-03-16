# 知乎文章批量下载工具

粘贴知乎博主的主页链接，一键下载他所有的文章。提供网页界面，打开浏览器就能用。

---

## 快速上手（3 步搞定）

### 第一步：下载本工具

点击本页面绿色的 **Code** 按钮，选择 **Download ZIP**，下载后解压到任意文件夹。

> 如果你熟悉 Git，也可以用 `git clone` 克隆仓库。

### 第二步：安装 Python（如果还没装的话）

去 [python.org/downloads](https://www.python.org/downloads/) 下载安装 Python。

**安装时一定要勾选 `Add Python to PATH`**（非常重要！）

> 如果你已经装了 Python，跳过这步。

### 第三步：双击启动

| 你的电脑系统 | 双击哪个文件 |
|---|---|
| **Windows** | 双击 `start.bat` |
| **Mac / Linux** | 双击 `start.sh`（或在终端运行 `./start.sh`） |

脚本会自动帮你安装依赖、启动服务，并自动打开浏览器。

打开后你会看到一个网页，在里面：
1. 粘贴知乎博主的主页链接（例如 `https://www.zhihu.com/people/xxx`）
2. 点击「开始下载」
3. 等下载完，点「下载 ZIP 压缩包」保存到电脑

**就这么简单，不需要输入任何命令。**

---

## 常见问题

### 提示"没有找到 Python"？

去 [python.org/downloads](https://www.python.org/downloads/) 安装 Python，安装时**一定要勾选 `Add Python to PATH`**。

### 提示"403 需要登录"？

说明知乎限制了访问。点页面上的「怎么获取 Cookie？」按钮，跟着 6 步图文指引操作即可（30 秒搞定）。

### 下载速度慢？

为了避免被知乎封禁，工具会在每篇文章之间等待 1.5 秒。这是正常的，请耐心等待。

### 安装依赖时报错？

可能是网络问题。脚本会自动切换到国内清华镜像重试。如果还是失败，手动运行：

```
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

---

## 功能特性

- **网页界面** - 打开浏览器就能用，不需要任何技术基础
- **实时进度** - 下载过程实时显示进度
- **一键打包** - 下载完成后打包为 ZIP，一键保存
- **多种格式** - 支持 Markdown、HTML、JSON 三种格式
- **图片下载** - 可选下载文章中的图片到本地
- **Cookie 指引** - 遇到 403 时提供详细的 Cookie 获取教程

## 命令行用法（进阶）

如果你熟悉命令行，也可以直接用命令行版本：

```bash
# 安装依赖
pip install -r requirements.txt

# 启动网页版
python3 app.py

# 或者用命令行直接下载
python3 zhihu_downloader.py https://www.zhihu.com/people/xxx
python3 zhihu_downloader.py https://www.zhihu.com/people/xxx --format html --images
python3 zhihu_downloader.py https://www.zhihu.com/people/xxx --cookie 'your_cookie'
```

## 运行测试

```bash
python3 -m pytest test_zhihu_downloader.py -v
```
