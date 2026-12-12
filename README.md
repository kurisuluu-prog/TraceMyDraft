# TraceMyDraft

**和 Agent 聊天写小说，随时翻回那个改变故事的瞬间。**

[English](README.en.md) · [虚构演示](examples/demo.html) · [Agent 入口](AGENTS.md) · [升级与限制](workflows/升级与兼容.md) · [更新记录](CHANGELOG.md) · [隐私说明](SECURITY.md) · [MIT](LICENSE)

> 「别叫爸了。她等了七年，总该有点怨气。」
>
> 第二稿写成了「还买单程的？」后来作者又说「她还是想让他回来的，别动其他地方。」
>
> 第三稿只改了这一句。「这回，买往返的吧。」

TraceMyDraft 给能操作本地文件的 Agent 提供一套中文小说创作流程。你用自然语言说想法和读后感，Agent 负责试写、保存、整理设定与审读。你能回看每份草稿、当时讨论过的选项和最后改主意的原因。

![白沙渡的版本对照。左稿问单程，右稿改为往返，其余正文保持不变。](docs/assets/compare.png)

## 一分钟看懂

下载本仓库的 ZIP，解压后双击 **`examples/demo.html`**。在浏览器中查看《白沙渡》的三版试读，不用安装 Python，不用账号或密钥。《白沙渡》的故事与交流由 AI 生成，人物、对话与时间均为虚构。页面可以离线使用。

- **阅读** 可以切回最初一稿，换字号或夜读。
- **版本对照** 可以选择两版，在「显示全文」和「只看改动」之间切换。
- **创作轨迹** 可以选择「想法转向」或「曾经的备选」，找回搁置的结尾。
- **审读** 可以从段号跳回原句。编辑与采纳仍在 Agent 对话里进行。

<details>
<summary>查看「想法转向」截图</summary>

![作者决定保留一句挽留。讨论、当时的理由与关联稿件在同一处。](docs/assets/trail.png)

</details>

## 开始自己的书

1. 准备 **Python 3.12** 和一个能在本地读写文件、执行命令的 Agent，例如 Codex 或 Qoder。只需 Python 标准库。浏览器演示本身不会生成小说。
2. 单独解压一份作为创作目录，在 Agent 中打开包含 `AGENTS.md` 的文件夹。首次使用前了解客户端会把哪些内容传给模型。
3. 复制下面这句话或直接描述自己的画面。书名、资料和文件交给 Agent 整理。

> 先读 AGENTS.md 和 README.md，按这里的流程帮我开一本新书。夜班邮差收到一封自己明天才会写的信。先保存一段试读，不要定稿，不调用额外的云端服务。写完打开书架。

以后只要说「第二段听着像在解释，给我两个方向」「只换她最后一句台词」「把上一次放弃的结尾找回来」。如果不想留下某轮交流，可以说「这段别记」。操作会保留必要的作品数据，客户端自己的聊天记录由其设置决定。

Windows 双击根目录的 **打开作者书架.cmd**。其他环境可让 Agent 执行 `python tools/bookshelf.py --with-trail --open`。书架是只读快照，改稿后再次打开即可刷新。

## 作品和费用

| 你关心的事 | 工具怎样处理 |
| --- | --- |
| 谁动笔 | 默认由当前 Agent 写。只有明确要求时才单独使用[云端代写](workflows/云端代写.md)。Agent 自身和外接 API 都可能收费。 |
| 什么时候定稿 | 讨论、试写、采纳与定稿分别处理。只让 Agent 试写时，旧稿和定稿都保留。 |
| 换个 Agent | 在相同目录里读进度，或制作[私密交接包](workflows/恢复与交接.md)。交接包仍含私稿，默认省略交流轨迹。 |
| 哪些能分享 | 请让 Agent 单独导出定稿阅读页或读者包，再亲自检查。作者书架、交接包及整个工作目录都可能带有隐私。 |

`projects/` 存书，`author/` 存跨书偏好，`output/` 存快照与导出文件。它们在本地明文保存，默认被 Git 忽略。**请另做私密备份。** 不要把创作目录整体压缩上传。当前 Agent 可能使用远端模型，敏感资料请先查阅 [安全与隐私](SECURITY.md)。

## 交给 Agent

1. 先读 [AGENTS.md](AGENTS.md) 和 [创作流程](workflows/创作.md)。在仓库根目录运行 `python tools/check_state.py`。新目录会返回空作品列表。仅一部作品时直接接续，有多部时按作者所说的标题选择。
2. 核对实际编号、进度和可用授权。只读本场需要的资料。新作先给可读内容，作者允许保存后用 [操作手册](workflows/保存与版本.md) 建书。没有本地工具权限时说明哪些内容尚未保存。
3. 按需查看 [工具命令](workflows/工具.md) · [创作轨迹](workflows/创作轨迹.md) · [偏好与长篇规划](workflows/偏好与长篇规划.md) · [写作与审读](workflows/写作与审读.md) · [模板清单](prompts/INDEX.md)。
4. 若要开发或验证，见 [贡献指南](CONTRIBUTING.md)。运行 `python tools/verify_prompts.py` 和 `python -m unittest discover -s tests`。测试使用隔离临时目录，云端响应由本地模拟。

## 当前边界与许可

**1.2.0-beta.1** 以中文创作、单人协作、Windows 和 Python 3.12 为主要验证环境。暂不支持多人同时写同一本书。不同客户端执行工作流的能力会有差异。Agent 仍可能理解错误，请在定稿和发送材料前核对。

程序与文档开发使用了 Codex 和 Qoder 等 AI 工具。新增程序、文档和虚构示例采用 [MIT](LICENSE)。22 份写作模板来自 [Show Me The Story v4.1.0](https://github.com/Nigh/show-me-the-story/releases/tag/v4.1.0)，保留原作者的 [MIT 许可](LICENSES/show-me-the-story-MIT.txt)。详见 [第三方声明](THIRD_PARTY_NOTICES.md) 和 [设计参考](workflows/参考与升级.md)。本项目独立维护。作者自己的小说和聊天不会因为使用本工具而自动开源。
