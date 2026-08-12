# tabletop-arena

通用 AI 桌游架构：声明式游戏定义驱动确定性引擎，LLM Agent 分座对局，人类限时指导，LLM 裁判兜底自由裁量，事件溯源全量落库用于回放与评测。

## 核心架构

```
游戏定义 (YAML DSL)                Agent / 人类教练                LLM 裁判
roles / phases / actions           SeatAgent + ModelProvider       Adjudicator
channels / victory                 prompt = 投影视图 + 指令        Verdict(校验后生效)
        │                                  │                            │
        ▼                                  ▼                            ▼
┌───────────────────────────── 确定性引擎 GameEngine ─────────────────────────────┐
│  动作合法性校验 → 结算 → 事件流 (EventLog, append-only)                            │
│  全局状态 = reduce(events)   座位视图 = events × 可见性过滤 (信息不对称结构性保证)     │
└──────────────────────────────────────────────────────────────────────────────────┘
        │                                  │                            │
        ▼                                  ▼                            ▼
持久化 MatchStore (SQLite)          分析 metrics / evaluation          API (FastAPI)
事件全量落库 + 完整回放              winrate_matrix + Wilson CI        REST + WebSocket
                                   fuzz_definition 自动试玩
```

设计依据（调研结论）：

- **信息不对称靠结构保证，不靠 prompt 自觉**：Agent 只收到经过可见性过滤的投影，上帝视角数据物理上不可达。
- **引擎不信任 Agent/裁判**：所有动作与裁决先过合法性校验，LLM 幻觉降级为非法动作拒绝，不会污染对局。
- **自由裁量是声明的一等公民**：DSL 表达不了的结算点（如血染钟楼说书人）显式声明 `adjudicated: true`，由裁判层兜底。
- **事件溯源**：prompt 快照、模型版本、token、延迟随事件落库，任何对局可完整回放，评测可事后任意切片。
- **新游戏先过 fuzz**：`fuzz_definition` 用随机 Agent 跑上百局，死锁、崩溃、畸形平衡在上架前暴露。

## 快速开始

```bash
pip install -e ".[dev]"
pytest
```

定义并试玩一个新游戏：

```python
from tabletop_arena.definition import load_definition
from tabletop_arena.analysis.fuzz import fuzz_definition

definition, report = load_definition(open("my_game.yaml").read())
assert report.ok, report.errors
print(fuzz_definition(definition, n_games=100))  # 自动试玩，检查平衡性
```

## 游戏定义 DSL 五段式

| 段 | 内容 |
|---|---|
| `roles` | 角色、阵营、数量、规则文本（注入 Agent prompt） |
| `phases` | 阶段图：FSM 节点 + 转移条件 + 超时 + 说话权限 |
| `actions` | 动作集：前置条件、参数 schema、结算效果、`adjudicated` 裁量点 |
| `channels` | 通信信道：公聊 / 阵营 / 私聊 / 禁言 + 泄露检测级别 |
| `victory` | 胜负条件表达式 + 优先级 |

验收线：狼人杀、阿瓦隆、一夜狼、德州扑克必须纯声明式表达；血染钟楼走 LLM 裁判。

## 目录

```
src/tabletop_arena/
  definition/    DSL schema、加载器、静态校验（阶段图死锁/可达性/引用完整性）
  core/          引擎：事件、可见性投影、阶段机、动作结算
  agents/        SeatAgent 协议、prompt 组装、人类指导队列、providers
  adjudicator/   规则裁判 + LLM 裁判（裁决经引擎校验）
  persistence/   SQLite 事件存储、回放
  analysis/      对局指标、跨模型胜率矩阵（Wilson CI）、定义 fuzzing
  api/           FastAPI 服务（可选 extra）
games/           内置游戏定义（内容，另行填充）
tests/           框架测试
```

## 路线图

1. 引擎 + DSL + fuzz + 持久化（本骨架）
2. 狼人杀标准局定义文件 + LLM provider 接入（OpenAI/Anthropic）
3. 人类指导 Web 观战端（WebSocket 实时流 + 限时指导窗口）
4. 多模型混坐 + 分析看板
5. 阿瓦隆验证 DSL 抽象 → 血染钟楼（LLM 说书人）
6. 自然语言规则 → DSL 编译辅助（UGC 门槛）
