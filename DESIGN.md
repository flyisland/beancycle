**BeanCycle Design Specification**

**Purpose**

*For users (README):*
> BeanCycle is a CLI tool for [beancount](https://github.com/beancount/beancount) users to manage recurring entries — such as monthly utility bills, credit card payments, annual insurance premiums, or periodic balance assertions. Instead of manually copying repetitive entries every month, you define each recurring transaction or balance once in a `cycle_def.bean` file using standard beancount syntax, and BeanCycle will automatically generate the due entries, validate them against your ledger, and advance the schedule to the next cycle.

*For developers (docstring):*
> BeanCycle automates the generation of periodic beancount entries defined in a cycle definition file. It reads recurring transaction and balance templates (with frequency metadata), generates all due entries for an accounting period end, validates the resulting ledger in-process with beancount's parser and validation APIs, and updates the definition file's dates to the next scheduled occurrence.

---

**Core Concept: Period End and Balance Boundary**

BeanCycle 的主命令围绕“会计期间结束日”（period end）运行，而不是围绕命令执行时刻本身运行。

- `--period-end YYYY-MM-DD` 表示本次要处理到该日期结束为止；未传入时默认值为今天
- 普通 transaction 生成到 `period_end`，包含当天
- `balance` directive 生成到 `period_end + 1 day`，包含这一天
- 原因是 beancount 的 `YYYY-MM-DD balance Account Amount Currency` 验证的是该日期零点之前的账户余额，也就是前一天结束后的余额
- 因此在月度分支工作流中，`2026-04-30` 的月末平帐 transaction 和 `2026-05-01 balance ...` 属于同一个 `2026-04` 分支；`2026-05-01` 的普通 recurring transaction 属于下一个期间

示例：执行 `beancycle --period-end 2026-04-30 --dry-run` 时：

- 会包含 `2026-04-30 * "..."` 这样的普通 recurring transaction
- 会包含 `2026-05-01 balance ...`
- 不会包含 `2026-05-01 * "..."` 这样的普通 recurring transaction

---

**CLI Interface**

```
beancycle [--main main.bean] [--def cycle_def.bean] [--out cycle.bean] [--period-end YYYY-MM-DD | -p YYYY-MM-DD] [--dry-run]
beancycle init [--example]
beancycle upcoming [--main main.bean] [--def cycle_def.bean] [--out cycle.bean] [--until YYYY-MM-DD | --days N]
```

---

**init 子命令**

- 生成空白 `cycle_def.bean`（带语法注释说明）
- 同时生成合法的空白 `cycle.bean`，内容包含且只包含一个 `pushtag #beancycle` / `poptag #beancycle` 管理区块
- `--example` 时附带示例条目
- 任一目标文件已存在则报错退出，提示用户先备份
- 成功后提示用户需要在 `main.bean` 中加入 `include "cycle.bean"`

---

**cycle_def.bean 语法**

标准 beancount transaction（flag 用 `!`）或 `balance` directive，支持以下 metadata：

- `freq`：周期频率，取值 `"w"`（每周）、`"m"`（每月）、`"y"`（每年）
- `day`（可选）：覆盖日期计算
  - `freq: "m"` 或 `freq: "y"` 时支持 `"last"`、`"last-n"`，表示目标月最后一天或倒数第 n+1 天，例如 `"last-1"` 表示倒数第二天
  - `freq: "w"` 时支持星期值：`"mon"`、`"tue"`、`"wed"`、`"thu"`、`"fri"`、`"sat"`、`"sun"`
  - 其他组合为非法配置，启动时直接报错

示例：
```beancount
2026-05-05 ! "Example Utility" "每月公用事业账单"
  freq: "m"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:Utilities

2026-12-01 ! "Example Insurance" "年度保费"
  freq: "y"
  day: "last"
  Assets:Bank:Checking     -1200.00 CNY
  Expenses:Insurance

2026-05-31 balance Assets:Bank:Checking 1000.00 CNY
  freq: "m"
```

---

**执行流程**

BeanCycle 的 dry-run 和实际执行使用同一套计划流程。实际执行等价于先完成 dry-run 的所有检查，确认没有问题后再提交写入。dry-run 不承诺完整模拟写入后的 include 账本，只验证当前账本、生成片段和 BeanCycle 自身安全边界；实际写入后再校验真实完整账本。

```
plan 阶段：
确认 main.bean 直接或间接 include 了 cycle.bean，否则报错退出
读取 main.bean、cycle_def.bean、cycle.bean
检查 cycle.bean 中的 #beancycle 管理区块是否存在且结构合法
按 period end 生成应补齐的 entries：transaction 截止到 period end，balance 截止到 period end 的下一天
使用 beancount loader 读取 `main.bean` 的完整 include 后账本，检查与 BeanCycle 模板相关的重复 entries
在内存中把新增 entries 加入 cycle.bean 对应内容
在内存中生成更新后的 cycle_def.bean 内容
使用 beancount loader 校验当前完整账本
使用 beancount loader/parser 校验生成 entry 片段和更新后的 cycle_def.bean 片段可解析

如果 plan 阶段失败：
    打印可控、面向用户的错误信息
    不修改 cycle.bean 或 cycle_def.bean

如果 --dry-run：
    输出将要新增的 entries，以及每条模板 entry 将推进到的下一次日期
    不修改 cycle.bean 或 cycle_def.bean

如果实际执行：
    按计划中的生成 entries 逐条提交
    每提交一条 entry 时，只写入该 entry 和对应模板 entry 的新日期
    写入前保存本次提交涉及文件的原始内容，并检查文件自 plan 阶段后未被外部修改
    对 cycle.bean 和 cycle_def.bean 分别使用临时文件 + rename 做逐文件原子替换
    重新读取磁盘文件，并再次使用 beancount loader 校验真实完整账本
    如果本次提交写入或最终校验失败，立即恢复本次提交前的文件内容，报错退出
    已经成功提交并通过校验的前序交易保留，不回滚
```

---

**账本校验策略**

- plan 阶段调用 beancount `loader.load_file(main.bean)` 校验当前真实完整账本
- plan 阶段调用 beancount `loader.load_string()` 或 parser API 校验本次生成的 entry 片段可解析
- plan 阶段调用 beancount `loader.load_string()` 或 parser API 校验更新后的 `cycle_def.bean` 内容可解析为合法模板
- plan 阶段由 BeanCycle 自己完成 include 检查、管理区块检查和重复检查
- dry-run 不创建影子文件，也不承诺提前证明写入后的完整账本一定可加载
- 提交阶段每写入一条 entry 后，重新读取真实磁盘文件并调用 `loader.load_file(main.bean)` 校验真实完整账本
- 如果写入后的真实完整账本校验失败，立即恢复本次提交前保存的 `cycle.bean` 和 `cycle_def.bean` 内容；已经成功提交并通过校验的前序交易保留

---

**include 检查**

- `main.bean` 必须直接或间接 include `cycle.bean`
- BeanCycle 需要在写入前先检查 include 关系；找不到 include 时立即报错
- include 检查从 `main.bean` 开始递归读取 `include "..."` 指令，按当前文件所在目录解析相对路径，并用规范化后的绝对路径比较目标 `cycle.bean`
- include 检查支持 beancount include 中的 glob 路径，例如 `include "2026/*.bean"`；glob 按当前文件所在目录展开后继续递归检查
- include 检查需要记录已访问文件，避免 include 循环导致无限递归
- include 文件不存在、include 路径无法解析或 include 图不包含 `cycle.bean` 时，plan 阶段报错退出
- 校验时不调用外部 `bean-check` 命令，而是使用 beancount 的 Python API 在进程内解析和校验账本，以便统一控制错误信息

---

**cycle.bean 格式**

- BeanCycle 生成的 entries 保留模板中的 `freq` 和 `day` metadata
- `cycle.bean` 中由 BeanCycle 管理的 entries 放在 `pushtag #beancycle` / `poptag #beancycle` 区块内
- `cycle.bean` 必须已存在，且必须包含且只包含一个完整的 `pushtag #beancycle` / `poptag #beancycle` 管理区块
- 如果 `cycle.bean` 缺失、管理区块缺失、存在多个管理区块、只有 `pushtag` 没有 `poptag`、只有 `poptag` 没有 `pushtag`、管理区块嵌套，或 tag 顺序非法，BeanCycle 在 plan 阶段报错退出，不尝试自动修复
- BeanCycle 只向合法管理区块内追加生成 entries，不修改管理区块外的用户内容
- 管理区块检查通过后，新增 entries 插入到 `poptag #beancycle` 前方

```beancount
pushtag #beancycle

2026-05-05 ! "Example Utility" "每月公用事业账单"
  freq: "m"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:Utilities

poptag #beancycle
```

---

**重复检查与幂等性**

- 完整账本中同一个日期范围内，payee 和 narration 相同且匹配 BeanCycle 模板的交易只能有一个
- 完整账本中同一个日期范围内，account 和 currency 相同且匹配 BeanCycle 模板的 balance 只能有一个
- “同一个周期”按模板交易的 `freq` 和生成日期判断：周周期按该模板日期起算的 7 天窗口，月周期按同一年月，年周期按同一年
- 重复匹配只检查 payee、narration 和日期范围，不比较 posting、金额、币种或 metadata
- balance 重复匹配只检查 account、currency 和日期范围，不比较 balance 金额、tolerance、diff amount 或 metadata
- 如果准备生成的交易与完整账本中的已有交易重复，BeanCycle 在 plan 阶段报错退出，不写入交易，也不推进对应模板日期
- 如果准备生成的 balance 与完整账本中的已有 balance 重复，BeanCycle 在 plan 阶段报错退出，不写入 balance，也不推进对应模板日期
- 如果完整账本中同一个日期范围内存在多条 payee 和 narration 相同且匹配 BeanCycle 模板的交易，BeanCycle 在 plan 阶段报错退出，提示用户手动清理后再运行
- 重复 entry 错误信息必须包含可定位的 `文件名:行号`；涉及生成 entry 时，还应指出来源 `cycle_def.bean:行号`
- 重复交易错误信息中的交易标识使用可复制搜索的 beancount 首行格式，并用反引号分隔，例如 `` `2026-04-28 ! "Example Employer" "Monthly payroll"` ``
- 重复 balance 错误信息中的标识使用 account + currency 的 beancount 首行近似格式，并省略金额，例如 `` `2026-03-22 balance Liabilities:CreditCard:Example CNY` ``
- 普通运行只在 plan 阶段所有校验通过后进入提交阶段；提交阶段按 entry 逐条写入和校验，单条提交失败时撤销该条提交并退出

---

**日期推进规则**

- `freq: "m"`：按月推进
- `freq: "y"`：按年推进
- `freq: "w"`：加七天
- `day` 字段优先级高于原始日期天数
- 未设置 `day` 时，按当前模板日期推进；目标月或目标年无对应日则取该月最后一天
- 设置 `day: "last"` 或 `day: "last-n"` 时，每次推进后重新按目标月计算日期，因此不会从 1 月 31 日漂移成 3 月 28 日这类结果
- 设置星期 `day` 时只允许 `freq: "w"`；每次推进到下一周指定星期

---

**dry-run 行为**

- `--dry-run` 绝对不能修改任何文件，包括 `cycle.bean` 和 `cycle_def.bean`
- dry-run 执行完整 plan 阶段，包括当前完整账本校验、include 检查、管理区块检查、生成计划、生成片段解析检查和重复检查
- dry-run 输出将要新增的 beancount entry 块，以及 `cycle_def.bean` 中每条模板 entry 将推进到的下一次日期；不要额外打印与 entry 首行重复的摘要标题
- 实际执行复用同一个 plan 阶段；只有 plan 成功后才进入写文件的 commit 阶段

---

**upcoming 子命令**

- `upcoming` 显示接下来一段时间内 BeanCycle 将要添加的 entries，不修改任何文件
- 默认 period end 为今天起一个日历月，等价于使用现有日期推进规则计算 `next_date(today, "m")`
- `--until YYYY-MM-DD` 指定 upcoming 预览使用的 period end
- `--days N` 指定从今天起 N 天后的 period end，N 必须大于或等于 0
- `--until` 和 `--days` 互斥，同时传入时报错退出
- `--until` 早于今天时报错退出，避免把 upcoming 用成历史查询
- 输出复用 dry-run 的 entry 块格式，并显示模板将推进到的下一次日期
- 实现复用同一个 plan 阶段，只是把 plan 的 period end 改为 upcoming period end；因此 transaction 截止到该日期，balance 截止到该日期的下一天

---

**测试用例分类**

当前测试覆盖按 BeanCycle 的核心边界分组，而不是按实现文件简单堆叠。新增行为应优先放入最贴近风险的分类；只有跨多个模块的用户流程才放入 planner 集成测试。

- 模板解析与文本重写：`tests/test_templates.py`
  - 校验 `cycle_def.bean` 中 transaction 和 balance 模板的解析。
  - 覆盖 `freq` 必填、`day` metadata、parser 错误行号，以及替换首行日期时保留原始 beancount 语法。

- 日期调度规则：`tests/test_schedule.py`
  - 聚焦纯日期计算，不依赖 beancount 文件。
  - 覆盖月末截断、`last` 规则、weekly weekday override，以及非法 `day` 配置。

- include 与文件边界：`tests/test_files.py`
  - 验证 `main.bean` 到 `cycle.bean` 的 include 发现能力。
  - 当前重点覆盖 glob include 路径，防止合法拆分账本被误判为未 include。

- `cycle.bean` 管理区块：`tests/test_cycle_file.py`
  - 验证 `pushtag #beancycle` / `poptag #beancycle` 管理区块的结构要求。
  - 覆盖缺失 poptag、合法区块定位，以及生成 entry 插入到 poptag 前。

- beancount 加载与错误定位：`tests/test_ledger.py`
  - 验证完整账本加载、错误格式化和相对路径展示。
  - 重点保证 parser/validation 错误面向用户可定位，不泄漏原始 Python 对象表示。

- 计划与提交流程：`tests/test_planner.py`
  - 覆盖从读取文件、生成 due entries、验证、重复检测到 commit 的主流程。
  - transaction 回归用例确保既有 recurring transaction 行为不变。
  - balance 用例覆盖 due 生成、提交推进、未知账户 source remap、手写/已生成重复、无 due candidate 时的既有重复扫描，以及 account/currency identity 规则。
  - 写入安全用例确保重复生成会在写文件前失败，避免推进模板日期或污染 `cycle.bean`。

- CLI 输出与 upcoming 参数：`tests/test_cli.py`
  - 验证 dry-run/upcoming 共享的 plan 输出格式。
  - 覆盖空结果文案、自定义 intro、按日期排序、默认 upcoming 截止日期、`--days`、互斥参数，以及拒绝过去的 `--until`。

---
