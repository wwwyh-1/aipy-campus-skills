<div align="center">

# 🎓 AiPy Campus Skills

### 校园智能技能集合 · AI Skills for University Life

把高校学习、考试、升学、求职与校园活动沉淀为可复用的 AI 工作流。<br>
Reusable and evidence-aware AI workflows for study, exams, careers, and campus life.

[![Skills](https://img.shields.io/badge/AI%20Skills-18-6C63FF)](#技能目录--skill-catalog)
[![AiPy](https://img.shields.io/badge/Platform-AiPy-1677FF)](#在-aipy-中使用--using-with-aipy)
[![Python](https://img.shields.io/badge/Scripts-Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Language](https://img.shields.io/badge/Language-Chinese-EA4335)](#技能目录--skill-catalog)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)

</div>

---

## 项目简介 · Overview

AiPy Campus Skills 是一套面向高校学生的 AI Skills 集合，目前包含 **18 个可在 AiPy 中使用的技能包**，覆盖求职就业、升学规划、课程科研、校园活动、语言考试和职业资格考试。

每个 Skill 不只是一段提示词，而是一套完整的任务协议：它定义触发条件、输入要求、执行步骤、证据边界、状态记录、异常处理和输出格式，并通过参考规则与 Python 脚本提供可复用的分析能力。

AiPy Campus Skills is a collection of 18 production-oriented workflows for university students. Each skill goes beyond a single prompt: it defines routing rules, input contracts, execution stages, evidence boundaries, state transitions, failure handling, and output protocols, supported by reusable references and Python utilities.

## 技能目录 · Skill Catalog

### 💼 求职与就业 · Career

| Skill | 中文名称 | 核心能力 |
|---|---|---|
| [`ai-interview-simulator`](./ai-interview-simulator/) | AI 面试模拟助手 | 简历/JD解析、多轮追问、逐题评分、矛盾回扣与训练计划 |
| [`campus-recruitment-intelligence`](./campus-recruitment-intelligence/) | 校园招聘情报助手 | 招聘信息提取、跨文件去重、截止预警、岗位适配与投递排序 |
| [`resume-internship-copilot`](./resume-internship-copilot/) | 简历与实习求职助手 | JD匹配、ATS关键词、经历优化、证据校验与面试风险检查 |

### 🎯 升学与发展 · Postgraduate Pathways

| Skill | 中文名称 | 核心能力 |
|---|---|---|
| [`postgraduate-school-strategy`](./postgraduate-school-strategy/) | 考研择校与备考助手 | 院校核验、冲稳保梯队、分数预算、计划调参与复试准备 |
| [`postgraduate-retest-simulator`](./postgraduate-retest-simulator/) | 考研复试模拟助手 | 英语、专业课、项目和压力面试，自适应追问与复盘 |
| [`postgraduate-recommendation-materials`](./postgraduate-recommendation-materials/) | 保研材料助手 | 个人陈述、研究计划、导师联系、证据护照和材料一致性 |
| [`top-up-exam-planner`](./top-up-exam-planner/) | 专升本备考规划助手 | 省份口径、目标分差、阶段计划、错因诊断和遗忘复测 |

### 📚 课程、科研与校园活动 · Study & Campus

| Skill | 中文名称 | 核心能力 |
|---|---|---|
| [`course-research-scholar`](./course-research-scholar/) | 课程学习与论文科研助手 | 教材整理、题库生成、文献比较、综述框架和引用防幻觉 |
| [`university-competition-copilot`](./university-competition-copilot/) | 大学生竞赛助手 | 赛道判断、申报书、商业计划、路演答辩和评审审计 |
| [`campus-writing-speaking-studio`](./campus-writing-speaking-studio/) | 校园文书与演讲助手 | 策划、通知、总结、演讲、主持和跨稿件一致性检查 |

### 🌍 语言与表达 · Language

| Skill | 中文名称 | 核心能力 |
|---|---|---|
| [`四六级备考助手`](./四六级备考助手/) | 四六级备考助手 | 能力雷达、听说读写训练、错题DNA和延迟复测 |
| [`考研英语助手`](./考研英语助手/) | 考研英语助手 | 长难句、阅读定位、作文批改、错因画像和阶段规划 |
| [`雅思托福备考助手`](./雅思托福备考助手/) | 雅思托福备考助手 | 目标分规划、口语模拟、写作诊断和分项训练 |
| [`普通话口语训练助手`](./普通话口语训练助手/) | 普通话口语训练助手 | 错音图谱、最小对立组、语流训练和PSC模拟 |

### 🧾 职业与能力考试 · Professional Exams

| Skill | 中文名称 | 核心能力 |
|---|---|---|
| [`教师资格证备考助手`](./教师资格证备考助手/) | 教师资格证备考助手 | 笔试考点、材料分析、作文、结构化面试和试讲答辩 |
| [`计算机二级备考助手`](./计算机二级备考助手/) | 计算机二级备考助手 | Office/WPS/Python/C训练、操作题判卷与错因复现 |
| [`会计考试备考助手`](./会计考试备考助手/) | 会计考试备考助手 | 初会/CPA资料整理、分录、计算题、错题账户和复测 |
| [`legal-qualification-exam-coach`](./legal-qualification-exam-coach/) | 法律职业资格考试助手 | 法条定位、案例涵摄、争点分析、主客观题和错因库 |

## 统一设计 · Design System

18 个 Skills 共享一套工程化设计理念：

```mermaid
flowchart LR
    A[User Intent / Files] --> B[Skill Routing]
    B --> C[Input & Evidence Parsing]
    C --> D[Domain Workflow]
    D --> E[Validation Gates]
    E --> F[Structured Output]
    F --> G[State / Review Queue]
    G --> D
```

### 1. 证据优先 · Evidence First

- 从用户材料、规则文件和可信来源中提取可追溯证据。
- 区分事实、推断、建议和待确认信息。
- 对日期、数字、身份、成绩、项目角色和引用进行一致性检查。
- 证据不足时明确说明，不将合理猜测包装为事实。

### 2. 闭环训练 · Closed-loop Learning

- 将每次练习转化为能力画像、错因指纹或风险档案。
- 通过复测队列、难度调节和阶段计划形成持续训练。
- 不只给答案，同时记录“为什么错、如何改、何时复测”。

### 3. 状态化工作流 · Stateful Workflow

- 把复杂任务拆分为诊断、规划、执行、校验和复盘阶段。
- 维护用户目标、约束、进度和历史表现。
- 支持文件解析、连续追问、多版本材料和任务恢复。

### 4. 可审计输出 · Auditable Output

- 使用固定字段、表格、评分卡、报告和行动清单。
- 标记来源坐标、版本差异和潜在冲突。
- 将关键结论与其证据或评分依据绑定。

## Skill 结构 · Package Structure

每个目录都是一个可以独立维护的 Skill 包：

```text
skill-name/
├── SKILL.md        # Trigger rules, workflow, boundaries and output protocol
├── references/     # Domain rules, rubrics and reusable knowledge
└── scripts/        # Validation, analysis or report-generation utilities
```

示例：

```text
resume-internship-copilot/
├── SKILL.md
├── references/
│   ├── evidence_rules.md
│   ├── jd_matching.md
│   └── output_templates.md
└── scripts/
    └── resume_copilot.py
```

## 在 AiPy 中使用 · Using with AiPy

### 方式一：安装单个 Skill

将目标 Skill 目录复制到 AiPy 的 Skills 或扩展目录中，然后重启或刷新 AiPy：

```text
AiPy skills directory/
└── resume-internship-copilot/
    ├── SKILL.md
    ├── references/
    └── scripts/
```

### 方式二：安装完整集合

```bash
git clone https://github.com/wwwyh-1/aipy-campus-skills.git
```

将仓库中所需的 Skill 目录复制到 AiPy 对应目录。不同 AiPy 版本的扩展路径可能不同，请以本地产品配置为准。

### 调用示例 · Example Prompts

```text
请根据我的简历和岗位JD进行一次AI应用开发岗位模拟面试。

整理这些校招通知，去重后按截止风险和岗位匹配度排序。

我准备报考计算机专业研究生，请帮我建立冲刺、稳妥和保底院校梯队。

批改这篇英语六级作文，并为我安排一周的针对性复测。

根据挑战杯评审指标审计我的项目申报书，并模拟评委追问。
```

## 文件处理能力 · File-aware Workflows

多个 Skills 支持解析以下材料：

```text
PDF · DOCX · TXT · Markdown · RTF
Resume · Job Description · Lecture Notes · Research Papers
Recruitment Notices · Application Materials · Competition Rules
```

具体支持范围以各 Skill 的 `SKILL.md` 为准。

## 开发与校验 · Development

每个 Skill 的 `SKILL.md` 顶部包含 YAML 元数据：

```yaml
---
name: resume-internship-copilot
description: 面向实习、校招和社招早期候选人的证据驱动简历与求职助手……
---
```

新增或修改 Skill 时建议检查：

1. `name` 是否唯一、稳定且与目录定位一致。
2. `description` 是否包含明确的触发场景。
3. 工作流是否给出输入不足、证据冲突和异常处理方式。
4. 输出格式是否可以复用和验证。
5. 脚本是否避免硬编码本机路径、密钥及用户数据。
6. 欢迎协议、任务响应和结束协议是否与 AiPy 运行机制一致。

## 仓库范围与隐私 · Repository Scope

本仓库只包含 Skill 定义、通用参考规则和辅助脚本，不包含：

- 用户简历、成绩、错题、录音或申请材料
- 招聘通知、论文全文和受版权保护的课程资料
- API Key、本地配置、日志或运行状态
- AiPy 产品本体或第三方闭源组件

使用文件解析功能时，请确保对输入材料拥有合法使用权限，并在处理个人信息前完成必要的脱敏。

## License

Released under the [MIT License](./LICENSE).

---

<div align="center">

Built for evidence-aware, stateful, and reusable AI workflows in university life.

</div>

