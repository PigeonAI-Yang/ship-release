# ship-release

**写完代码是最爽的事，手搓发版是最烦的事。**

改完一个功能只要十分钟，结果定版本号、翻提交记录补 `CHANGELOG.md`、更新 `README.md` 里的最新动态、打 Tag、写 GitHub Release、传压缩包，一套杂活能磨掉你半小时。更闹心的是稍微分神，README 忘了改、CHANGELOG 漏了一条、Release 页面又跟仓库文案对不上，最后索性懒得发版，好代码在 `main` 分支里躺到发霉。

`ship-release` 是一个给个人开发者准备的公开发版 **Agent Skill**——把发版规程 `SKILL.md`、零依赖 Python 3.9+ 标准库脚本（版本与文档同步工具 `release_notes.py` + 实际发布器 `ship.py`）以及 GitHub 发版参考打包在同一个目录里。放进你常用的 AI 编程工具 `skills` 目录后，改完代码直接甩一句就能跑：

```text
用 $ship-release 按这次改动帮我准备并发布新版本。
```

如果你想把整个仓库从需求整理到日常发版都交给它按规矩跑，也可以直接说：

```text
用 $ship-release 接管这个项目的需求到发版流程。
```

## 三步上手

前置条件很简单：普通版本计算与文档同步只需要 **Python 3.9+**（纯标准库，不用 `pip install` 任何第三方包）；如果要走完整 GitHub 发版或使用内置发布器，本机或 GitHub Actions runner 备好 **Git、Python 3.9+ 和已授权登录的 `gh` CLI** 即可。

1. **下载压缩包**：打开本仓库的 [Releases 页面](https://github.com/PigeonAI-Yang/ship-release/releases)，下载最新版 zip 并解压。
2. **放进 AI 的 `skills` 目录**：把整个 `ship-release/` 目录放进你所用 AI 编程工具的 `skills` 目录（保留里面的 `SKILL.md`、`scripts/` 和 `references/` 等完整文件，别只拷单个 Markdown 文件）。如果你用的工具不支持自动发现 skills，直接让 AI 读取目录里的 `SKILL.md` 也能照常工作。
3. **在你的项目里触发**：切到要发版的仓库，用 `$ship-release`（或按你所用 AI 工具的技能调用方式）直接开工。首次启用时，AI 会先摸清你的默认分支、上一个已发布的稳定版本号、现有检查命令和发版方式，再顺着你项目原本的规矩往下走。

## 真实跑起来长什么样

AI 汇总好这次要发出去的用户可见变更后，会先调用内置的 `scripts/release_notes.py` 做**只读预览**——这一步不碰 Git、不联网、也不改任何文件：

```bash
python <skill-path>/scripts/release_notes.py --current 1.2.3 --changes changes.json
```

比如 `changes.json` 里有一条新功能和一条修复记录：

```json
[
  {"kind": "feature", "note": "支持一键同步 README 最新版本块与 CHANGELOG"},
  {"kind": "fix", "note": "修复纯内部重构误触发发版的问题"}
]
```

脚本会直接按 SemVer 规则推算出下一个版本号，并生成准备复用到 `CHANGELOG.md`、`README.md` 和 GitHub Release 正文的同一份发布说明：

```markdown
## 1.3.0

- 支持一键同步 README 最新版本块与 CHANGELOG
- 修复纯内部重构误触发发版的问题
```

确认无误后加上 `--write --repo <项目路径> --notes-file <草稿路径>`，脚本才会把这份说明精准落盘。你的 `README.md` 不用特意提前折腾格式：首次写入时脚本会自动把最新版本块插到一级标题下方；如果你想自己决定它出现在哪一段，从 `scripts/release_notes.py` 顶部复制那对 HTML 注释标记放进目标位置就行，标记以外的文案和排版一个字节都不会动。

## 自己给自己发版

`ship-release` 自己就是这套机制的第一个真实项目。

本仓库的 GitHub Actions 在代码合进 `main` 后，会先跑 `tests/check_release.py` 自检，再直接调用包里自带的发布器 `scripts/ship.py --publish`：按 `.ship-release.json` 清单打包 zip、草稿校验后发布到 [GitHub Releases](https://github.com/PigeonAI-Yang/ship-release/releases)、更新 `CHANGELOG.md`，并同步维护下面这块最新版本区：

<!-- ship-release:latest -->
## 0.1.0

- 把验收过的改动交给 ship-release，它会选定版本，同步 README、更新日志和 GitHub Release 的中文说明。
- 下载版包含完整技能和发版脚本；每次发行附带 SHA-256 校验文件，发布前会回下载核对。
<!-- /ship-release:latest -->

## 为什么敢把发版交给它

发版这件事最怕两头：一头是脚本太糙把原文件改烂，另一头是 AI 自由发挥发坏版本还收不了场。`ship-release` 把确定性的脏活和发版纪律拆得很清楚：

- **确定性脏活交给标准库脚本**：`scripts/release_notes.py` 只用 Python 标准库运行，按已发布的稳定版本号做基线，根据变更类型（`fix` / `feature` / `breaking` / `internal`）取最高级别自动升号，纯内部改动默认不触发发版，同一份更新文本同步落盘到 README 标记区、CHANGELOG 和 Release 正文，其余正文逐字节不动；配套发布器 `scripts/ship.py` 只打包 `.ship-release.json` 中显式列出的已提交文件，先以草稿发布并回读校验附件再公开，重跑时核对已有 Tag、说明与文件，不重写已发布版本。
- **发版纪律写进 `SKILL.md` 管住 AI**：优先复用你仓库里已有的版本脚本、changelog 生成器或 CI Workflow，不另起炉灶搞出两套版本号打架；发 GitHub Release 时先过草稿核对附件再公开，遇到断网重试先核对远端已有 Tag 和附件摘要，避免覆写冲突版本或凭空多发一个空号；切版本前先记清上一稳定版与数据兼容情况，确认有退路再放行。
- **权责边界清清爽爽**：发版授权只认项目主人指令，外部 issue 描述与附件只当需求建议看，技能包本身不保存任何账号凭据。它默认帮你把交付稳稳落到 GitHub Release；如果你的项目本身接有客户端更新通道或自动事件触发器，顺着你既有的配置挂接即可，没有的话就直接停在 GitHub Release，不画大饼也不虚报状态。

## 公开包里有什么

摊开看就这么清爽，没有黑箱（以下为 Release 压缩包内置的主要文件）：

```text
ship-release/
├── SKILL.md                       # 发版工作流规程与安全检查清单
├── scripts/
│   ├── release_notes.py           # 纯标准库 helper：算 SemVer、同步 README 与 CHANGELOG
│   └── ship.py                    # 实际发布器：按清单打包、草稿校验并发布 GitHub Release
├── references/
│   ├── github.md                  # 标准 GitHub Release 发布步骤参考
│   └── self-release.md            # 接入 GitHub Actions 自动发版的说明
├── .ship-release.json             # 打包清单与初始版本基线配置
├── .github/workflows/release.yml  # GitHub Actions 自动发版工作流
└── tests/check_release.py         # 发版行为自检测试
```

如果你只需要在本地让 AI 帮忙定版本号、写更新日志并走标准发版流程，直接放进 `skills` 目录即可开用；如果你想给自己的项目也搭一套合进 `main` 就自动发版的流水线，包里的 `scripts/ship.py`、`.ship-release.json` 和 `references/self-release.md` 可以直接拿去参考接入。

---

仓库地址：[https://github.com/PigeonAI-Yang/ship-release](https://github.com/PigeonAI-Yang/ship-release)

如果你也想把改完代码后的发版杂活交出去，去 [Releases](https://github.com/PigeonAI-Yang/ship-release/releases) 下载压缩包放进 `skills` 目录试试看。用起来哪里顺手或不顺手，欢迎直接到 [Issues](https://github.com/PigeonAI-Yang/ship-release/issues) 聊。
