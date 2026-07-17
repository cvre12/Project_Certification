from __future__ import annotations

import argparse
import importlib
import json
import os
from pathlib import Path
import sys
from collections.abc import Callable, Sequence

from project_report.models.input import ReportRequest
from project_report.workflow.runner import WorkflowServices, run_workflow


_FACTORY_ENV = "PROJECT_REPORT_SERVICE_FACTORY"
_DEFAULT_FACTORY = "project_report.workflow.runtime:create_services"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the frozen project-report workflow and print its PDF path."
    )
    parser.add_argument(
        "--request-json",
        required=True,
        type=Path,
        help="Path to one JSON object matching ReportRequest.",
    )
    parser.add_argument(
        "--service-factory",
        default=os.environ.get(_FACTORY_ENV, _DEFAULT_FACTORY),
        help=(
            "Runtime dependency factory as module:function. "
            f"May also be set with {_FACTORY_ENV}. "
            f"Defaults to {_DEFAULT_FACTORY}."
        ),
    )
    return parser


def _load_factory(reference: str | None) -> Callable[[], WorkflowServices]:
    if not reference:
        raise RuntimeError(
            "runtime services are not configured; pass "
            "--service-factory module:function or set "
            f"{_FACTORY_ENV}"
        )
    module_name, separator, attribute = reference.partition(":")
    if not separator or not module_name or not attribute:
        raise RuntimeError("service factory must use module:function syntax")
    module = importlib.import_module(module_name)
    factory = getattr(module, attribute, None)
    if not callable(factory):
        raise RuntimeError(f"service factory is not callable: {reference}")
    return factory


def _load_request(path: Path) -> ReportRequest:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise TypeError("request JSON must contain one object")
    return ReportRequest.model_validate(payload)


def main(argv: Sequence[str] | None = None) -> int:
    try:
        arguments = _parser().parse_args(argv)
        factory = _load_factory(arguments.service_factory)
        request = _load_request(arguments.request_json)
        result = run_workflow(request, factory())
    except SystemExit as error:
        return int(error.code)
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(result.pdf_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
