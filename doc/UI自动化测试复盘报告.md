# RuoYi-Vue UI 自动化测试复盘报告

> **版本**：V1.0 | **日期**：2026-12-09 | **测试人**：小杨
> **技术栈**：Playwright 1.64 + pytest 9 + Allure + Redis
> **被测系统**：RuoYi-Vue v3.9.2（前端 8081 / 后端 8080 / Redis 6379）

---

## 1. 复盘目的

本项目是 UI 自动化测试的首次实践。复盘目标有三个：

1. **看清现状**：14 条用例覆盖了什么、没覆盖什么
2. **找出问题**：框架设计与代码实现中的缺陷，按影响排序
3. **形成改进清单**：明确改什么、为什么改、改成什么样

> 本报告为**静态复盘**，未在本轮重新执行用例。最近一次执行记录见 `daily_study/Day06-UI自动化收尾与CI全链路.md`（2026-11-09，14/14 通过，约 50 秒）。

---

## 2. 项目概览

### 2.1 基本信息

| 项 | 内容 |
|----|------|
| 测试类型 | UI 自动化（Web 端，Chromium） |
| 分层模式 | Page Object Model + fixture 链 |
| 代码规模 | 约 600 行（conftest 137 / pages 200 / tests 225） |
| 用例数量 | 14 条（登录 5 / 角色 4 / 用户 5） |
| 全量耗时 | 本地约 50 秒 |
| 失败证据 | 自动截图 + Allure 报告 |

### 2.2 目录结构

```
RuoYi-UI-Test/
├─ conftest.py          # fixtures + 失败截图钩子
├─ config.py            # 环境变量配置（地址、无头、Redis）
├─ pytest.ini           # testpaths / pythonpath / addopts
├─ pages/               # POM：登录页、用户页、角色页
├─ tests/               # 用例：只写业务动作 + 断言
├─ utils/captcha.py     # 从 Redis 读取验证码答案
└─ .github/workflows/   # CI（仓库辅助，非本轮复盘重点）
```

### 2.3 分层关系

```
browser (session)             整个会话启动一次浏览器
  ├─ page (function)          匿名页面，登录相关用例使用
  └─ auth_state (session)     登录一次，保存 storage_state
       └─ logged_in_page      复用登录态，每条用例独立 context
            ├─ user_page      → created_user（创建 + 清理）
            └─ role_page      → created_role（创建 + 清理）
```

---

## 3. 测试范围与用例清单

### 3.1 用例清单

| 用例ID | 模块 | 场景 | 使用 fixture | 断言 | 数据清理 |
|--------|------|------|--------------|------|----------|
| TC_UI_LOGIN_001 | 登录 | 登录页正常加载 | page | 三个元素可见 | — |
| TC_UI_LOGIN_002 | 登录 | 正常登录成功 | page（用例内登录） | URL 跳转 /index + 菜单可见 | — |
| TC_UI_LOGIN_003 | 登录 | 密码错误 | page | 提示"用户不存在/密码错误" | — |
| TC_UI_LOGIN_004 | 登录 | 账号为空 | page | 前端提示"请输入您的账号" | — |
| TC_UI_LOGIN_005 | 登录 | 密码为空 | page | 前端提示"请输入您的密码" | — |
| TC_UI_ROLE_001 | 角色 | 新增角色 | role_page | 搜索后行可见 | ❌ 无 |
| TC_UI_ROLE_002 | 角色 | 新增-角色名为空 | role_page | 弹窗提示"角色名称不能为空" | — |
| TC_UI_ROLE_003 | 角色 | 修改角色名称 | role_page + created_role | 搜新名可见 | ✅ |
| TC_UI_ROLE_004 | 角色 | 删除角色 | role_page + created_role | 暂无数据 | ✅ |
| TC_UI_USER_001 | 用户 | 新增用户 | user_page | 搜索后行可见 | ❌ 无 |
| TC_UI_USER_002 | 用户 | 搜索用户 | user_page + created_user | 行可见 | ✅ |
| TC_UI_USER_003 | 用户 | 修改昵称 | user_page + created_user | 新昵称可见 | ✅ |
| TC_UI_USER_004 | 用户 | 删除用户 | user_page + created_user | 暂无数据 | ✅ |
| TC_UI_USER_005 | 用户 | 新增-用户名为空 | user_page | 弹窗提示"用户名称不能为空" | — |

### 3.2 覆盖矩阵

| 模块 | 正向 | 前端校验 | 业务异常 | 边界 | 权限 | 合计 |
|------|------|----------|----------|------|------|------|
| 登录 | 2 | 2 | 1 | 0 | 0 | 5 |
| 角色 | 3 | 1 | 0 | 0 | 0 | 4 |
| 用户 | 4 | 1 | 0 | 0 | 0 | 5 |
| **合计** | **9** | **4** | **1** | **0** | **0** | **14** |

**覆盖结论**：属于**核心流程冒烟级**覆盖。正向链路（登录 + 两个模块 CRUD）完整；负向只做到前端必填校验；边界值、权限控制、后端异常均未覆盖。这是定位选择，不是遗漏，但对外表述时必须说明边界。

### 3.3 Allure 严重级别分布

| 级别 | 数量 | 用例 |
|------|------|------|
| BLOCKER | 2 | 登录页加载、正常登录 |
| CRITICAL | 7 | 角色/用户模块的新增、修改、删除、搜索 |
| NORMAL | 5 | 密码错误、空账号、空密码、空角色名、空用户名 |

---

## 4. 框架设计复盘

### 4.1 分层设计 ✅

**做法**：POM 页面层 + fixture 夹具层 + 用例层，配置走环境变量。

**优点**：

- 用例只写业务动作，定位变化不影响用例
- fixture 链让用例只声明最上层依赖（`def test_add_user(user_page)` 即获得已登录状态）
- 本地和 CI 同一套代码，靠 `BASE_URL` / `HEADLESS` 切换

### 4.2 fixture 生命周期 ✅

| fixture | 作用域 | 说明 |
|---------|--------|------|
| browser | session | 只启动一次，省 1-2 秒/用例 |
| auth_state | session | 登录一次并保存 `storage_state`，供已登录用例复用 |
| page | function | 匿名页面，每条用例独立 context，隔离 cookie/localStorage |
| logged_in_page | function | 复用 session 登录态，不再逐条登录 |
| created_user / created_role | function | `yield` 前创建、后清理 |

**取舍**：登录改为会话级一次（`auth_state`），用例仍各自独立 context；全量耗时约 64~68 秒，主要成本在测试数据准备，登录复用的收益主要是减少验证码/Redis 依赖。

### 4.3 定位策略 ✅

| 方式 | 次数 |
|------|------|
| `get_by_role` | 40 |
| `locator`（CSS） | 8 |
| `get_by_placeholder` | 5 |
| `get_by_text` | 1 |

**设计原则**：优先可访问性定位（role），CSS 兜底；搜索区与弹窗区做作用域隔离；文本匹配用 `exact=True` 防误匹配。

**已解决的三个坑**：

1. **strict mode violation**：搜索框与弹窗输入框 placeholder 同名 → `.el-form--inline` 限定作用域
2. **隐藏节点残留**：弹窗关闭后节点仍在 DOM → `get_by_role` 基于可访问性树排除隐藏元素
3. **el-select 只读**：`fill()` 无效 → 点击展开后从 `.el-select-dropdown:visible` 选择

### 4.4 等待与断言 ✅

- 全项目**零 `time.sleep`**，统一使用 `expect(...)` 自动轮询
- 进入页面先等首行数据出现，再执行操作
- 提交表单后等待弹窗隐藏，确认异步完成
- 修改/删除以列表状态断言为主（成功提示 toast 短暂，同步等待后常已消失，不作为稳定断言）

### 4.5 测试数据 ⚠️

- **唯一化**：毫秒时间戳命名，用例可反复执行
- **生命周期**：fixture `yield` 前创建、后清理，清理失败只打印 WARN
- **清理键**：角色改名后通过 `info` 字典更新清理键
- **问题**：新增类用例自行造数据但不清理；创建失败时清理不执行（见 5.1）

### 4.6 失败证据 ⚠️

- `pytest_runtest_makereport` 钩子在 `call` 阶段失败时整页截图
- 截图保存到 `reports/fail_<用例名>.png`
- **问题**：setup 失败不截图；截图未嵌入 Allure 报告

---

## 5. 问题清单

### 5.1 问题汇总

| ID | 等级 | 位置 | 问题 | 影响 |
|----|------|------|------|------|
| UI-ISSUE-001 | **P1** | `tests/test_role.py` / `tests/test_user.py` | 新增用例创建数据后不清理 | 每次运行残留 `test_` 数据，本地库持续膨胀；CI 用新库掩盖了问题 |
| UI-ISSUE-002 | **P1** | `conftest.py:33-39` | 登录成功断言写在 fixture 中 | 登录失败报 ERROR 而非 FAIL；`test_login_success` 空转 |
| UI-ISSUE-003 | P2 | `tests/test_role.py:55-57` | 改名后清理键先更新、后断言 | 修改失败时按新名清理不到，旧角色残留 |
| UI-ISSUE-004 | P2 | `tests/*.py` | UI 用例编号与功能测试用例同号不同义 | 例如 `TC_UI_ROLE_002` 在两边含义不同，无法追溯 |
| UI-ISSUE-005 | P2 | `conftest.py:176` | 截图只覆盖 `call` 阶段 | 登录/创建等 setup 失败无现场证据 |
| UI-ISSUE-006 | P2 | `conftest.py:192-193` | 截图未嵌入 Allure | 报告里看不到失败截图，需手动翻目录 |
| UI-ISSUE-007 | P3 | `conftest.py:22-39` | 每条用例重复登录 | 全量耗时约 50 秒，可优化 |
| UI-ISSUE-008 | P3 | `pages/user_page.py` | 页面对象验证不一致 | `delete_user` 删除后无校验；`edit_nickname` 不等弹窗关闭 |
| UI-ISSUE-009 | P3 | `conftest.py`（已清理） | 残留导入与死代码 | 可维护性下降 |
| UI-ISSUE-010 | P3 | `pytest.ini` | 无 marker / 超时 / 并发配置 | 用例增多后无法分组执行、单条卡死会拖住整轮 |
| UI-ISSUE-011 | P2 | `pages/*.py` 的 `search()` | 搜索后未等列表刷新，`count()` 读到旧 DOM；全行子串匹配会误命权限字符 | 清理点击按钮超时 30 秒，用例变慢且数据残留 |

> 11 个问题已全部修复，修复记录见 6.1；其中 UI-ISSUE-007（重复登录优化）作为可选优化在 2026-12-09 实施。

### 5.2 问题详情

#### UI-ISSUE-001 新增用例数据泄漏（P1）

**现象**：`test_add_role` 与 `test_add_user` 各自生成时间戳数据并创建，用例结束不删除。

**影响**：

- 本地每跑一次，数据库多一个 `test_xxx` 角色/用户
- CI 每次全新数据库，问题被掩盖——**环境差异导致问题暴露延迟**
- 长期运行后列表数据污染，影响人工排查

**建议**：新增类用例在 `finally` 中自行清理，或引入 factory fixture 统一登记测试数据、在会话结束时集中清理 `test_` 前缀数据。

#### UI-ISSUE-002 登录断言位置错误（P1）

**现象**：`logged_in_page` fixture 内调用 `login.assert_login_success()`；`test_login_success` 只剩一行 URL 断言。

**影响**：

- 登录失败发生在 setup 阶段，pytest 结果为 **ERROR**，Allure 显示 **broken**
- 用例层无法区分"登录失败"与"登录成功但断言失败"
- `test_login_success` 事实上的断言在 fixture 里，用例失去独立性

**建议**：fixture 只执行登录动作；断言移入用例，`test_login_success` 重新承担验证职责。

#### UI-ISSUE-003 清理键更新时机（P2）

**现象**：`role_page.edit_role_name(...)` 之后、断言"修改成功"之前，已将 `created_role["name"]` 改为新名称。

**影响**：若修改实际失败，清理阶段按新名搜索不到，旧角色残留。

**建议**：断言通过后再更新 `info["name"]`；或清理时同时尝试旧名与新名。

#### UI-ISSUE-004 用例编号冲突（P2）

**现象**：UI 用例使用 `TC_UI_ROLE_xxx` / `TC_UI_USER_xxx`，与功能测试用例表前缀相同但编号含义不同（如 `TC_UI_ROLE_002`）。

**影响**：需求追溯、缺陷关联时易混淆。

**建议**：UI 用例统一改为 `TC_UI_ROLE_001` 格式。

#### UI-ISSUE-005 截图覆盖阶段不全（P2）

**现象**：钩子判断 `rep.when == "call" and rep.failed`。

**影响**：登录失败、测试数据创建失败等 setup 异常没有任何截图；而这类失败在 UI 自动化中占比很高。

**建议**：改为 `if rep.failed`，setup 失败时尽力获取 page（存在则截图，不存在则跳过）。

#### UI-ISSUE-006 截图未进 Allure（P2）

**现象**：`allure.attach(...)` 被注释，截图只落盘到 `reports/`。

**影响**：报告查看者看不到失败现场，需要额外翻目录；报告不完整。

**建议**：取消注释并在 `call` 失败时附加截图；同时保留落盘。

#### UI-ISSUE-007 重复登录（P3）

**现象**：`page` 为 function 级，每条用例新建 context 并重新登录。

**影响**：14 条用例 14 次登录，约 50 秒耗时中占比较大。

**建议**：使用 `storage_state` 复用登录态（session 级 context 或在 page 中注入状态）。注意权衡：状态复用会引入用例间污染风险。

#### UI-ISSUE-008 页面对象不一致（P3）

**现象**：

- `user_page.delete_user()` 删除后不做任何校验（`role_page.delete_role()` 有）
- `user_page.edit_nickname()` 提交后不等弹窗关闭（`role_page.edit_role_name()` 有等待）

**影响**：同类操作行为不一致，失败时表现不同，排查成本增加。

**建议**：统一页面对象的"提交后等待 + 结果校验"约定。

#### UI-ISSUE-009 残留导入与死代码（P3）

**现象**：

- `conftest.py` 顶部导入 `get_captcha` 但未使用（逻辑已移入 `LoginPage`）
- 钩子中 `elif "logged_in_page"` / `elif "user_page"` 分支永远不会执行（`page` 一定在 fixture 依赖闭包中）

**影响**：误导阅读者，增加维护成本。

**建议**：删除未使用导入与冗余分支。

#### UI-ISSUE-010 工程化配置缺失（P3）

**现象**：`pytest.ini` 只有 `testpaths` / `pythonpath` / `addopts`。

**影响**：无法按 smoke/regression 分组执行；单条用例卡死会拖住整轮。

**建议**：增加 marker 与 `timeout`；用例增长后引入 `pytest-xdist` 并发。

#### UI-ISSUE-011 搜索后未等待列表刷新（P2）

**现象**：`search()` 只点击搜索按钮就返回，清理逻辑紧接着用 `get_row(...).count()` 判断数据是否存在，读到的是刷新前的旧表格。角色改名后，旧名对应的角色已不存在，但新角色的「权限字符」`UItest_<旧时间戳>` 包含旧名字的子串，全行 `has_text` 误命中该行 → 点击删除按钮时行已消失，等待 30 秒超时。

**影响**：清理阶段偶发 30 秒超时、测试数据残留；单条用例耗时从 10 秒涨到 37 秒。

**建议**：`search()` 内等待列表接口响应并等加载遮罩消失后再返回；`get_row` 后续可改为按名称列精确匹配，避免跨列子串误命中。

---

## 6. 改进计划

| 阶段 | 问题 | 目标 | 验收方式 |
|------|------|------|----------|
| 第一批 | UI-ISSUE-001、002 | 消除数据残留；断言回归用例层 | 本地连跑两轮，数据库无新增 `test_` 数据；登录失败显示 FAIL |
| 第二批 | UI-ISSUE-003、005、006、011 | 清理可靠；失败证据完整；搜索等待列表刷新 | 构造失败用例，确认 setup 失败也有截图且嵌入 Allure；改名后无残留 |
| 第三批 | UI-ISSUE-004、008、009、010 | 编号规范、页面对象统一、配置完善 | 全量回归通过；`pytest -m smoke` 可执行 |
| 已实施 | UI-ISSUE-007 | 引入 session 级登录态复用（storage_state） | 全量通过；登录次数由 8 次降为 2 次 |

---

## 6.1 修复记录

### 2026-12-09 第一批（P1）

| 问题 | 状态 | 修改内容 | 验证方式 |
|------|------|----------|----------|
| UI-ISSUE-001 新增用例数据泄漏 | ✅ 已修复 | `conftest.py` 新增 `cleanup_role` / `cleanup_user` 两个登记式 fixture；`test_add_role`、`test_add_user` 在提交前登记数据，用例结束（无论成败）自动清理 | 全量 14/14 通过；运行后通过接口查询，当天无新增 `test_` 用户/角色 |
| UI-ISSUE-002 登录断言位置 | ✅ 已修复 | `logged_in_page` 只执行登录动作，移除断言；`test_login_success` 恢复独立断言（URL 跳转 + 菜单可见） | 登录失败将表现为 FAIL 而非 ERROR；全量 14/14 通过 |

> 修复后全量执行：`14 passed in 57.08s`（2026-12-09 17:44）。
> 数据库中 15:34 残留的 `test_` 数据属于修复前的历史运行，不属于本次结果。

### 2026-12-09 第二批（P2）

| 问题 | 状态 | 修改内容 | 验证方式 |
|------|------|----------|----------|
| UI-ISSUE-003 清理键时机 | ✅ 已修复 | `created_role` 维护 `names` 列表，改名后旧名、新名都登记并逐个清理；`test_edit_role_name` 断言通过后再更新 `name` | 改名用例后无残留 |
| UI-ISSUE-005 截图漏 setup | ✅ 已修复 | 钩子改为任意阶段失败都尝试截图；`page` fixture 把页面挂到测试节点，setup 中途失败也能取到；页面已关闭则跳过 | 构造 call/setup 两条故意失败用例，均生成截图 |
| UI-ISSUE-006 截图未进 Allure | ✅ 已修复 | 截图字节同时落盘和 `allure.attach`，标注失败阶段 | `allure-results` 出现 attachment.png，result.json 含"失败截图" |
| UI-ISSUE-011 搜索竞态（修复中发现） | ✅ 已修复 | `search()` 等待 `/system/*/list` 响应并等 `.el-loading-mask` 消失 | 单条用例耗时 37s → 10s，清理无超时警告 |

> 第二批修复后全量执行：`14 passed in 59.49s`（2026-12-09 17:58）。
> 调试期间产生的 4 个角色已按名称精确清理；历史残留仍为修复前的 15:34 两条。

### 2026-12-09 第三批（P3）

| 问题 | 状态 | 修改内容 | 验证方式 |
|------|------|----------|----------|
| UI-ISSUE-004 编号冲突 | ✅ 已修复 | 用例编号统一为 `TC_UI_LOGIN_*` / `TC_UI_ROLE_*` / `TC_UI_USER_*` | `pytest --collect-only` 正常收集 14 条 |
| UI-ISSUE-008 页面对象不一致 | ✅ 已修复 | `user_page` 的删除/修改补齐同步等待；断言统一改为状态断言（列表/字段），不再依赖短暂 toast | 全量通过 |
| UI-ISSUE-009 死代码 | ✅ 已修复 | 移除未使用的 `get_captcha` 导入；钩子冗余分支在第二批重写时已消除 | 全量通过 |
| UI-ISSUE-010 工程化配置 | ✅ 已修复 | `pytest.ini` 增加 `smoke` / `regression` marker 与 `timeout = 300`；引入 `pytest-timeout==2.4.0`；5 条核心用例标记 smoke | `pytest -m smoke` 5 passed；全量 14 passed |

> 第三批修复后全量执行：`14 passed in 63.69s`；冒烟分组 `5 passed in 31.71s`（2026-12-09）。
> 调整说明：修改/删除后的成功提示 toast 只短暂存在，POM 增加等待后常已消失，因此用例改为断言列表状态，避免 flaky。

### 2026-12-09 可选优化（UI-ISSUE-007）

| 问题 | 状态 | 修改内容 | 验证方式 |
|------|------|----------|----------|
| UI-ISSUE-007 重复登录 | ✅ 已实施 | 新增 session 级 `auth_state`：登录一次保存 `storage_state`；`logged_in_page` 复用登录态；登录相关用例仍使用匿名 `page` | 全量 14 passed，耗时 64~68 秒；登录次数由约 8 次降为 2 次 |

> 说明：全量耗时主要花在测试数据准备（每个 CRUD 用例都要建数据），登录复用的时间收益不明显，但减少了验证码读取与重复登录的脆弱点。

---

## 7. 经验总结

### 7.1 做对的地方

- **分层清晰**：用例与定位解耦，页面改版只改 `pages/`
- **等待策略正确**：全项目零 `time.sleep`，靠 `expect` 自动重试
- **定位以 role 为主**：可访问性定位抗 UI 改动，符合用户视角
- **验证码方案稳定**：抓接口 + 读 Redis，不依赖 OCR
- **数据唯一化**：时间戳命名支持反复执行
- **失败有据可查**：截图 + Allure 报告

### 7.2 踩过的坑

- Element UI 中文按钮名带空格（"登 录"）
- 搜索框与弹窗 placeholder 同名导致 strict mode 报错
- `el-select` 只读，必须点击展开再选择
- 弹窗关闭后节点残留，需要基于可访问性定位排除隐藏元素
- 清理键使用会被修改的字段，导致清理失效

### 7.3 待提升

- **数据生命周期**：创建失败时的清理兜底
- **失败证据链**：覆盖 setup 阶段、嵌入报告
- **执行效率**：登录态已复用，后续可优化测试数据准备（如 API 造数）与并发执行
- **覆盖深度**：权限、后端异常、边界值尚未进入 UI 层
- **工程化**：标记分组、超时控制、CI 与本地的一致性

---

## 附录 A：关键指标

| 指标 | 数值 |
|------|------|
| 用例数 | 14 |
| 模块数 | 3 |
| 代码行数 | 约 600 |
| 全量耗时 | 约 50 秒 |
| 定位策略 | role 40 / CSS 8 / placeholder 5 / text 1 |
| 断言数量 | 约 20 处 |
| 已知问题 | 11 项（P1 2 / P2 5 / P3 4），已全部修复（007 为可选优化，已实施） |

## 附录 B：常用命令

```bash
# 列出所有用例（不执行）
pytest --collect-only -q

# 全量执行
pytest

# 只跑冒烟用例（5 条核心流程）
pytest -m smoke

# 只跑回归用例（14 条）
pytest -m regression

# 指定模块
pytest tests/test_role.py -v

# 生成 Allure 报告
pytest --alluredir=./allure-results
allure generate ./allure-results -o ./allure-report --clean

# 硬等待检查（应为空）
grep -rn "time.sleep\|wait_for_timeout" --include="*.py" .
```

## 附录 C：代码落点

| 内容 | 位置 |
|------|------|
| fixture 作用域链 | `conftest.py:14-67` |
| 数据创建与清理 | `conftest.py:71-127` |
| 失败截图钩子 | `conftest.py:186-209` |
| 三个定位坑 | `pages/user_page.py:7-35`、`pages/login_page.py:16` |
| 验证码自动登录 | `pages/login_page.py:33-46`、`utils/captcha.py` |
