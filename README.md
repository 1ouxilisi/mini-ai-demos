# Demo Portfolio — 三个可运行的 AI 作品

三个独立小产品，共同点：**零依赖、双击就跑、不需要 API Key**。目的不是功能多，而是两分钟内看见判断力：**引用可追溯、动作要审批、分类可解释**。所有数据均为合成演示数据。

---

## 快速开始

```powershell
.\start-all.ps1          # 三个一起启动，自动打开浏览器
# 或单独跑
cd rag-demo;    python app.py     # http://127.0.0.1:8101
cd agent-demo;  python app.py     # http://127.0.0.1:8102
cd inbox-demo;  python app.py     # http://127.0.0.1:8103
```

Python 3.8+，不装第三方包；所有服务只监听 `127.0.0.1`，不对外暴露。

---

## 1. rag-demo — 带引用的检索问答

- BM25 + 段落感知分块（700 字上限、段落重叠），每一步可解释；每条答案带 `[n]`，右侧列出原文与相似度分数；没命中就直说“语料没覆盖”。
- 默认离线抽取式；设置 `LLM_BASE` / `LLM_API_KEY` / `LLM_MODEL` 可切生成式，提示词强制带 `[n]` 引用。
- 录屏演示：点示例问题 → 答案 + 四条来源 → 高亮词 → 问一个语料外问题展示拒答。

## 2. agent-demo — 研究 → 起草 → 人工审批 → 排期

- 三步工具调用：检索本地笔记 → 抽取结论（标注来源文件）→ 起草邮件；**发信前必须停下等 Approve**，不点就不产生任何外部动作，Reject 记录“什么都没发、什么都没排”。
- 批准后才写 `outbox/*.md` 与 `*.ics`，并追回运行日志。
- 录屏演示：Run workflow → 三步骤亮起 → 等待审批 → Approve → 展示 Artifacts。

## 3. inbox-demo — 销售收件箱分拣与起草

- 六封合成邮件按规则分 `lead / complaint / billing / question / noise`；优先级独立计算：投诉永远 high，带预算和规模的询价才 high；每类有不同话术，投诉模板含认错、时限、升级路径。
- 一键导出草稿合集 + 当日 digest（分类计数 + 今日必须由人处理的清单）。
- 录屏演示：Scan inbox → 6 封里 3 封今天处理 → 展示投诉草稿 → 导出 digest。

---

## 作品集必须写的一句话

> All data in these demos is synthetic, written to exercise the pipeline. The code is mine; the customers are not.

---

## 边界

- 这是三个**可运行的流程 demo**，不是已上线 SaaS：没有账号、数据库、并发与多租户；服务只绑本机，适合本地演示与录屏。
- `inbox-demo` 的邮件、`rag-demo` 的语料、`agent-demo` 的笔记均为合成样例，不对应真实客户或真实业务数据；对外展示必须保留上面的合成数据声明。
- 若接真实邮箱：先做只读与脱敏，且不要把客户数据写进 demo 仓库；真实 LLM 模式需要用户自备 API Key，演示默认离线。

MIT © 2026 Hongxin Zhang。