"""Gurobi runtime helpers shared by long-running Hammerfest solves."""

from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence


WLS_ATTEMPT_LOG_DIR_ENV = "MF_HFLP_WLS_ATTEMPT_LOG_DIR"


def is_retryable_wls_tls_error(error: BaseException | str) -> bool:
    """Return whether an error is the observed Gurobi WLS TLS transport fault.

    The predicate is intentionally narrow: a message must identify the Gurobi
    token endpoint and contain TLS/SSL evidence.  Licence denials, model errors,
    resource failures, and optimization-time failures are never retried.
    """

    message = str(error).lower()
    if "token.gurobi.com" not in message:
        return False
    return any(
        marker in message
        for marker in (
            "tls connect error",
            "ssl routines",
            "unexpected eof",
        )
    )


def new_gurobi_model_with_wls_retry(
    gp: Any,
    model_name: str,
    *,
    retry_delays_s: Sequence[float] = (15.0, 30.0, 60.0),
    attempt_log_dir: str | Path | None = None,
) -> Any:
    """Create the real model with bounded retries for WLS TLS startup only.

    There is no disposable preflight model: the successful call returned by
    this function is the model used for construction and optimization.  The
    default retry schedule gives four total attempts.  Once model creation
    succeeds, no later model, data, numerical, memory, or solver failure is
    retried.
    """

    delays = tuple(float(value) for value in retry_delays_s)
    if any(value < 0 for value in delays):
        raise ValueError("WLS retry delays must be non-negative")

    log_dir = _resolve_attempt_log_dir(attempt_log_dir)
    total_attempts = len(delays) + 1
    for attempt_index in range(1, total_attempts + 1):
        try:
            model = gp.Model(model_name)
        except gp.GurobiError as exc:
            retryable = is_retryable_wls_tls_error(exc)
            has_retry = attempt_index < total_attempts
            status = "RETRYABLE_FAILURE" if retryable else "NON_RETRYABLE_FAILURE"
            delay = delays[attempt_index - 1] if retryable and has_retry else None
            attempt_path = _write_attempt_record(
                log_dir,
                model_name=model_name,
                attempt_index=attempt_index,
                total_attempts=total_attempts,
                status=status,
                retry_delay_s=delay,
                error=exc,
            )

            if not retryable:
                print(
                    f"Gurobi model creation failed without WLS retry "
                    f"({attempt_index}/{total_attempts})"
                    f"{_log_suffix(attempt_path)}: {exc}",
                    file=sys.stderr,
                    flush=True,
                )
                raise

            _dispose_default_env(gp)
            if not has_retry:
                print(
                    f"Gurobi WLS TLS model creation failed after "
                    f"{total_attempts} attempts{_log_suffix(attempt_path)}: {exc}",
                    file=sys.stderr,
                    flush=True,
                )
                raise

            assert delay is not None
            print(
                f"Transient Gurobi WLS TLS failure on attempt "
                f"{attempt_index}/{total_attempts}; retrying attempt "
                f"{attempt_index + 1}/{total_attempts} after {delay:g}s"
                f"{_log_suffix(attempt_path)}: {exc}",
                file=sys.stderr,
                flush=True,
            )
            time.sleep(delay)
            continue

        attempt_path = _write_attempt_record(
            log_dir,
            model_name=model_name,
            attempt_index=attempt_index,
            total_attempts=total_attempts,
            status="SUCCESS",
        )
        print(
            f"Gurobi WLS model creation succeeded on attempt "
            f"{attempt_index}/{total_attempts}{_log_suffix(attempt_path)}",
            flush=True,
        )
        return model

    raise RuntimeError("unreachable Gurobi WLS retry state")


def _resolve_attempt_log_dir(value: str | Path | None) -> Path | None:
    selected = value
    if selected is None:
        selected = os.environ.get(WLS_ATTEMPT_LOG_DIR_ENV)
    if selected is None or not str(selected).strip():
        return None
    return Path(selected)


def _write_attempt_record(
    log_dir: Path | None,
    *,
    model_name: str,
    attempt_index: int,
    total_attempts: int,
    status: str,
    retry_delay_s: float | None = None,
    error: BaseException | None = None,
) -> Path | None:
    if log_dir is None:
        return None

    safe_name = "".join(
        character if character.isalnum() or character in {"-", "_"} else "_"
        for character in model_name
    )
    path = log_dir / f"{safe_name}_wls_attempt_{attempt_index:02d}.log"
    lines = [
        f"timestamp_utc={datetime.now(timezone.utc).isoformat()}",
        f"model_name={model_name}",
        f"attempt={attempt_index}",
        f"total_attempts={total_attempts}",
        f"status={status}",
    ]
    if retry_delay_s is not None:
        lines.append(f"retry_delay_s={retry_delay_s:g}")
    if error is not None:
        normalized = " ".join(str(error).splitlines())
        lines.extend((f"error_type={type(error).__name__}", f"error={normalized}"))

    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError as exc:
        print(
            f"Warning: could not write WLS attempt log {path}: {exc}",
            file=sys.stderr,
            flush=True,
        )
        return None
    return path


def _dispose_default_env(gp: Any) -> None:
    dispose = getattr(gp, "disposeDefaultEnv", None)
    if not callable(dispose):
        return
    try:
        dispose()
    except Exception:
        # The failed environment may be only partially initialized.
        pass


def _log_suffix(path: Path | None) -> str:
    return "" if path is None else f"; attempt_log={path}"
