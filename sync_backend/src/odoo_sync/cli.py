from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from pydantic import ValidationError

from odoo_sync.application.exceptions import MissingIncrementalBaselineError, SyncFatalError
from odoo_sync.application.ports import SyncAlreadyRunningError
from odoo_sync.application.services.sync_status_service import SyncRunNotFoundError
from odoo_sync.bootstrap import create_application
from odoo_sync.domain.exceptions import ContractValidationError
from odoo_sync.domain.sync import SyncRequest, SyncStatus, SyncType
from odoo_sync.presentation.cli.exit_codes import (
    CANCELLED,
    COMPLETED,
    COMPLETED_WITH_ERRORS,
    FATAL_FAILURE,
    INVALID_COMMAND_OR_CONFIG,
    SYNC_ALREADY_RUNNING,
)
from odoo_sync.presentation.cli.output import json_line, status_summary, sync_summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m odoo_sync")
    parser.add_argument("--output", choices=("text", "json"), default="text")
    subparsers = parser.add_subparsers(dest="command", required=True)

    sync_parser = subparsers.add_parser("sync")
    sync_type = sync_parser.add_mutually_exclusive_group(required=True)
    sync_type.add_argument("--full", action="store_true")
    sync_type.add_argument("--incremental", action="store_true")
    sync_parser.add_argument("--page-size", type=int)
    sync_parser.add_argument("--output", choices=("text", "json"), default=None)

    status_parser = subparsers.add_parser("status")
    status_parser.add_argument("--run-id", type=int)
    status_parser.add_argument("--output", choices=("text", "json"), default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        if exc.code:
            return INVALID_COMMAND_OR_CONFIG
        return 0

    app = None
    try:
        app = create_application()
        output = getattr(args, "output", None) or "text"
        if args.command == "sync":
            sync_type = SyncType.FULL if args.full else SyncType.INCREMENTAL
            page_size = args.page_size or app.settings.odoo_page_size
            request = SyncRequest(sync_type, page_size, app.settings.odoo_max_page_size)
            result = app.sync_service.run(request)
            print(json_line(result) if output == "json" else sync_summary(result))
            if result.status == SyncStatus.COMPLETED:
                return COMPLETED
            if result.status == SyncStatus.COMPLETED_WITH_ERRORS:
                return COMPLETED_WITH_ERRORS
            if result.status == SyncStatus.CANCELLED:
                return CANCELLED
            return FATAL_FAILURE
        if args.run_id is None:
            status = app.sync_status_service.get_latest()
            if status is None:
                print("{}" if output == "json" else "no sync runs found")
                return COMPLETED
        else:
            status = app.sync_status_service.get_by_id(args.run_id)
        print(json_line(status) if output == "json" else status_summary(status))
        return COMPLETED
    except (ContractValidationError, ValidationError, ValueError) as exc:
        print(f"invalid command or configuration: {exc}", file=sys.stderr)
        return INVALID_COMMAND_OR_CONFIG
    except MissingIncrementalBaselineError as exc:
        print(str(exc), file=sys.stderr)
        return FATAL_FAILURE
    except SyncRunNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return FATAL_FAILURE
    except SyncAlreadyRunningError as exc:
        print(str(exc), file=sys.stderr)
        return SYNC_ALREADY_RUNNING
    except SyncFatalError as exc:
        print(str(exc), file=sys.stderr)
        return FATAL_FAILURE
    finally:
        if app is not None:
            app.close()
