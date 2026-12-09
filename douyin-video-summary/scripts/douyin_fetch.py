#!/usr/bin/env python3
"""
抖音分享链接解析 + 下载 + 语音转写 一体化脚本
用法:
    python douyin_fetch.py "<分享链接或口令>" [--out DIR] [--no-transcribe] [--model small]

流程:
    1. 从分享文本中提取链接
    2. 依次尝试多个第三方解析端点, 拿到无水印视频直链 + 元数据
    3. 下载视频到本地
    4. 用 faster-whisper 转写为逐字稿
    5. 输出 meta.json / transcript.txt / 视频文件

依赖:
    pip install requests faster-whisper
    ffmpeg (系统级)
"""
import argparse
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

# 第三方公开解析端点 (GET, 分享链接作为 url 参数)。社区运营, 可能失效, 按需增删。
PARSE_ENDPOINTS = [
    "https://api.bugpk.com/api/douyin?url={url}",
    "https://api.qsy.ink/api/douyin?url={url}",
]

URL_RE = re.compile(r"https?://[^\s　]+")
SHORT_RE = re.compile(r"v\.douyin\.com/[A-Za-z0-9_-]+")


def extract_url(text: str) -> str:
    """从整段分享文案里提取第一个 URL; 没有 http 前缀时尝试补全短链。"""
    m = URL_RE.search(text)
    if m:
        return m.group(0)
    s = SHORT_RE.search(text)
    if s:
        return "https://" + s.group(0)
    return text.strip()


def fetch_json(endpoint: str, share_url: str, timeout: int = 30) -> dict:
    import requests
    url = endpoint.replace("{url}", urllib.parse.quote(share_url, safe=""))
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=timeout)
    r.raise_for_status()
    return r.json()


def pick_media(data: dict) -> dict:
    """从解析端点返回的 JSON 中递归提取视频直链和元数据。"""
    d = data.get("data", data) if isinstance(data, dict) else {}
    url = d.get("url") or d.get("video_url") or d.get("play_url") or d.get("download_addr")
    if not url:
        # 兼容 video_list 结构
        vl = d.get("video_list") or d.get("video_backup") or []
        if isinstance(vl, list) and vl:
            first = vl[0]
            url = first.get("url") or first.get("play_url") if isinstance(first, dict) else first
    author = d.get("author", {})
    return {
        "url": url,
        "title": d.get("title") or d.get("desc", ""),
        "author": author.get("name", "") if isinstance(author, dict) else str(author),
        "author_id": author.get("id", "") if isinstance(author, dict) else "",
        "duration": d.get("duration", 0),
        "size": d.get("size", 0),
        "quality": d.get("quality", ""),
        "create_time": d.get("create_time", ""),
        "publish_time": d.get("publish_time", ""),
        "cover": d.get("cover", ""),
    }


def parse(share_url: str) -> dict:
    errors = []
    for ep in PARSE_ENDPOINTS:
        try:
            data = fetch_json(ep, share_url)
            media = pick_media(data)
            if media["url"]:
                media["endpoint"] = ep.split("?")[0]
                return media
            errors.append(f"{ep}: 无媒体直链")
        except Exception as e:
            errors.append(f"{ep}: {type(e).__name__}: {str(e)[:120]}")
    raise RuntimeError("所有解析端点均失败:\n  " + "\n  ".join(errors))


def download(url: str, dest: str, timeout: int = 120) -> int:
    import requests
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
        "Referer": "https://www.douyin.com/",
    }
    total = 0
    r = requests.get(url, headers=headers, stream=True, timeout=timeout)
    r.raise_for_status()
    try:
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                if chunk:
                    f.write(chunk)
                    total += len(chunk)
    finally:
        r.close()
    return total


def transcribe(video_path: str, model_size: str = "small") -> str:
    from faster_whisper import WhisperModel
    print(f"[转写] 加载模型 {model_size} ...", flush=True)
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(video_path, language="zh", beam_size=5, vad_filter=True)
    lines = [seg.text.strip() for seg in segments]
    return "".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="抖音链接解析下载+转写")
    ap.add_argument("share", help="抖音分享链接或整段分享文案")
    ap.add_argument("--out", default="./output", help="输出根目录")
    ap.add_argument("--no-transcribe", action="store_true", help="只下载不转写")
    ap.add_argument("--model", default="small", help="whisper 模型大小 (tiny/base/small/medium/large-v3)")
    args = ap.parse_args()

    share_url = extract_url(args.share)
    print(f"[1/4] 解析链接: {share_url}", flush=True)
    meta = parse(share_url)
    print(f"[2/4] 作品: {meta['title'][:60]}", flush=True)

    out_dir = Path(args.out) / re.sub(r"[^\w\u4e00-\u9fff-]", "_", meta["title"])[:40]
    out_dir.mkdir(parents=True, exist_ok=True)

    video_path = out_dir / "video.mp4"
    print(f"[3/4] 下载视频 -> {video_path}", flush=True)
    size = download(meta["url"], str(video_path))
    print(f"      下载完成 {size/1024/1024:.1f} MB", flush=True)

    transcript = ""
    if not args.no_transcribe:
        print("[4/4] 语音转写...", flush=True)
        transcript = transcribe(str(video_path), args.model)
        (out_dir / "transcript.txt").write_text(transcript, encoding="utf-8")
        print(f"      逐字稿已保存 ({len(transcript)} 字)", flush=True)

    meta["downloaded_bytes"] = size
    meta["video_path"] = str(video_path.resolve())
    meta["share_url"] = share_url
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("\n===== 逐字稿 =====", flush=True)
    print(transcript if transcript else "(已跳过转写)", flush=True)
    print(f"\n输出目录: {out_dir.resolve()}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
