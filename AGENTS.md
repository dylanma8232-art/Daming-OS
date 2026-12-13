# 迭代交付

- 每轮迭代完成后更新 CHANGELOG.md 和 GitHub Releases。合并到 main 后仍需发布并核对 Release。
- README.md、README.zh-CN.md、README_EN.md 同步描述通用功能、使用条件和限制。具体项目版本号及历次验收数据放在发布说明与验收报告中。
- 发布前对齐 setup.py、daming_os/__init__.py、.muse-plugin/plugin.json 和安装示例。检查上次正式标签以来的全部改动，逐轮写明功能、迁移步骤、模拟与真机验证范围。
- 等待 main 的 CI 通过，为已验收提交创建新标签并发布 GitHub Release。核对公开 Releases 列表、标签指向和发布正文，交付链接。避免移动已有发布标签。
