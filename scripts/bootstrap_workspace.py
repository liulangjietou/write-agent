"""
bootstrap_workspace.py - 维护全局风格库/工作流契约；写作工作区按需补齐运行目录。

全局资产（~/.claude/，SessionStart 每次执行）：
- styles/    用户风格库：只补缺不覆盖，用户的增改永远优先于插件模板
- workflows/ 机器契约：插件是唯一事实源，强制同步

工作区资产（仅 --with-workspace 或显式 --workspace-root 时创建，
由「工作流导演」在写作流程真正启动时调用，避免污染无关项目）：
- articles/  文章产出目录
- scripts/   流程校验与清洗脚本
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_SOURCE_ROOT = SCRIPT_DIR.parent
if str(PROJECT_SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_SOURCE_ROOT))

from scripts.claude_runtime_paths import resolve_runtime_root, resolve_workspace_root

GLOBAL_CLAUDE_ROOT = Path.home() / ".claude"


def _copy_tree(src: Path, dst: Path, overwrite: bool = True) -> list[Path]:
    copied: list[Path] = []
    if not src.exists():
        return copied

    for source_path in src.rglob("*"):
        if "__pycache__" in source_path.parts or source_path.suffix == ".pyc":
            continue
        relative = source_path.relative_to(src)
        target_path = dst / relative
        if source_path.is_dir():
            target_path.mkdir(parents=True, exist_ok=True)
            continue
        if not overwrite and target_path.exists():
            continue
        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, target_path)
        copied.append(target_path)

    return copied


def bootstrap_global(runtime_root: Path) -> list[Path]:
    """把插件自带的风格模板补进全局库，并同步工作流契约。"""
    seeded: list[Path] = []
    seeded.extend(_copy_tree(runtime_root / "styles", GLOBAL_CLAUDE_ROOT / "styles", overwrite=False))
    seeded.extend(_copy_tree(runtime_root / "workflows", GLOBAL_CLAUDE_ROOT / "workflows", overwrite=True))
    return seeded


def bootstrap_workspace(workspace_root: Path, runtime_root: Path) -> list[Path]:
    """为写作工作区补齐 articles/ 与流程脚本，仅在写作流程启动时调用。"""
    created: list[Path] = []

    articles_dir = workspace_root / "articles"
    articles_dir.mkdir(parents=True, exist_ok=True)
    created.append(articles_dir)

    _copy_tree(runtime_root / "scripts", workspace_root / "scripts")

    return created


def _default_runtime_root() -> Path:
    # 脚本随插件分发，脚本所在目录的上级就是运行时根；
    # 不走 resolve_runtime_root 的工作区推导，避免项目里的 .claude 残留被误认成源头
    if (PROJECT_SOURCE_ROOT / "styles").exists() and (PROJECT_SOURCE_ROOT / "workflows").exists():
        return PROJECT_SOURCE_ROOT
    return resolve_runtime_root(script_file=__file__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="维护 Writing Agent 全局库；--with-workspace 时补齐写作工作区")
    parser.add_argument("--workspace-root", help="写作工作区根目录，指定后隐含 --with-workspace")
    parser.add_argument("--runtime-root", help="运行时根目录，默认取脚本所在插件目录")
    parser.add_argument(
        "--with-workspace",
        action="store_true",
        help="同时在工作区创建 articles/ 并复制流程脚本（默认只维护全局库）",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()

    if args.runtime_root:
        runtime_root = resolve_runtime_root(
            runtime_root=args.runtime_root,
            workspace_root=args.workspace_root,
            script_file=__file__,
        )
    else:
        runtime_root = _default_runtime_root()

    for path in bootstrap_global(runtime_root):
        print(f"SEED {path}")

    if args.with_workspace or args.workspace_root:
        workspace_root = resolve_workspace_root(args.workspace_root)
        for path in bootstrap_workspace(workspace_root, runtime_root):
            print(f"READY {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
