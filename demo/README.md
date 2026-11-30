# BT-1 walkthrough

[Play the local 1080p recording](bt1-demo.mp4). The five VHS tapes frame the same
sections as the [submission script](../SUBMISSION.md). The terminal captures
come from the live MCP client, SDK scanner, Docker fixture, generated subnet
example and saved benchmark. The Docker sequences summarize the live outputs
with waits condensed and paths and hotkey inputs shown as placeholders.

Run from the repository root after installing `.[test]`. Start Docker first.

```sh
python demo/walkthrough.py verify
python demo/build.py
```

The video build uses VHS, ffmpeg, ffprobe and macOS `say`. Native VHS requires
ttyd and its own browser prerequisites. Use `python demo/build.py --docker-vhs`
to render with the official VHS image. [VHS installation](https://github.com/charmbracelet/vhs)
