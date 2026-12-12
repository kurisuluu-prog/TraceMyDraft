# 参与 TraceMyDraft

欢迎用中文或英文反馈。请先看 [安全与隐私](SECURITY.md)，使用虚构的最短例子描述操作、预期和结果。不要附上私人工作区或真实聊天截图。

1. 用干净的代码副本开发。执行 `python tools/verify_prompts.py` 和 `python -m unittest discover -s tests`。Python 3.12 的标准库即可运行测试。
2. 修改保存、导出、轨迹或云端调用时，补上相关测试。使用临时目录和模拟响应。测试不应联网、读取真实凭据或改动作者作品。
3. 修改阅读页后运行 `python tools/demo.py --write` 更新虚构演示，并在浏览器里检查阅读、版本对照、创作轨迹和审读。
4. 若增加发行文件，同时维护 `tools/export_bundle.py` 和 `tools/package_release.py` 的文件清单。确需更换截图时，先核对不含私人书稿和路径，再更新 PREVIEWS 中的 SHA-256。提交前检查 Git 变更与许可来源。暂存后可用 `python tools/package_release.py --check --index` 将发行清单与 Git 对照，省略 `--check` 会在 `output/` 中生成全新的本地 ZIP。

请仅提交有权按本项目 MIT 许可发布的内容。第三方材料请注明来源和许可，保留必要声明。谢谢。
