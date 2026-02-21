# 哈尔滨麻将 AI：MCP 插件 / Skills 发布方案评审

更新时间：2026-02-21

## 你的想法是否成立
结论：成立，而且建议“**双轨发布**”。

- 轨道 A：发布 **MCP Server**（面向 ChatGPT / 通用 MCP 客户端）。
- 轨道 B：发布 **OpenClaw Skills**（面向 OpenClaw 生态，接入快、传播快）。

原因：
- MCP 是跨客户端标准接口，利于长期生态兼容。
- Skills 上手更快，尤其适合你这种“规则+策略说明+脚本调用”的能力封装。
- 两者可以共用同一套核心规则引擎（你现在 `rules/harbin.py` + `ai/policy_v1.py` 就是很好的 core）。

## 结合网络资料的关键判断

### 1) MCP 方向是正确的，但要把安全放在第一位
OpenAI 文档明确提醒：远程 MCP 服务器是第三方服务，存在提示注入、数据外泄和误操作风险；默认建议审查每次工具调用并只连接可信服务器。  
同时 OpenAI 文档建议优先连接“服务方官方托管”的 MCP（避免不明代理层）。

这意味着你的服务发布时要：
- 把工具设计成“最小权限、最小输入、最小输出”。
- 默认只做只读计算工具（你麻将 AI 场景天然适合）。
- 日志脱敏，不落地用户敏感上下文。

### 2) 协议层面建议兼容 remote MCP 常见传输
OpenAI 的 MCP 指南提到，Responses API 与 remote MCP 对接时支持 Streamable HTTP 或 HTTP/SSE。  
建议：
- 本地开发先用 stdio（调试简单）。
- 对外发布提供 Streamable HTTP（或 HTTP/SSE）版本。

### 3) OpenClaw Skills 很适合你当前阶段
我检索到的 OpenClaw 文档（`docs.openclaw.ai`）说明：
- Skill 是 `SKILL.md + 文件包`，支持优先级加载、配置注入、ClawHub 分发。
- 也支持通过插件携带 skills（适合后续扩展工具面）。

基于这些信息，建议你**先上 Skills 再上 MCP 公网服务**：
- Skills 能快速验证“用户到底要哪些麻将能力”。
- MCP 再做成稳定 API，对外服务更稳。

## 你应该发布什么（产品切分）

## MVP（先发）
1. `recommend_discard`：输入 14 张，返回前 K 个打牌建议（向听/受入/听口）。
2. `analyze_13_tenpai`：输入 13 张，返回听牌列表与有效张数量。
3. `simulate_random_hands`：随机采样 N 次，输出每手前 3 推荐。
4. `validate_win`：校验 14 张是否满足哈尔滨鸡胡规则（你定义的版本）。

这 4 个工具都应是只读、幂等、可复现（支持 `seed`）。

## V2（再发）
1. `expected_steps`：估计期望和牌步数。
2. `policy_compare`：多策略对比（速度优先 vs 稳定优先）。
3. `batch_eval`：批量牌例评测（用于调参/回归）。

## 技术路线建议

### A. 核心引擎层（复用现有代码）
- 把规则和策略留在本仓库 Python core：
  - `rules/harbin.py`
  - `ai/policy_v1.py`
- 增加统一输入输出 DTO（pydantic/dataclass），避免 CLI 格式耦合。

### B. MCP 层（新仓或 `mcp_server/` 子目录）
- 用 Python MCP SDK 或 FastMCP 做工具暴露。
- 每个工具提供明确 schema：
  - 输入牌格式（`1w...z`）
  - 返回字段（`shanten`, `ukeire`, `waits`, `top_choices`）
- 错误返回统一化（例如 `INVALID_HAND_FORMAT`, `TOO_MANY_COPIES`）。

### C. OpenClaw Skills 层
- 新建 skill 包（`SKILL.md` + helper scripts）。
- 在 `SKILL.md` 里明确：
  - 何时使用该 skill
  - 输入牌格式
  - 调用脚本命令
  - 结果解释模板
- 发布到 ClawHub 做分发。

## MCP vs Skill：怎么选

- 如果目标是“给任何支持 MCP 的 AI 调用”：优先 MCP。
- 如果目标是“让 OpenClaw 用户最快可用”：优先 Skill。
- 如果目标是“长期产品化”：两者都做，且共享同一核心引擎。

我建议的顺序：
1. **Skill 先上线**（1-2 天可出可用版）
2. **MCP 私有测试**（Inspector + 回归）
3. **MCP 公网发布**（鉴权、限流、观测）

## 安全与工程质量清单（必须）

1. 只读优先：麻将分析工具全部标注为无副作用。
2. 参数白名单：只接受合法牌字符、合法数量范围。
3. 限流：按 IP / token 限速，防止刷算。
4. 观测：结构化日志 + 请求 ID + 错误码。
5. 隐私：日志不记录完整对话上下文，只记必要牌面和统计。
6. 依赖审计：锁版本 + 定期升级。
7. 回归测试：固定样例 + 固定 seed，输出可比较。

## 发布蓝图（你可以直接照做）

### Phase 1（本周）
- 抽离 core API（从 CLI 到函数接口）
- 完成 4 个 MVP 工具
- 写 20+ 条金标测试样例

### Phase 2
- 接 MCP Inspector 联调
- 生成工具文档（入参/出参/错误码）
- 上线私有 beta

### Phase 3
- 发布 OpenClaw Skill 到 ClawHub
- 发布 MCP 服务（含 README、示例客户端）
- 收集真实请求，迭代策略权重

## 额外提醒（基于资料 + 推断）
- OpenClaw 生态信息目前变化较快；我检索到的 `docs.openclaw.ai` 显示了 Skills/Plugins 的明确机制。你发布前应再做一次文档核对。  
- 这部分属于我的推断：你的服务是“计算型无外部写操作”，非常适合先做只读 MCP 工具，这会显著降低上线风险。

## 参考资料

- OpenAI: Building MCP servers for ChatGPT Apps and API integrations  
  https://developers.openai.com/api/docs/mcp
- OpenAI: Connectors and MCP servers  
  https://developers.openai.com/api/docs/guides/tools-connectors-mcp
- OpenAI: Skills guide  
  https://developers.openai.com/api/docs/guides/tools-skills
- Model Context Protocol: Intro  
  https://modelcontextprotocol.io/docs/getting-started/intro
- MCP Security Best Practices  
  https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices
- MCP Inspector  
  https://modelcontextprotocol.io/docs/tools/inspector
- OpenClaw Skills docs  
  https://docs.openclaw.ai/tools/skills
- OpenClaw ClawHub docs  
  https://docs.openclaw.ai/tools/clawhub
- OpenClaw Plugins docs  
  https://docs.openclaw.ai/tools/plugin
