from __future__ import annotations

import argparse
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from project_report.config import RuntimeConfig
from project_report.migration.dify_extract import extract_dify_assets


DEFAULT_SOURCE = Path(
    r"C:\Users\Administrator\Desktop\dify工作流\项目报告书-前端-标题强化 (22).yml"
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Archive Dify prompts and code nodes as migration oracles."
    )
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--destination", type=Path, default=Path("references"))
    args = parser.parse_args()

    config = RuntimeConfig(
        skill_root=Path.cwd(),
        source_dify_yaml=args.source,
        typst_executable=Path("typst"),
    )
    manifest = extract_dify_assets(config.source_dify_yaml, args.destination)
    print(
        f"Extracted {manifest.llm_node_count} LLM nodes and "
        f"{manifest.code_node_count} code nodes into {args.destination}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
