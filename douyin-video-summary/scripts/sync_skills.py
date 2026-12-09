#!/usr/bin/env python3
"""
技能库自动同步脚本
扫描本地 skills 目录, 把新增/变更的 skill 自动上传到 GitHub 技能库仓库。

用法:
    python3 sync_skills.py                    # 检查并同步
    python3 sync_skills.py --dry-run          # 只看会变更什么, 不实际上传
    python3 sync_skills.py --source DIR       # 指定本地 skills 根目录
    python3 sync_skills.py --repo owner/name  # 指定目标仓库

安全:
    token 从 ~/.codebuddy/.credentials/github_token 读取(权限600),
    或环境变量 GITHUB_TOKEN。绝不硬编码进脚本或仓库。
"""
import argparse
import base64
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

REPO_DEFAULT = "miaofei1985/ai-skills-library"
BRANCH = "main"
TOKEN_FILE = Path.home() / ".codebuddy" / ".credentials" / "github_token"
SKIP_DIRS = {"__pycache__", ".git", "node_modules", ".venv", "venv"}
SKIP_EXT = {".pyc", ".pyo"}


def get_token() -> str:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        return token
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text().strip()
    raise RuntimeError(
        f"未找到 GitHub token。请设置环境变量 GITHUB_TOKEN 或在 {TOKEN_FILE} 写入 token。"
    )


def api(method: str, path: str, token: str, data: dict = None):
    url = f"https://api.github.com{path}"
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "skills-sync",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


def collect_local(source: Path) -> dict:
    """扫描 source 下所有 skill 目录的文件, 返回 {相对路径: 内容bytes}。"""
    files = {}
    if not source.exists():
        return files
    for skill_dir in sorted(source.iterdir()):
        if not skill_dir.is_dir() or skill_dir.name in SKIP_DIRS:
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue
        # 只同步显式标记了 sync: true 的 skill(避免上传系统预装技能)
        try:
            head = skill_md.read_text(encoding="utf-8")[:800]
        except Exception:
            continue
        if "sync: true" not in head:
            continue
        for f in skill_dir.rglob("*"):
            if not f.is_file():
                continue
            if any(part in SKIP_DIRS for part in f.parts):
                continue
            if f.suffix in SKIP_EXT:
                continue
            rel = f.relative_to(source).as_posix()
            files[rel] = f.read_bytes()
    return files


def blob_sha(content: bytes) -> str:
    """计算 Git blob 的 SHA-1, 用于和远端比对。"""
    header = f"blob {len(content)}\0".encode()
    return hashlib.sha1(header + content).hexdigest()


def remote_tree(token: str, repo: str) -> dict:
    data = api("GET", f"/repos/{repo}/git/trees/{BRANCH}?recursive=1", token)
    return {
        item["path"]: item["sha"]
        for item in data.get("tree", [])
        if item.get("type") == "blob"
    }


def sync(source: Path, repo: str, token: str, dry_run: bool = False) -> dict:
    local = collect_local(source)
    remote = remote_tree(token, repo)

    to_add, to_update, unchanged = [], [], []
    for path, content in local.items():
        sha = blob_sha(content)
        if path not in remote:
            to_add.append(path)
        elif remote[path] != sha:
            to_update.append(path)
        else:
            unchanged.append(path)
    # 远端有但本地没有的文件 -> 提示(不删除, 避免误删)
    remote_only = sorted(set(remote) - set(local) - {"README.md"})

    print(f"本地 skill 文件: {len(local)}, 远端文件: {len(remote)}")
    print(f"  新增: {len(to_add)}  更新: {len(to_update)}  未变: {len(unchanged)}")
    if remote_only:
        print(f"  仅远端存在(未删除): {remote_only}")

    if dry_run:
        for p in to_add:
            print(f"  [新增] {p}")
        for p in to_update:
            print(f"  [更新] {p}")
        print("(dry-run, 未执行上传)")
        return {"added": to_add, "updated": to_update}

    for path in to_add + to_update:
        content = local[path]
        payload = {
            "message": f"sync: {'add' if path in to_add else 'update'} {path}",
            "content": base64.b64encode(content).decode(),
            "branch": BRANCH,
        }
        if path in remote:
            payload["sha"] = remote[path]
        api("PUT", f"/repos/{repo}/contents/{path}", token, payload)
        print(f"  [{'新增' if path in to_add else '更新'}] {path}")

    print("同步完成。")
    return {"added": to_add, "updated": to_update}


def main():
    ap = argparse.ArgumentParser(description="技能库自动同步")
    ap.add_argument("--source", default=str(Path.home() / ".codebuddy" / "skills"))
    ap.add_argument("--repo", default=REPO_DEFAULT)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    token = get_token()
    try:
        sync(Path(args.source), args.repo, token, args.dry_run)
    except Exception as e:
        print(f"同步失败: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
