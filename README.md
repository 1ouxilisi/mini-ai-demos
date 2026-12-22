# Demo Portfolio — 三个可运行的 AI 作品

三个独立的小产品，用来当 Upwork / Contra / Arc 的作品集。共同点：**零依赖、双击就跑、不需要任何 API Key**。
目的不是"功能多"，而是让客户在两分钟内看见你的判断力：引用可追溯、动作要审批、分类可解释。

---

## 快速开始

```powershell
# 三个一起启动（会自动打开浏览器）
.\start-all.ps1

# 或者单独跑某一个
cd rag-demo;    python app.py     # http://127.0.0.1:8101
cd agent-demo;  python app.py     # http://127.0.0.1:8102
cd inbox-demo;  python app.py     # http://127.0.0.1:8103
```

只需要 Python 3.8+，不装任何第三方包。所有服务只监听 127.0.0.1，不对外暴露。

---

## 1. rag-demo — 带引用的检索问答

**它回答的问题**：客户凭什么相信你的 RAG 不是"检索到一段就编一段"？

- BM25 检索 + 段落感知分块（700 字上限、段落重叠），每一步都能解释
- 每条答案后面跟 `[n]`，右侧列出对应原文与相似度分数
- 命中不到就直说"语料没覆盖"，不会硬编一个答案
- 默认离线（抽取式）；设置下面三个变量后自动切换成生成式，提示词里强制要求带 `[n]` 引用

```powershell
$env:LLM_BASE="https://api.openai.com/v1"; $env:LLM_API_KEY="sk-..."; $env:LLM_MODEL="gpt-4o-mini"
```

**录屏脚本**：点第一个示例问题 → 答案和四条来源出现 → 滚到来源区，指出高亮词 → 再问一个语料里没有的问题，展示它拒绝作答。

---

## 2. agent-demo — 研究 → 起草 → 人工审批 → 排期

**它回答的问题**：客户最怕 agent "自己乱发邮件"，你怎么处理？

- 三步工具调用：检索本地笔记 → 抽取结论（每条标注来源文件）→ 起草邮件
- 到"发信"这一步**必须停下等人点 Approve**，不点就不产生任何外部动作
- 批准后才写 `outbox/*.md`（邮件）和 `*.ics`（日程），并追加一行运行日志
- 点 Reject，会明确记录"什么都没发、什么都没排"

**录屏脚本**：点 Run workflow → 左边三条步骤逐个亮起 → 右边出现草稿和"等待人工审批" → 停两秒 → 点 Approve → Artifacts 出现文件名，打开 `outbox` 文件夹给他们看。

---

## 3. inbox-demo — 销售收件箱分拣与起草

**它回答的问题**：这类活最容易做成"看起来很忙但没用"，你怎么保证优先处理真正要命的邮件？

- 六封真实语感的邮件，按规则分四类：lead / complaint / billing / question / noise
- 优先级独立于分类计算：投诉永远是 high，带预算和规模的询价才是 high
- 每类有不同的话术模板，投诉那封是"先认错、给时限、给升级路径"，不是套话
- 一键导出：草稿合集 + 当日 digest（按类别计数 + 今日必须由人处理的清单）

**录屏脚本**：点 Scan inbox → 说明"6 封里 3 封需要今天处理" → 点开投诉那封 → 展示草稿 → 点导出 → 打开 `outbox/digest.md`。

---

## 一句必须写进作品集说明的话

> All data in these demos is synthetic, written to exercise the pipeline. The code is mine; the customers are not.

不写这句，客户会以为你在拿真实客户案例吹牛；写了，反而显得可信——因为它说明你知道边界在哪。

---

## 文件结构

```
demo-portfolio/
├─ start-all.ps1          一键启动三个服务
├─ shots.py               用 Edge 无头模式重拍截图（需要 playwright）
├─ shots/                 三张 1280 宽的作品集封面
├─ rag-demo/
│  ├─ app.py              检索 + 作答 + HTTP 服务
│  ├─ index.html          单页界面
│  └─ docs/               三份虚构的产品文档（语料）
├─ agent-demo/
│  ├─ app.py              工作流状态机 + 审批门 + 落盘
│  ├─ index.html
│  ├─ notes/              三份虚构的研究笔记
│  └─ outbox/             批准后才写入的邮件与 .ics
└─ inbox-demo/
   ├─ app.py              分类 + 优先级 + 起草 + 导出
   ├─ index.html
   ├─ inbox/emails.json   六封虚构邮件
   └─ outbox/             草稿合集与 digest
```

---

## 下一步可以加什么（别一次做完）

- 把 rag-demo 的分块换成可调参数，页面上给一个滑块，让客户自己试——这比任何说明都有说服力
- agent-demo 加一个"拒绝原因"输入框，把拒绝理由写进日志，这就是审计链的雏形
- inbox-demo 接一个真实的 IMAP 只读账号（QQ 邮箱授权码即可），把"六封样例"换成"你自己的收件箱"

第三条要小心：接真实邮箱之前，先把只读和脱敏做掉，别让客户的数据进你的 demo 仓库。
