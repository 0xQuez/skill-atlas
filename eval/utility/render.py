"""Render design-category outputs (HTML) to screenshots so a human can see what a skill actually produced.

    python -m eval.utility.render [eval/utility/config.json]

Writes run/html/<task>/<arm>.html and run/shots/<task>/<arm>.jpg (1280px wide viewport, downscaled to 640px JPEG
so the evidence is small enough to commit). Idempotent: existing screenshots are skipped.
"""
from __future__ import annotations
import glob, json, os, re, subprocess, sys, tempfile
from PIL import Image
from .harness import load

CHROME = os.environ.get("CHROME", "/usr/bin/google-chrome")


def extract_html(text: str) -> str | None:
    m = re.search(r"\x60\x60\x60(?:html)?\s*\n(.*?)\x60\x60\x60", text, re.S | re.I)
    body = m.group(1) if m else text
    i = body.lower().find("<!doctype")
    if i < 0:
        i = body.lower().find("<html")
    return body[i:].strip() if i >= 0 else None


def shoot(html_path: str, jpg_path: str, width=1280, height=2000):
    with tempfile.TemporaryDirectory() as td:
        png = os.path.join(td, "s.png")
        subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                        "--virtual-time-budget=3000", f"--window-size={width},{height}", f"--screenshot={png}",
                        "file://" + os.path.abspath(html_path)], check=True, capture_output=True, timeout=90)
        im = Image.open(png).convert("RGB")
        im = im.resize((width // 2, height // 2))
        im.save(jpg_path, "JPEG", quality=70, optimize=True)


def main(argv=None):
    argv = argv or sys.argv[1:]
    cfg, tasks, _ = load(argv[0] if argv else "eval/utility/config.json")
    out = cfg["out_dir"]
    cats = [c for c, s in tasks.items() if s.get("artifact") == "html"]
    done = skipped = failed = 0
    for cat in cats:
        for p in sorted(glob.glob(os.path.join(out, "gen", cat, "*", "*.json"))):
            g = json.load(open(p))
            hp = os.path.join(out, "html", g["task"], g["arm"] + ".html")
            jp = os.path.join(out, "shots", g["task"], g["arm"] + ".jpg")
            if os.path.exists(jp):
                skipped += 1; continue
            html = extract_html(g["text"])
            if not html:
                failed += 1; continue
            os.makedirs(os.path.dirname(hp), exist_ok=True); os.makedirs(os.path.dirname(jp), exist_ok=True)
            open(hp, "w").write(html)
            try:
                shoot(hp, jp); done += 1
            except Exception as e:  # a broken page is evidence too; record and move on
                failed += 1; print("render failed", p, type(e).__name__)
    print(json.dumps({"rendered": done, "skipped": skipped, "failed": failed}))


if __name__ == "__main__":
    main()
