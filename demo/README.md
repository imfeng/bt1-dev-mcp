# BT-1 walkthrough

[Play the published SDK 11.3.7 recording](bt1-demo.mp4). The next recording
is on hold until the improvement round lands. The
[draft scene outline](../SUBMISSION.md#draft-recording-outline) gives the
planned order and the evidence to capture.

## Existing recording pipeline

[walkthrough.py](walkthrough.py) runs the SDK scanner, MCP calls, and the
disposable Docker localnet with the generated miner, validator, and weights
preview. In record mode it saves the localnet and scoring transcripts under
`.cache/demo/`. The benchmark scene reads the repository's saved benchmark
JSON. [build.py](build.py) renders the terminal scenes with the numbered VHS
tapes in this directory, narrates each scene, and replaces `demo/bt1-demo.mp4`
with the stitched result.

From the repository root, with Docker running and the project's test
dependencies installed, use the following commands when the recording resumes.

```sh
python demo/walkthrough.py verify
python demo/build.py --docker-vhs
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate,sample_rate,channels -of json demo/bt1-demo.mp4
```

`build.py` invokes `python demo/walkthrough.py record` to capture a fresh
fixture. The optional `--reuse-capture` flag uses the latest localnet and
scoring transcripts. For the final recording, capture against the approved
revision. Update the scene commands and the narration in `SCENES` before
rendering.

- **Recorder.** The Docker build uses `ghcr.io/charmbracelet/vhs:v0.12.1`.
  Each tape captures a 1920×1080 terminal at 15 fps with 30-point monospace
  text, Catppuccin Mocha, 48-pixel padding, 26-pixel margins, and a fixed prompt.
  The native VHS option requires `ttyd` and VHS's browser prerequisites.
  [VHS installation](https://github.com/charmbracelet/vhs)
- **Narration.** The narration source is the `SCENES` tuple in
  [build.py](build.py). Use the same macOS system TTS voice and speed
  (`say -v Samantha -r 162`). The spoken audio comes from the system's
  synthetic voice.
- **Encoding.** FFmpeg pads each scene and normalizes narration to −16 LUFS.
  The joined MP4 uses H.264 at 30 fps with stereo AAC at 48 kHz and fast-start
  metadata. The existing checked-in video measures 165.021 seconds at
  1920×1080.

## Capture and review the next cut

1. Run the approved commands live and render their output or summaries derived
   from the captured results. Show the working editor configuration and
   actual tool discovery. Record the pinned SDK version once on screen.
2. Keep the presentation below three minutes. Preserve the tracked original
   video as `demo/bt1-demo-sdk-11.3.7.mp4` before replacing `demo/bt1-demo.mp4`.
3. Probe the finished MP4 and sample it every ten seconds and at each scene
   transition. Check the sampled frames for readability and for IPs,
   identifiable home paths, emails, keys, and unrelated windows. If any
   private data appears, correct the capture and render again. Save the final
   media properties and frame-review result with the run evidence.

```sh
mkdir -p .cache/demo/review
ffmpeg -v error -i demo/bt1-demo.mp4 -vf 'fps=1/10' .cache/demo/review/frame-%03d.png
```
