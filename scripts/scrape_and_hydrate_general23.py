#!/usr/bin/env python3
"""
scrape_and_hydrate_general23.py
Deterministic local scraper & hydrator for General 23 Edition for Antigravity.
Parses an exported conversation transcript (.md, .txt, .json, .html) AND/OR unpacks all 11
bundled upgrade archives in `modules/` into an active Antigravity workspace with zero LLM calls.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path


CODE_FENCE_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\n(.*?)```", re.DOTALL)
FD_PACKET_RE = re.compile(r"<FD_STATE_PACKET>(.*?)</FD_STATE_PACKET>", re.DOTALL)


def scrape_transcript(transcript_path: Path, out_dir: Path) -> dict:
    raw = transcript_path.read_text(encoding="utf-8", errors="replace")
    out_dir.mkdir(parents=True, exist_ok=True)
    blocks_dir = out_dir / "scraped_blocks"
    blocks_dir.mkdir(exist_ok=True)

    ext_map = {
        "python": ".py", "py": ".py", "rust": ".rs", "rs": ".rs",
        "json": ".json", "powershell": ".ps1", "ps1": ".ps1",
        "bash": ".sh", "sh": ".sh", "html": ".html", "cpp": ".ino",
        "c": ".c", "markdown": ".md", "md": ".md", "xml": ".xml",
    }
    extracted = []
    for idx, m in enumerate(CODE_FENCE_RE.finditer(raw), 1):
        lang = (m.group(1) or "txt").strip().lower()
        body = m.group(2)
        ext = ext_map.get(lang, ".txt")
        fname = f"block_{idx:04d}_{lang or 'raw'}{ext}"
        fp = blocks_dir / fname
        fp.write_text(body, encoding="utf-8")
        extracted.append({
            "index": idx,
            "lang": lang or "text",
            "file": str(fp.name),
            "bytes": len(body.encode("utf-8")),
            "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()[:16],
        })

    packets = [m.group(1).strip() for m in FD_PACKET_RE.finditer(raw)]
    report = {
        "source": str(transcript_path),
        "code_blocks_extracted": len(extracted),
        "fd_state_packets_found": len(packets),
        "blocks": extracted,
    }
    (out_dir / "scrape_manifest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def hydrate_modules(modules_dir: Path, target_workspace: Path) -> dict:
    target_workspace.mkdir(parents=True, exist_ok=True)
    hydrated = []
    for zp in sorted(modules_dir.glob("*.zip")):
        dest = target_workspace / "antigravity_general23_modules" / zp.stem
        dest.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zp) as zf:
            zf.extractall(dest)
            hydrated.append({"archive": zp.name, "files": len(zf.namelist()), "dest": str(dest)})
    return {"archives_hydrated": len(hydrated), "details": hydrated}


def main() -> None:
    ap = argparse.ArgumentParser(description="General 23 Conversation Scraper & Antigravity Workspace Hydrator")
    ap.add_argument("--transcript", type=Path, help="Path to exported Gemini conversation (.md/.txt/.json/.html)")
    ap.add_argument("--modules", type=Path, help="Path to bundled modules/ directory containing .zip upgrades")
    ap.add_argument("--out", type=Path, required=True, help="Output directory / target Antigravity workspace")
    args = ap.parse_args()

    summary = {}
    if args.transcript:
        summary["transcript"] = scrape_transcript(args.transcript, args.out)
    if args.modules:
        summary["modules"] = hydrate_modules(args.modules, args.out)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
