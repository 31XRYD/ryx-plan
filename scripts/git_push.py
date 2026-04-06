# -*- coding: utf-8 -*-
"""
RYX日月星计划 - Git推送模块
将数据文件和代码推送到GitHub
"""

import subprocess
import os
from pathlib import Path

REPO_DIR = Path(__file__).parent.parent


def run_git(args, check=True):
    """执行git命令"""
    git_cmd = r"C:\Program Files\Git\cmd\git.exe"
    result = subprocess.run(
        [git_cmd] + args,
        cwd=str(REPO_DIR),
        capture_output=True,
        text=True,
        check=check
    )
    return result


def git_push(message=None):
    """添加所有更改并推送"""
    if message is None:
        from datetime import datetime
        message = f"data update: {datetime.now().strftime('%Y-%m-%d %H:%M')}"

    # 添加所有文件
    run_git(["add", "-A"])
    
    # 检查是否有变更
    result = run_git(["status", "--porcelain"], check=False)
    if not result.stdout.strip():
        print("No changes to push")
        return True
    
    # 提交
    run_git(["commit", "-m", message])
    
    # 推送
    result = run_git(["push", "origin", "main"], check=False)
    if result.returncode != 0:
        # 如果main分支不存在，尝试首次推送
        print(f"Push output: {result.stderr}")
        result = run_git(["push", "-u", "origin", "main"], check=False)
        if result.returncode != 0:
            # 尝试强制推送
            result = run_git(["push", "-u", "origin", "main", "--force"], check=False)
    
    if result.returncode == 0:
        print(f"Pushed: {message}")
        return True
    else:
        print(f"Push failed: {result.stderr}")
        return False


if __name__ == "__main__":
    import sys
    msg = sys.argv[1] if len(sys.argv) > 1 else None
    git_push(msg)
