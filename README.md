# SWE-bench Lite 补丁定位复现

用 Python 源码的抽象语法树和 unified diff 重算文件、函数和行三级定位结果。四个方法为 SWE-agent、Agentless 1.5、Agentless + RepoGraph、OrcaLoca。另保留 2024 年 6 月的 Agentless 提交 A0，专用于复现 RepoGraph 论文的原基线。

这里重跑的是三篇论文的**定位评测阶段**。不调用大模型，不执行下载的补丁，不启动测试容器。Resolved 仅来自 SWE-bench 公布的逐题结果。所有比例均保留未生成补丁的任务。

## 快速复现

macOS 或 Linux，只需 Python 3.9 及以上，解压或克隆后在仓库目录执行

```sh
./reproduce.sh
```

也可在 Windows 使用 `python run.py`。快速方式离线读取 `cases.json.gz` 和 `search.json`，重做作用域映射、位置集合比较及汇总。前者为 300 个任务的 AST 区间、文件路径、编辑区间和已发布的测试状态，后者仅含定位器返回的路径、类名和函数名。没有预填命中标签。原论文数值在独立的 `reference.csv` 和 `precision_reference.csv` 中，仅用于计算差值。默认覆盖 `results/` 下的同名 CSV。如需保留已有结果可运行 `python3 run.py --out my-results`。

## 从源文件重建

建议使用 Python 3.9 至 3.12、curl 和可联网的 macOS 或 Linux，预留约 1.5 GB 空间。无需 GPU、API 密钥或 Docker。

```sh
./reproduce.sh --full
```

该命令会创建本地 .venv，下载固定版本的 SWE-bench Lite、五个提交的补丁及评测记录、300 份基准源码和 OrcaLoca 的公开记录。默认并发数为 6，可用 `JOBS=3 ./reproduce.sh --full` 调低。中断后可重新执行，SHA-256 相同的文件会复用。原始数据在 data/ 中，脚本只解析文本和 AST。每题参考补丁只涉及一个 Python 文件，其他文件无法补足这一文件中的缺失位置，因此无需下载完整仓库。源文件、补丁和轨迹均不随本仓库再分发。

1. `fetch.py` 读取固定版本的 [SWE-bench Lite](https://huggingface.co/datasets/SWE-bench/SWE-bench_Lite/tree/b0dde1093fe417d83b7184254edf8199c1f0dff5)，按 base_commit 下载源码。完整 URL 构造及文件散列分别见脚本及 sha256.json。
2. `prepare.py` 使用 unidiff 解析补丁，使用 Python ast 提取类和函数区间。保留原行号及唯一匹配上下文的行号。文件路径严格比较，函数名含类限定。行级使用旧文件中删除的每一行，纯插入用相邻行间的空隙表示。两篇论文未完整指定这些边界规则，这里给出可执行的实现。
3. `search_output.py` 从搜索结束处的 bug_locations 提取三个字符串字段。原始记录不用作提示词或可执行程序。
4. `run.py` 重算指标并对比原文。完整方式将重建结果写到 data/rebuilt/，和仓库 CSV 逐字节对比。结果一致时 diff 无输出。
5. 可选 `./reproduce.sh --original` 在上述步骤后下载并核对 [OrcaLoca 原评测程序](https://github.com/fishmingyu/OrcaLoca/tree/cbaf265f87c3b046c658727ca1c6601a985f8443/artifact) 及作者的 Google Drive 参考标注，调用原脚本逐题检查文件及函数判定。此步骤会安装 original-requirements.txt 中的额外依赖。

## 输出文件

| 文件 | 内容 |
|---|---|
| comparison.csv | 论文、表号、输入阶段、分组、原值、重跑值、差值 |
| totals.csv、by_issue.csv | 各提交汇总与逐题命中，包含 A0 |
| search.csv、stages.csv、precision.csv | OrcaLoca 搜索列表的独立评分及与补丁的逐题对应 |
| offsets.csv | 仅含参考补丁坐标偏移的题目，列出各方法校正前后的函数、行命中 |
| diagnostics.csv | 无后续上下文的区间、元数据冲突、编辑位置交集大小等证据 |

`comparison.csv` 中 published 对定位指标为原文百分数，对 resolved 为原报告数量。reported_count 由原文的显示精度和该组样本数反推，要求解唯一。正差表示复现值较大。patch 指补丁头的文件路径，parsed 指按作者解析器实际产生修改区间的文件，search 指修补前的搜索结果。对比四种方法时统一用 patch。三个没有参考符号的任务在补丁比较中要求文件正确，搜索阶段严格遵循原计分脚本的空集规则。坐标对齐仅用于定位差异，不回填主结果。

在 MATLAB R2024b 中进入仓库后运行 `plots`，或终端执行 `matlab -batch plots`，由结果 CSV 生成两份矢量 PDF 和八份数值表的 booktabs 行。也可在 Actions 中手动运行 Reproduce measurements and MATLAB figures 并下载 matlab-figures。

## 文献及数据来源

- Xia 等，[Demystifying LLM-Based Software Engineering Agents](https://doi.org/10.1145/3715754)，FSE 2025，表 1。使用正式版数据。
- Ouyang 等，[RepoGraph](https://openreview.net/forum?id=dw9VUsSHGB)，ICLR 2025，表 2、3、7。
- Yu 等，[OrcaLoca](https://proceedings.mlr.press/v267/yu25x.html)，ICML 2025，表 1 和表 2。原文自行重跑的 Agentless 1.5 使用另一模型，不与 GPT-4o 提交混用。
- [SWE-bench 提交存档](https://github.com/SWE-bench/experiments/tree/b11c10091aa5d285a0614604688d59293d813bc8/evaluation/lite)、[OrcaLoca 提交](https://github.com/SWE-bench/experiments/tree/dc0f38e7f7c237e98e278ec0368fc65e78c33a1f/evaluation/lite/20250113_OrcaLoca)及[搜索记录](https://github.com/SWE-bench/experiments/tree/7be1717cf564fdab395f22671fd7e470d9cc9520/evaluation/lite/20250113_OrcaLoca/trajs)。
- 上游系统包括 [SWE-agent](https://github.com/SWE-agent/SWE-agent)、[Agentless](https://github.com/OpenAutoCoder/Agentless)、[RepoGraph](https://github.com/ozyyshr/RepoGraph) 和 [OrcaLoca](https://github.com/fishmingyu/OrcaLoca)。原始项目和数据沿用各自许可。vendor/orca_ranges.py 改编自 OrcaLoca 的区间提取代码，采用 MIT 许可，版权说明见 vendor/LICENSE.OrcaLoca。
