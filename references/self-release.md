# 使用 GitHub 自动发版

本仓库将通过验收的改动作为发行输入：在同一次合并中添加 `.release/changes/<唯一名称>.json`，内容是变动数组。例：`[{"kind":"fix","note":"修复窗口关闭后仍显示下载中的问题"}]`。由完成验收的 AI 填写；用户只需要提需求。已有记录不可覆盖。仅在可信的 main 上运行发行，不执行 Issue 文本。

运行 `python scripts/ship.py` 预览。GitHub Actions 使用相同入口加 `--publish`。它按上次版本及此次改动选择主、次或修订版本，把同一段说明写进 README 的标记区、CHANGELOG 和 Release。它只打包配置清单内的已提交文件，先从草稿下载并校验附件，再公开发布。重跑核对同一标签、说明和文件，不重写已发布版本。

其他项目可先使用技能的定版和日志功能。使用本仓库的 GitHub 发行入口还需要：Git、Python 3.9+、已获授权的 GitHub CLI、main 分支、两个 README 标记、发行脚本和项目自己的 `.ship-release.json`。已有版本的新接入项目把 `initial_baseline` 设为最近已发布稳定版本。包清单必须显式列出可公开的文件。项目自己的测试应在调用发行入口前通过。受保护分支请用项目获准的发行身份或发行 PR，不要降低原有保护。

取回上一版技能：在 Releases 选旧版本，下载 ZIP 和对应 SHA-256；先备份现用技能目录，核对摘要后用旧包替换。已发布标签保持不变。订阅新版本可使用 GitHub 的 Watch → Custom → Releases。技能本身不会替其他软件安装更新，也不自带常驻的 Issue 开发代理。
