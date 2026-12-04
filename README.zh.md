# 面向隐私保护计算的非可分解三元授权：缺口检测与可达的放置泄露下界

一个研究工件，围绕算力网络中三条隐私敏感的资源轴——*算法*、*算力*、*数据*——
做精确、不可分解的授权。工件同时包含论文的四个机制（JTA、JA-BPRP、TCEB、ERDB）
和完整的实验装置：从 Alibaba GPU 集群 trace 确定性重建 A/C/D 表与治理标签、
每张实测表背后的脚本、论文每个数字所读取的结果文件，以及把数字映射到文件的
清单。

> **状态**：随审稿中论文发布的研究工件。隐私保证是平均情形、依赖先验的
> （明确**不是**差分隐私），评测是回放装置而非生产调度器。
> 详见 [诚实说明](#诚实说明)。

---

## 亮点

- **精确三元授权（JTA）。** 判定是对完整三元组 $(a, c, d)$ 的一次哈希表查找，
  任何未授权组合都进不了流水线：在 126 万任务的 trace 上，独立投影会静默放行
  **34%**、两两投影 **14%** 的未授权组合，而 JTA 以每次查询 **0.16 µs** 放行零个。
- **可达的放置泄露下界（JA-BPRP）。** 对放置信道，数据资产与可观测量
  （算法–算力对）之间的互信息以算法身份泄露为下界；当算力选择在给定算法下与
  资产独立时恰好取等。JA-BPRP 把下界取到小数点后十位——**1.068 bit**，
  比观测习惯的 1.767 降低 **39.6%**。
- **证据绑定与溯源（TCEB、ERDB）。** TCEB 拒绝了装置生成的每一类证据违规
  （**6 类全中**，新鲜度证明只覆盖 2 类）；ERDB 检测出装置生成的每一类篡改
  （**4 类全中**，最终输出哈希只覆盖 1 类），完整性以显式的软件信任根陈述。
- **可复现的实验 + 清单。** 每个报告数字都从 `results/` 下的 JSON 读取；
  `manifest/paper_numbers.md` 把每个数字映射到文件，一个脚本即可重出全部
  出版级图（PDF + 300 DPI PNG）。

## 结果速览

| 组件        | 指标                                 | 数值               |
|-------------|--------------------------------------|--------------------|
| JTA 执行    | 放行的未授权三元组                    | 0 / 1,261,050      |
| 独立检查    | 泄露的未授权组合                      | 34%                |
| 两两检查    | 泄露的未授权组合                      | 14%                |
| 静态启发式  | 被误拒的合法放置                      | 30.6%              |
| JTA 查询    | 每次放置                              | 0.16 µs            |
| JA-BPRP     | 放置泄露，观测习惯 → 可达下界         | 1.767 → 1.068 bit  |
| TCEB        | 拒绝的证据违规类别                    | 6 / 6              |
| ERDB        | 检测的篡改类别                        | 4 / 4              |

*在 Alibaba GPU 集群 trace（1,261,050 个任务）上实测；每个数字都可通过
`manifest/paper_numbers.md` 从 `results/` 复现。*

---

## 安装

### 推荐（venv + pip）

```bash
git clone https://github.com/Wingspeg/tse
cd tse
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### uv 备选

```bash
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

> 实验装置仅用 CPU。依赖：`numpy`、`pandas`、`highspy`（隐私下界实验用的
> HiGHS LP）；`matplotlib` 只在 `manifest/extract_and_plot.py` 出图时需要。
> 需 Python 3.10+；单元测试在 3.14 上通过。

---

## 快速开始

原始 Alibaba trace **不**随仓库分发；派生表由它重建，之后即可重跑任何实测表。

```bash
# 1. 把 Alibaba PAI GPU 集群 trace v2020（来自 Alibaba Cluster Trace
#    Program）解包到 data/alibaba-cluster-trace-gpu-v2020/raw/，
#    或把 TRACE_RAW 指到别处。

# 2. 重建派生表（写到 dataprep/local_out/）
cd dataprep
python 01_build_tables.py && python 02_feasibility.py && python 03_support.py
python 03b_heldout.py && python 03c_coarse.py
python 04_frontier.py && python 05_channel_attack.py

# 3. 构建 A/C/D 数据集与授权关系 R
cd ../validation/acd_secure_v1/three_element_v1/acd_deep_v1
python prep_acd_dataset.py

# 4. 重跑任意实测表，例如授权执行表
python run_main_table.py

# 5. 重出图表与数字-文件清单
cd /path/to/tse
python manifest/extract_and_plot.py
```

> 提示：实验脚本把 JSON 写回 `dataprep/local_out/acd/`；`results/` 里的副本
> 才是论文读取的那份。

## 实验脚本

| 脚本                          | 产出                                             |
|-------------------------------|--------------------------------------------------|
| `run_main_table.py`           | 授权执行表（JTA 对基线）                          |
| `run_point2_main.py`          | 放置隐私表                                        |
| `run_point2_lp_repair.py`     | HiGHS LP：MAP 下界与 TV 退化                      |
| `run_point2_stats_cluster.py` | 泄漏缺口的按天簇 bootstrap                        |
| `run_point3_main.py`          | TCEB 违规检测表                                   |
| `run_point3_rats.py`          | 续期 / 新鲜度证明行                               |
| `run_point4_main.py`          | ERDB 篡改检测表                                   |
| `run_published_baselines.py`  | 跨模块基线对比                                    |
| `run_ablation_study.py`       | 组件消融                                          |
| `run_frontier_tail.py`        | 前沿稳健性（尾部统计）                            |
| `run_floor_policy_family.py`  | 策略族扫描（θ = 0…7）                             |
| `run_q8_scale_dense.py`       | 资产规模扫描                                      |
| `run_security_experiments.py` | 开销 / 攻击 / 灵敏度套件                          |
| `run_strengthened_experiments.py` | bootstrap CMI、自适应攻击、统计检验            |
| `run_trace_main.py`           | trace 级数据质量事实                              |
| `test_*.py`                   | 自足单元测试（仅 CPU）                            |

## 项目结构

```
tse/
├── dataprep/               # 确定性重建 A/C/D 表、治理标签、
│   │                       #   可行性/支撑/前沿/信道攻击数据
│   ├── common.py           # 共享路径与 trace schema
│   ├── 01_build_tables.py  # 归一化原始 CSV
│   ├── 02_feasibility.py   # 可行集谱
│   ├── 03_support.py       # 观测支撑
│   ├── 03b_heldout.py      # 留出支撑
│   ├── 03c_coarse.py       # 粗层信道证据
│   ├── 04_frontier.py      # 率失真前沿（Blahut-Arimoto）
│   ├── 05_channel_attack.py# 留出信道攻击与零信息地板
│   └── out_meta/           # 匹配成本元数据
├── validation/acd_secure_v1/three_element_v1/acd_deep_v1/  # 实验装置
│   ├── point1_auth_tensor.py    # JTA 核心
│   ├── point3_evidence.py       # TCEB 证据账本
│   ├── point3_rats.py           # 续期 / 新鲜度验证器
│   ├── point4_provenance.py     # ERDB 哈希链溯源
│   ├── point2_policy_fixtures.py# 策略合法性夹具
│   ├── prep_acd_dataset.py      # 构建 126 万行 A/C/D 数据集 + R
│   ├── run_*.py                 # 每张实测表一个脚本
│   └── test_*.py                # 单元测试
├── results/                # 论文读取的结果 JSON
├── manifest/
│   ├── paper_numbers.md    # 每个数字 → 文件/单元格 出处
│   └── extract_and_plot.py # 重出图表与清单
├── legacy/pef-prototype/   # 无关的早期原型（仅存历史）
├── requirements.txt
├── README.md / README.zh.md
├── CITATION.cff
└── LICENSE                 # MIT
```

## 四机制协作流程

```
                       放置查询 (a, c, d)
                                 │
                                 ▼
            ┌──────────────────────────────────────────────┐
            │ JTA —— 精确缺口检测 + 候选期拒绝              │
            │   (a,c,d) ∈ R?   O(1) 哈希查找                │
            │   投影里找出 34% / 14% 的缺口                 │
            └────────────────────┬─────────────────────────┘
                                 │  放行的放置集合 S_(a,d)
                                 ▼
            ┌──────────────────────────────────────────────┐
            │ JA-BPRP —— 在下界处随机化放置                 │
            │   I(Z;O) ≥ I(Z;A)，取等：1.068 bit            │
            │   在共同授权支撑上抽样                        │
            └────────────────────┬─────────────────────────┘
                                 │  被调度的任务
                                 ▼
            ┌──────────────────────────────────────────────┐
            │ TCEB —— 任务区间-容量证据                     │
            │   续期调度 + 新鲜度校验                       │
            └────────────────────┬─────────────────────────┘
                                 │  在算力 c 上执行
                                 ▼
            ┌──────────────────────────────────────────────┐
            │ ERDB —— 哈希链执行溯源                        │
            │   分段/转录绑定、派生数据完整性               │
            └──────────────────────────────────────────────┘
```

## 配置

两个环境变量用来挪动输入与输出；其余都固定在脚本里（每个 run 脚本把常量
放在文件顶部）。

| 变量        | 默认值                                     | 含义                    |
|-------------|-------------------------------------------|-------------------------|
| `TRACE_RAW` | `data/alibaba-cluster-trace-gpu-v2020/raw` | 原始 Alibaba trace 目录 |
| `SEC_OUT`   | `dataprep/local_out`                       | 派生表与输出目录         |

## 开发

```bash
# 单元测试（仅 CPU，<1 s）
cd validation/acd_secure_v1/three_element_v1/acd_deep_v1
python -m unittest discover -p 'test_*.py' -v
```

## 诚实说明

这是**研究工件**而非生产安全库。读代码或论文时有几点要先说清楚：

1. **平均情形、依赖先验的保证。** JA-BPRP 的下界是 trace 经验先验下的互信息，
   **不是**差分隐私，也没有组合界；论文 §5 明确写了这一点，而不是借用 DP 标签。
2. **回放装置，不是生产系统。** 所有数字都来自对 Alibaba trace 的回放。JTA 那一行
   是把实现与它所编码的关系做对比——这是实现检查，排除实现错误，不说明任何
   不持有策略的对手。
3. **夹具约束的模块。** TCEB / ERDB 的检测是对装置生成的违规类别在 trace 任务上
   测的；ERDB 只跑 10% 的实例；字母表规模点是对照合成的。每一条都在对应表上
   标注。
4. **没有收录的东西。** 原始 trace 与全部派生表（体积与再分发条款所限，由
   `dataprep/` 重建）；不支撑任何论文数字的探索分支（P0/P1 后验与
   JABRP/JACPP 开发分支）。
5. **legacy 目录。** `legacy/pef-prototype/` 是原先放在仓库根目录、与本论文无关的
   联邦学习原型，原样保留以存历史，不属于本工件。

## 引用

学术场景下请引用配套论文（审稿中，待补）。仓库里放了 `CITATION.cff` 供 GitHub
内置引用。

## 协议

MIT — 见 [LICENSE](LICENSE)。
