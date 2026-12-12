# TraceMyDraft

[中文指南](README.md) · [Privacy](SECURITY.md) · [License](LICENSE)

A Chinese-first fiction workspace for file-capable AI agents. Describe a scene in conversation. The agent saves drafts, records your stated reasons for changes, and keeps accepted text separate from experiments. A local, read-only bookshelf lets you compare versions and jump from editorial notes to the original paragraph.

## Try it

Extract the downloaded repository. Open **`examples/demo.html`** in a browser. The AI-generated fictional ferry story, three drafts and editorial discussion are included in one offline file. No Python, account, service or key is required for the demo. The interface and sample story are in Chinese.

## Write

Use Python 3.12 and a trusted agent with local file and command access. Open a separate working copy in the agent, then try this message.

> Read AGENTS.md and README.md. Start a new story about a postal worker who receives tomorrow's letter. Save a short sample only. Do not finalize or call an additional writing API. Open the bookshelf when ready.

The agent should run `python tools/check_state.py` before writing. Ask it to refresh the shelf after changes, or run `python tools/bookshelf.py --with-trail --open`. Windows users can double-click `打开作者书架.cmd`. The shelf is a snapshot. Discuss edits in your agent client.

## Privacy and limits

Drafts, preferences and generated pages are plain local files. Back them up privately. Your agent may transmit context to its model provider. Optional writing services need separate authorization and can incur fees. A private handoff contains unpublished material even when dialogue history is omitted. Only share reviewed, final-only reader exports.

Beta with Windows and Python 3.12 as the primary verification environment. One writer per book at a time. Runtime and tests use the Python standard library. See [contributing](CONTRIBUTING.md) for offline checks.

Before upgrading, back up the entire writing folder, including hidden files. Unpack the new version in a separate directory. Check its migration instructions before moving any work. See the [upgrade guide](workflows/升级与兼容.md) and [changelog](CHANGELOG.md) in Chinese.

## License

Development and documentation used AI assistance from Codex and Qoder. The code, documentation and fictional example are distributed under [MIT](LICENSE). The 22 upstream prompt templates retain their [original MIT notice](LICENSES/show-me-the-story-MIT.txt). See [third-party notices](THIRD_PARTY_NOTICES.md). The software license does not apply to your personal writing or conversations.
