"""Render the five VHS scenes and stitch a 165-second narrated MP4."""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent
ROOT = DEMO.parent
WORK = ROOT / ".cache" / "demo" / "vhs-work"
IMAGE = "ghcr.io/charmbracelet/vhs:v0.12.1"
SCENES = (
    ("legacy", 20, "This validator was written for Bittensor version ten. "
     "Its constructor takes a config object, its metagraph is read from the client directly, "
     "and the weights method takes a wallet. The lines still look plausible to a coding assistant. "
     "B T eleven dev M C P shows where the old interface is still in use."),
    ("mcp", 35, "Here we call the actual M C P server over standard input and output. "
     "It follows the validator's client inside the class and reports five findings with line numbers. "
     "The migration rule points to Set Weights. The API lookup reads the schema from the installed "
     "Bittensor eleven point three point seven wheel, so we can see that the new intent takes separate "
     "lists for U I Ds and weights. You can use the same tools in a coding editor or export findings "
     "from the command line into code scanning."),
    ("network", 45, "Next, we test against the official Subtensor Docker image. This terminal excerpt "
     "comes from a fresh run, with the waits condensed. The node listens on the local machine. "
     "Dev Alice funds the fixture wallets. The runtime allocates the subnet identifier, then the tool "
     "activates the subnet and registers the validator and miner. We inspect the metagraph to verify "
     "that the owner, validator and miner are present at U I Ds zero, one and two. Each run creates "
     "its own isolated fixture. The walkthrough cleans it up once the checks finish."),
    ("scoring", 33, "The migrated version clears all five findings in this fixture. "
     "The scaffold creates a miner, validator, weights preview and tests. The miner checks its "
     "registration and answers an H T T P challenge on localhost. The validator finds it in the "
     "metagraph and returns a score of one. The weights preview stops before signing. "
     "The migrated validator also runs against the chain, and the generated tests pass."),
    ("benchmark", 32, "We ran a paired comparison on one local model with twenty eight migration tasks. "
     "The first arm received the task alone. The second received results fetched from the same "
     "M C P server shown earlier. One out of twenty eight answers met the pinned API contract without context, "
     "and twenty seven did with it. All nine localnet backed contracts matched. "
     "The rubric and per case answers are available in the repository. Run the scanner on your "
     "own checkout, or use the single walkthrough command to reproduce the live fixture demo."),
)


def run(*argv, cwd=ROOT):
    return subprocess.run(argv, cwd=cwd, check=True)


def duration(path):
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path], text=True,
    ))


def build(docker_vhs, reuse_capture):
    WORK.mkdir(parents=True, exist_ok=True)
    if not reuse_capture:
        run(sys.executable, "demo/walkthrough.py", "record")
    for scene, _, _ in SCENES:
        target = WORK / f"{scene}.txt"
        with target.open("w", encoding="utf-8") as out:
            subprocess.run([sys.executable, "demo/walkthrough.py", scene],
                           cwd=ROOT, stdout=out, check=True)

    for index, (scene, seconds, narration) in enumerate(SCENES, 1):
        tape = f"{index:02d}-{scene}.tape"
        shutil.copyfile(DEMO / tape, WORK / tape)
        if docker_vhs:
            run("docker", "run", "--rm", "--network", "none",
                "-v", f"{WORK}:/vhs", "-w", "/vhs", IMAGE, tape)
        else:
            run("vhs", tape, cwd=WORK)
        encode_scene(scene, seconds, narration)
    stitch()


def encode_scene(scene, seconds, narration):
    raw = WORK / f"{scene}.mp4"
    voice = WORK / f"{scene}.aiff"
    run("say", "-v", "Samantha", "-r", "162", "-o", voice, narration)
    if duration(voice) > seconds - 0.4:
        raise ValueError(f"Narration overran {scene}: {duration(voice):.2f}s")
    run("ffmpeg", "-v", "error", "-y", "-i", raw, "-i", voice,
        "-vf", f"fps=30,tpad=stop_mode=clone:stop_duration={seconds},format=yuv420p",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=7,apad",
        "-c:v", "libx264", "-preset", "fast", "-crf", "19",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-t", str(seconds),
        WORK / f"{scene}-final.mp4")


def stitch():
    listing = WORK / "concat.txt"
    listing.write_text("".join(f"file '{scene}-final.mp4'\n" for scene, _, _ in SCENES))
    temp = WORK / "bt1-demo.mp4"
    run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
        "-i", listing, "-c", "copy", "-movflags", "+faststart", temp)
    os.replace(temp, DEMO / "bt1-demo.mp4")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--docker-vhs", action="store_true",
                        help="Run official VHS image with the capture directory mounted.")
    parser.add_argument("--reuse-capture", action="store_true", help="Reuse the latest live fixture transcript.")
    options = parser.parse_args()
    build(options.docker_vhs, options.reuse_capture)
