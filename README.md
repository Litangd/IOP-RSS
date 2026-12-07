# IOP 期刊 RSS 订阅

通过 Crossref 获取四种 IOP 期刊最新登记的 30 篇文章，生成 Zotero 10 可订阅的 RSS 2.0。结合期刊发文节奏（*Metrologia* 与 *IJEM* 为双月刊，*MST* 为月刊，*CQG* 为半月刊且按周滚动上线），GitHub Actions 设为**每周两次（每周一、周四北京时间 08:30）**定时更新，兼顾时效性与低打扰，同时避免触发 GitHub 60 天无活动停用定时任务的限制。脚本只使用 Python 标准库。

## 目录结构

- `generate_iop_rss.py` 获取 Crossref 数据并生成订阅文件。
- `.github/workflows/update_rss.yml` 运行脚本并提交有变化的订阅文件。
- `feeds/` 由工作流生成，存放四个 XML 文件。

## 部署与订阅

1. 在 GitHub 创建空的 **Public** 仓库 `Litangd/IOP-RSS`。公开仓库允许 Zotero 无需登录即可读取 `raw.githubusercontent.com`。
2. 如使用其他账户、仓库名或默认分支，先修改脚本顶部的 `GITHUB_USER`、`REPO_NAME`、`BRANCH`，并对应替换下方订阅地址。
3. 在本目录提交并推送文件。已配置 `origin` 时，确认它指向目标仓库后跳过 `git remote add`。

   ```bash
   git init
   git add .
   git commit -m "Set up IOP RSS feeds"
   git branch -M main
   git remote add origin https://github.com/Litangd/IOP-RSS.git
   git push -u origin main
   ```

4. 首次推送会触发工作流。也可在 GitHub 打开 **Actions** → **Update IOP Crossref RSS Feeds** → **Run workflow**，选择 `main` 并运行。
5. 工作流成功后，在 Zotero 10 左侧栏上方打开 **新建文献库** 菜单，选择 **新建订阅 → 从 URL**，粘贴下列地址。[Zotero 官方订阅说明](https://www.zotero.org/support/feeds)

## RSS 地址

- [Metrologia](https://raw.githubusercontent.com/Litangd/IOP-RSS/main/feeds/metrologia.xml)
- [Measurement Science and Technology (MST)](https://raw.githubusercontent.com/Litangd/IOP-RSS/main/feeds/mst.xml)
- [Classical and Quantum Gravity (CQG)](https://raw.githubusercontent.com/Litangd/IOP-RSS/main/feeds/cqg.xml)
- [International Journal of Extreme Manufacturing (IJEM)](https://raw.githubusercontent.com/Litangd/IOP-RSS/main/feeds/ijem.xml)
