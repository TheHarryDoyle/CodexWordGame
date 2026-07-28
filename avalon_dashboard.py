from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from typing import Any
from urllib.parse import urlsplit


DEFAULT_AVALON_PROJECT_NAME = "build-a-python-automation-project-for"
DEFAULT_AVALON_PROJECT_DATE = "2026-06-17"
SATOSHIS_PER_BTC = 100_000_000
AVALON_PACKAGE_MARKER = Path("avalon_q_scheduler") / "main.py"
AVALON_PROJECT_FOLDER_NAMES = (
    "CodexAvalonScheduler",
    "Codex-Avalon-Scheduler",
    "AvalonQScheduler",
    "AvalonScheduler",
    "avalon_q_scheduler",
    "avalon_q_scheduler_live",
    "build-a-python-automation-project-for",
)


class AvalonDashboardStore:
    """Read-only adapter for Avalon Q Scheduler dashboard files."""

    def __init__(self, project_dir: str | Path | None = None):
        self.project_dir = Path(project_dir).expanduser() if project_dir else None

    def dashboard_payload(self) -> dict[str, Any]:
        project_dir, message = self._resolve_project_dir()
        generated_at = datetime.now().astimezone().isoformat()
        if not project_dir:
            return {
                "ok": False,
                "configured": False,
                "generated_at": generated_at,
                "message": message,
                "env_var": "CODEX_AVALON_SCHEDULER_DIR",
                "candidate_paths": [str(path) for path in self._candidate_dirs()],
            }

        config = self._read_config(project_dir)
        paths = self._configured_paths(project_dir, config)
        state = self._read_json(paths["state"])
        f2pool_records, f2pool_meta = self._read_jsonl(paths["f2pool_snapshots"], limit=720)
        nest_readings, nest_meta = self._read_jsonl(paths["nest_readings"], limit=1800)
        log_lines = self._tail_text_lines(paths["log"], limit=30)
        settlement = self._settlement_summary(paths["f2pool_settlements"])
        nest_monthly_runtime = self._nest_monthly_runtime_summary(paths["nest_monthly_runtime"])

        config_summary = self._config_summary(config)
        files = {
            "state": self._file_status(paths["state"]),
            "f2pool_snapshots": {**self._file_status(paths["f2pool_snapshots"]), **f2pool_meta},
            "nest_readings": {**self._file_status(paths["nest_readings"]), **nest_meta},
            "nest_monthly_runtime": self._file_status(paths["nest_monthly_runtime"]),
            "f2pool_settlements": self._file_status(paths["f2pool_settlements"]),
            "log": self._file_status(paths["log"]),
        }

        return {
            "ok": True,
            "configured": True,
            "generated_at": generated_at,
            "project_path": str(project_dir),
            "config": config_summary,
            "files": files,
            "scheduler": self._scheduler_summary(state),
            "f2pool": self._f2pool_summary(
                f2pool_records,
                f2pool_meta,
                settlement,
                config_summary.get("f2pool", {}),
            ),
            "nest": self._nest_summary(
                nest_readings,
                nest_meta,
                nest_monthly_runtime,
                poll_interval_seconds=_number(config.get("nest.poll_interval_seconds")) or 60,
            ),
            "tesla": self._tesla_summary(state),
            "weather": self._weather_summary(state),
            "logs": {"recent": log_lines},
            "refresh": {
                "browser_seconds": 15,
                "source": "read-only local files",
                "note": "Refresh reads Avalon state and JSONL outputs; it does not call miner, Tesla, Nest, or F2Pool APIs.",
            },
        }

    def _resolve_project_dir(self) -> tuple[Path | None, str]:
        requested = self.project_dir or os.environ.get("CODEX_AVALON_SCHEDULER_DIR")
        if requested:
            requested_path = Path(requested).expanduser()
            if self._looks_like_avalon_project(requested_path):
                return requested_path, ""
            return None, f"Avalon scheduler project not found at {requested_path}."

        for candidate in self._candidate_dirs():
            if self._looks_like_avalon_project(candidate):
                return candidate, ""
        return None, "Avalon Q Scheduler was not found in the usual Codex or Downloads folders."

    def _candidate_dirs(self) -> list[Path]:
        candidates: list[Path] = []
        repo_root = Path(__file__).resolve().parent
        codex_root = None
        for name in AVALON_PROJECT_FOLDER_NAMES:
            candidates.append(repo_root.parent / name)
        for parent in repo_root.parents:
            if parent.name.lower() == "codex":
                codex_root = parent
                candidates.append(
                    parent
                    / DEFAULT_AVALON_PROJECT_DATE
                    / DEFAULT_AVALON_PROJECT_NAME
                )
                break
        home = Path.home()
        candidates.extend(
            [
                home
                / "Documents"
                / "Codex"
                / DEFAULT_AVALON_PROJECT_DATE
                / DEFAULT_AVALON_PROJECT_NAME,
            ]
        )
        for root in (
            home / "Downloads",
            home / "Documents",
            home / "Documents" / "Codex",
        ):
            for name in AVALON_PROJECT_FOLDER_NAMES:
                candidates.append(root / name)
        search_roots = [
            root
            for root in (
                repo_root.parent,
                codex_root,
                home / "Documents" / "Codex",
                home / "Downloads",
                home / "Documents",
            )
            if root and root.exists()
        ]
        candidates.extend(self._discover_project_dirs(search_roots))
        unique: list[Path] = []
        seen = set()
        for path in candidates:
            key = str(path).lower()
            if key not in seen:
                unique.append(path)
                seen.add(key)
        return unique

    @staticmethod
    def _discover_project_dirs(search_roots: list[Path]) -> list[Path]:
        discovered: list[Path] = []
        patterns = [
            AVALON_PACKAGE_MARKER,
            Path("*") / AVALON_PACKAGE_MARKER,
            Path("*") / "*" / AVALON_PACKAGE_MARKER,
            Path("*") / "*" / "*" / AVALON_PACKAGE_MARKER,
        ]
        for root in search_roots:
            for pattern in patterns:
                try:
                    matches = list(root.glob(str(pattern)))
                except OSError:
                    continue
                for marker in matches:
                    if marker.is_file():
                        discovered.append(marker.parent.parent)
        return discovered

    @staticmethod
    def _looks_like_avalon_project(path: Path) -> bool:
        return (
            path.exists()
            and (path / "avalon_q_scheduler").is_dir()
            and (path / "avalon_q_scheduler" / "main.py").exists()
        )

    def _read_config(self, project_dir: Path) -> dict[str, str]:
        path = project_dir / "config.yaml"
        values: dict[str, str] = {}
        if not path.exists():
            return values

        section = ""
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return values

        for raw_line in lines:
            if not raw_line.strip() or raw_line.lstrip().startswith("#"):
                continue
            without_comment = raw_line.split("#", 1)[0].rstrip()
            stripped = without_comment.strip()
            if not stripped or ":" not in stripped:
                continue
            indent = len(raw_line) - len(raw_line.lstrip(" "))
            key, value = stripped.split(":", 1)
            key = key.strip()
            value = self._yaml_scalar(value)
            if indent == 0 and not value:
                section = key
                continue
            full_key = f"{section}.{key}" if indent > 0 and section else key
            values[full_key] = value
        return values

    @staticmethod
    def _yaml_scalar(value: str) -> str:
        value = value.strip()
        if value in {"", "null", "Null", "NULL"}:
            return ""
        return value.strip('"').strip("'")

    def _configured_paths(self, project_dir: Path, config: dict[str, str]) -> dict[str, Path]:
        return {
            "state": self._resolve_path(project_dir, config.get("state_path") or "state.json"),
            "log": self._resolve_path(project_dir, config.get("log_path") or "avalon_q_scheduler.log"),
            "f2pool_snapshots": self._resolve_path(
                project_dir,
                config.get("f2pool.snapshots_log_path") or "outputs/f2pool_profitability.jsonl",
            ),
            "f2pool_settlements": self._resolve_path(
                project_dir,
                config.get("f2pool.historical_settlement_csv_path")
                or "data/f2pool_btc_settlements_2025-07-01_2026-06-22.csv",
            ),
            "nest_readings": self._resolve_path(
                project_dir,
                config.get("nest.readings_log_path") or "outputs/nest_readings.jsonl",
            ),
            "nest_monthly_runtime": self._resolve_path(
                project_dir,
                config.get("nest.monthly_runtime_backfill_path")
                or config.get("nest.monthly_backfill_path")
                or config.get("nest.monthly_runtime_csv_path")
                or "outputs/nest_energy_dashboard_monthly_backfill.csv",
            ),
        }

    @staticmethod
    def _resolve_path(project_dir: Path, raw_path: str) -> Path:
        path = Path(raw_path).expanduser()
        return path if path.is_absolute() else project_dir / path

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        try:
            with path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (FileNotFoundError, OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _read_jsonl(path: Path, *, limit: int) -> tuple[list[dict[str, Any]], dict[str, int]]:
        records = deque(maxlen=limit)
        line_count = 0
        parse_errors = 0
        try:
            with path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    line_count += 1
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        parse_errors += 1
                        continue
                    if isinstance(data, dict):
                        records.append(data)
        except (FileNotFoundError, OSError):
            return [], {"records_total": 0, "records_loaded": 0, "parse_errors": 0}
        return list(records), {
            "records_total": line_count,
            "records_loaded": len(records),
            "parse_errors": parse_errors,
        }

    @staticmethod
    def _tail_text_lines(path: Path, *, limit: int) -> list[str]:
        lines = deque(maxlen=limit)
        try:
            with path.open("r", encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    clean = line.strip()
                    if clean:
                        lines.append(_sanitize_log_line(clean)[:300])
        except (FileNotFoundError, OSError):
            return []
        return list(lines)

    @staticmethod
    def _file_status(path: Path) -> dict[str, Any]:
        try:
            stat = path.stat()
        except OSError:
            return {"path": str(path), "exists": False, "size_bytes": 0, "modified_at": None}
        return {
            "path": str(path),
            "exists": True,
            "size_bytes": stat.st_size,
            "modified_at": datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(),
        }

    @staticmethod
    def _config_summary(config: dict[str, str]) -> dict[str, Any]:
        return {
            "timezone": config.get("timezone", "America/Chicago"),
            "automation_enabled": _bool(config.get("automation.enabled"), default=True),
            "dry_run": _bool(config.get("automation.dry_run"), default=True),
            "nest_enabled": _bool(config.get("nest.enabled"), default=False),
            "nest_poll_interval_seconds": _number(config.get("nest.poll_interval_seconds")),
            "f2pool_enabled": _bool(config.get("f2pool.enabled"), default=False),
            "f2pool_poll_interval_seconds": _number(config.get("f2pool.poll_interval_seconds")),
            "f2pool": {
                "baseline_window_days": int(_number(config.get("f2pool.baseline_window_days")) or 14),
                "baseline_min_samples_per_mode": int(
                    _number(config.get("f2pool.baseline_min_samples_per_mode")) or 24
                ),
                "shadow_enter_super_ratio": _number(config.get("f2pool.shadow_enter_super_ratio")) or 2.0,
                "shadow_hold_super_ratio": _number(config.get("f2pool.shadow_hold_super_ratio")) or 1.4,
                "shadow_exit_super_ratio": _number(config.get("f2pool.shadow_exit_super_ratio")) or 1.3,
                "historical_seed_baseline_window_days": int(
                    _number(config.get("f2pool.historical_seed_baseline_window_days")) or 365
                ),
                "pool_day_reset_utc_hour": _clamped_hour(
                    config.get("f2pool.pool_day_reset_utc_hour"),
                    default=0,
                ),
            },
            "powerwall_policy_enabled": _bool(
                config.get("automation.enable_powerwall_policy"),
                default=False,
            ),
            "schedule": {
                "morning": config.get("schedule.morning_weather_decision", "08:00"),
                "peak_solar_high": config.get("schedule.peak_solar_high", "11:30"),
                "peak_solar_low": config.get("schedule.peak_solar_low", "14:30"),
                "evening": config.get("schedule.evening_low", "18:00"),
                "cheap_power_high": config.get("schedule.cheap_power_high", "00:00"),
                "cheap_power_low": config.get("schedule.cheap_power_low", "04:00"),
            },
        }

    @staticmethod
    def _scheduler_summary(state: dict[str, Any]) -> dict[str, Any]:
        effective_mode = "off" if state.get("softoff_active") is True else (
            state.get("current_known_mode")
            or state.get("last_commanded_mode")
            or "unknown"
        )
        last_api_response = _clip(state.get("last_api_response"), 2000)
        return {
            "effective_mode": effective_mode,
            "current_known_mode": state.get("current_known_mode"),
            "previous_mode": state.get("previous_mode"),
            "last_commanded_mode": state.get("last_commanded_mode"),
            "last_commanded_at": state.get("last_commanded_at"),
            "last_reason": state.get("last_reason"),
            "last_api_response": last_api_response,
            "last_response_summary": _summarize_scheduler_response(last_api_response),
            "last_raw_command": _extract_tcp_command(last_api_response),
            "softoff_active": state.get("softoff_active"),
            "automation_paused": bool(state.get("automation_paused")),
            "mode_before_cheap_power": state.get("mode_before_cheap_power"),
        }

    def _weather_summary(self, state: dict[str, Any]) -> dict[str, Any]:
        decision = state.get("last_weather_decision")
        if not isinstance(decision, dict):
            return {}
        weather = decision.get("weather")
        weather = weather if isinstance(weather, dict) else {}
        return {
            "target_mode": decision.get("target_mode"),
            "reason": decision.get("reason"),
            "date": weather.get("date"),
            "avg_cloud_cover_percent": _number(weather.get("avg_cloud_cover_percent")),
            "avg_shortwave_radiation_w_m2": _number(weather.get("avg_shortwave_radiation_w_m2")),
            "max_shortwave_radiation_w_m2": _number(weather.get("max_shortwave_radiation_w_m2")),
            "max_precip_probability_percent": _number(weather.get("max_precip_probability_percent")),
            "total_precip_mm": _number(weather.get("total_precip_mm")),
            "weather_codes": weather.get("weather_codes") if isinstance(weather.get("weather_codes"), list) else [],
        }

    @staticmethod
    def _tesla_summary(state: dict[str, Any]) -> dict[str, Any]:
        snapshot = state.get("energy_policy_snapshot")
        snapshot = snapshot if isinstance(snapshot, dict) else {}
        return {
            "api_usage_date": state.get("tesla_api_usage_date"),
            "api_requests_today": int(state.get("tesla_api_requests_today") or 0),
            "monthly_energy": {
                "captured_at": snapshot.get("captured_at"),
                "month_start": snapshot.get("month_start"),
                "start_date": snapshot.get("start_date"),
                "end_date": snapshot.get("end_date"),
                "imported_kwh": _number(snapshot.get("imported_kwh")),
                "exported_kwh": _number(snapshot.get("exported_kwh")),
                "net_exported_kwh": _number(snapshot.get("net_exported_kwh")),
            } if snapshot else {},
        }

    def _f2pool_summary(
        self,
        records: list[dict[str, Any]],
        meta: dict[str, int],
        settlement: dict[str, Any],
        f2pool_config: dict[str, Any],
    ) -> dict[str, Any]:
        normalized = [self._normalize_f2pool_record(record) for record in records]
        normalized = [record for record in normalized if record.get("captured_at")]
        latest = normalized[-1] if normalized else {}
        by_mode: dict[str, dict[str, Any]] = {}
        mode_counts = Counter(record.get("miner_mode") or "unknown" for record in normalized)
        for mode, count in mode_counts.items():
            accepted = sum(
                1
                for record in normalized
                if (record.get("miner_mode") or "unknown") == mode
                and record.get("rate", {}).get("sample_usable_for_baseline")
            )
            by_mode[mode] = {"records": count, "baseline_samples": accepted}

        latest_snapshot = _mapping(latest.get("snapshot"))
        latest_rate = _mapping(latest.get("rate"))
        latest_baseline = _mapping(latest.get("baseline"))
        display_rate_record = _latest_f2pool_rate_record(normalized, latest)
        display_rate = _mapping(display_rate_record.get("rate")) if display_rate_record else latest_rate
        btc_per_hour = _number(display_rate.get("btc_per_hour"))
        btc_per_th_hour = _number(display_rate.get("btc_per_th_hour"))
        rate_record_at = display_rate_record.get("captured_at") if display_rate_record else latest.get("captured_at")
        rate_source = (
            "latest"
            if not display_rate_record or display_rate_record.get("captured_at") == latest.get("captured_at")
            else "recent_valid_same_mode"
        )
        latest_rate_rejection_reason = latest_rate.get("sample_rejection_reason")
        value_today = _number(latest_snapshot.get("value_today"))
        balance = _number(latest_snapshot.get("balance"))
        paid = _number(latest_snapshot.get("paid"))
        today_paid = _number(latest_snapshot.get("today_paid"))
        value_last_day = _number(latest_snapshot.get("value_last_day"))
        reset_utc_hour = _clamped_hour(f2pool_config.get("pool_day_reset_utc_hour"), default=0)
        projected_24h = btc_per_hour * 24 if btc_per_hour is not None else None
        pool_day_projection = _f2pool_pool_day_projection(
            captured_at=latest.get("captured_at"),
            value_today=value_today,
            btc_per_hour=btc_per_hour,
            reset_utc_hour=reset_utc_hour,
        )
        hashes_last_hour = _number(latest_snapshot.get("hashes_last_hour"))
        hashes_last_day = _number(latest_snapshot.get("hashes_last_day"))
        stale_last_hour = _number(latest_snapshot.get("stale_hashes_rejected_last_hour"))
        stale_last_day = _number(latest_snapshot.get("stale_hashes_rejected_last_day"))
        stale_last_hour_percent = _stale_rejection_percent(stale_last_hour, hashes_last_hour)
        stale_last_day_percent = _stale_rejection_percent(stale_last_day, hashes_last_day)
        pool_hashrate_source = _safe_network_source_value(
            _first_value(
                latest_snapshot,
                (
                    "pool_hashrate_source",
                    "pool_hashrate_provider",
                    "pool_hashrate_estimate_source",
                ),
            )
        )
        pool_hashrate_label = _safe_network_label_value(
            _first_value(
                latest_snapshot,
                (
                    "pool_hashrate_label",
                    "pool_hashrate_source_label",
                    "pool_hashrate_estimate_label",
                ),
            )
        )
        pool_hashrate_th_s = _hashrate_th_s_from_keys(
            latest_snapshot,
            th_keys=(
                "f2pool_pool_hashrate_th_s",
                "f2pool_network_status_pool_hashrate_th_s",
                "pool_hashrate_f2pool_th_s",
            ),
            h_keys=(
                "f2pool_pool_hashrate_h_s",
                "f2pool_pool_hashrate",
                "f2pool_network_status_pool_hashrate_h_s",
                "f2pool_network_status_pool_hashrate",
                "pool_hashrate_f2pool_h_s",
            ),
        )
        pool_hashrate_is_f2pool = pool_hashrate_th_s is not None
        if pool_hashrate_is_f2pool and not pool_hashrate_source:
            pool_hashrate_source = "f2pool"
        if pool_hashrate_th_s is None:
            pool_hashrate_th_s = _hashrate_th_s_from_keys(
                latest_snapshot,
                th_keys=("pool_hashrate_th_s", "pool_rate_th_s"),
                h_keys=("pool_hashrate_h_s", "pool_hashrate", "pool_hash_rate", "pool_rate_h_s", "pool_rate"),
            )
            pool_hashrate_is_f2pool = (
                "f2pool" in pool_hashrate_source
                if pool_hashrate_source
                else _network_source_is_f2pool(latest_snapshot)
            )
        if not pool_hashrate_label:
            pool_hashrate_label = _network_source_label(pool_hashrate_source)

        network_hashrate_th_s = _hashrate_th_s_from_keys(
            latest_snapshot,
            th_keys=(
                "f2pool_network_hashrate_th_s",
                "f2pool_network_status_hashrate_th_s",
                "f2pool_global_hashrate_th_s",
            ),
            h_keys=(
                "f2pool_network_hashrate_h_s",
                "f2pool_network_hashrate",
                "f2pool_network_status_hashrate_h_s",
                "f2pool_network_status_hashrate",
                "f2pool_global_hashrate_h_s",
                "f2pool_global_hashrate",
            ),
        )
        network_hashrate_is_f2pool = network_hashrate_th_s is not None
        if network_hashrate_th_s is None:
            network_hashrate_th_s = _hashrate_th_s_from_keys(
                latest_snapshot,
                th_keys=("network_hashrate_th_s", "global_hashrate_th_s"),
                h_keys=(
                    "network_hashrate_h_s",
                    "network_hashrate",
                    "global_hashrate_h_s",
                    "global_hashrate",
                    "global_hash_rate",
                ),
            )
            network_hashrate_is_f2pool = _network_source_is_f2pool(latest_snapshot)

        current_difficulty = _first_difficulty(
            latest_snapshot,
            ("f2pool_current_difficulty", "f2pool_difficulty", "f2pool_network_status_difficulty"),
        )
        difficulty_is_f2pool = current_difficulty is not None
        if current_difficulty is None:
            current_difficulty = _first_difficulty(
                latest_snapshot,
                ("current_difficulty", "network_difficulty", "difficulty"),
            )
            difficulty_is_f2pool = _network_source_is_f2pool(latest_snapshot)

        next_difficulty = _first_difficulty(
            latest_snapshot,
            (
                "f2pool_next_difficulty",
                "f2pool_estimated_next_difficulty",
                "f2pool_network_status_next_difficulty",
            ),
        )
        next_difficulty_is_f2pool = next_difficulty is not None
        if next_difficulty is None:
            next_difficulty = _first_difficulty(
                latest_snapshot,
                ("next_difficulty", "estimated_next_difficulty", "estimated_difficulty"),
            )
            next_difficulty_is_f2pool = _network_source_is_f2pool(latest_snapshot)

        difficulty_change_percent = _first_number(
            latest_snapshot,
            (
                "f2pool_difficulty_change_percent",
                "f2pool_estimated_difficulty_change_percent",
                "f2pool_network_status_difficulty_change_percent",
            ),
        )
        difficulty_change_is_f2pool = difficulty_change_percent is not None
        if difficulty_change_percent is None:
            difficulty_change_percent = _first_number(
                latest_snapshot,
                (
                    "difficulty_change_percent",
                    "estimated_difficulty_change_percent",
                    "next_difficulty_change_percent",
                ),
            )
            difficulty_change_is_f2pool = _network_source_is_f2pool(latest_snapshot)
        difficulty_adjustment_at = _first_value(
            latest_snapshot,
            (
                "f2pool_difficulty_adjustment_at",
                "f2pool_difficulty_adjustment_time",
                "f2pool_next_difficulty_time",
                "difficulty_adjustment_at",
                "difficulty_adjustment_time",
                "next_difficulty_time",
            ),
        )
        network_context = _network_context_payload(
            latest_snapshot,
            has_values=any(
                value is not None
                for value in (
                    pool_hashrate_th_s,
                    network_hashrate_th_s,
                    current_difficulty,
                    next_difficulty,
                    difficulty_change_percent,
                )
            ),
            is_f2pool=any(
                (
                    pool_hashrate_is_f2pool,
                    network_hashrate_is_f2pool,
                    difficulty_is_f2pool,
                    next_difficulty_is_f2pool,
                    difficulty_change_is_f2pool,
                )
            ),
        )
        baseline_btc_per_th_hour = _number(latest_baseline.get("btc_per_th_hour_median"))
        mode_baselines = _f2pool_mode_baselines(normalized)
        baseline_audit = _f2pool_baseline_audit(
            latest,
            mode_baselines,
            f2pool_config,
            rate_record=display_rate_record,
        )
        display_shadow = _mapping(
            (display_rate_record or {}).get("shadow_decision")
            if display_rate_record
            else latest.get("shadow_decision")
        )
        if not display_shadow:
            display_shadow = _mapping(latest.get("shadow_decision"))
        shadow_reason = display_shadow.get("reason")
        if rate_source != "latest" and latest_rate_rejection_reason:
            shadow_reason = (
                f"using most recent valid same-mode rate from {rate_record_at}; "
                f"latest sample {latest_rate_rejection_reason}"
            )
        display_profitability_ratio = _number(display_shadow.get("profitability_ratio"))
        active_baseline_for_ratio = (
            mode_baselines.get(_normalize_mode_key(latest_baseline.get("mode")))
            or mode_baselines.get(_normalize_mode_key(latest.get("miner_mode")))
        )
        active_baseline_sats = (
            _number(active_baseline_for_ratio.get("sats_per_th_day"))
            if active_baseline_for_ratio
            else None
        )
        current_sats_per_th_day = _sats_per_th_day(btc_per_th_hour)
        if current_sats_per_th_day is not None and active_baseline_sats:
            display_profitability_ratio = round(current_sats_per_th_day / active_baseline_sats, 4)
        history_window_start = _operational_day_start(hour=2)
        window_history = [
            record
            for record in normalized
            if _record_at_or_after(record.get("captured_at"), history_window_start)
        ]
        pool_day_payouts = self._f2pool_pool_day_payouts(
            normalized,
            limit=8,
            reset_utc_hour=reset_utc_hour,
            settlement=settlement,
        )
        expected_paid_pool_day = _previous_f2pool_pool_day_key(
            latest.get("captured_at") or datetime.now().astimezone().isoformat(),
            reset_utc_hour,
        )
        latest_pool_day_payout = pool_day_payouts[-1] if pool_day_payouts else {}
        latest_pool_day_payout_for_balance = (
            latest_pool_day_payout
            if latest_pool_day_payout.get("pool_day") == expected_paid_pool_day
            else {}
        )
        balance_payout = latest_pool_day_payout_for_balance
        yesterday_value = balance_payout.get("payout_btc")
        yesterday_source = balance_payout.get("source")

        return {
            "latest": latest,
            "summary": {
                "captured_at": latest.get("captured_at"),
                "miner_mode": latest.get("miner_mode"),
                "mode_source": latest.get("mode_source"),
                "hashrate_th_s": _number(latest_snapshot.get("hashrate_th_s")),
                "worker_length": latest_snapshot.get("worker_length"),
                "worker_length_online": latest_snapshot.get("worker_length_online"),
                "balance_btc": balance,
                "balance_sats": _btc_to_sats(balance),
                "total_paid_btc": paid,
                "total_paid_sats": _btc_to_sats(paid),
                "today_paid_btc": today_paid,
                "today_paid_sats": _btc_to_sats(today_paid),
                "value_last_day_btc": value_last_day,
                "value_last_day_sats": _btc_to_sats(value_last_day),
                "yesterday_btc": yesterday_value,
                "yesterday_sats": _btc_to_sats(yesterday_value),
                "yesterday_source": yesterday_source,
                "estimated_today_btc": value_today,
                "estimated_today_sats": _btc_to_sats(value_today),
                "projected_24h_btc": projected_24h,
                "projected_24h_sats": _btc_to_sats(projected_24h),
                "pool_day_projected_btc": pool_day_projection.get("projected_btc"),
                "pool_day_projected_sats": _btc_to_sats(pool_day_projection.get("projected_btc")),
                "pool_day_hours_remaining": pool_day_projection.get("hours_remaining"),
                "pool_day_reset_at": pool_day_projection.get("reset_at"),
                "pool_day_reset_utc_hour": pool_day_projection.get("reset_utc_hour"),
                "btc_per_hour": btc_per_hour,
                "sats_per_hour": _btc_to_sats(btc_per_hour),
                "btc_per_th_hour": btc_per_th_hour,
                "sats_per_th_hour": _sats_per_th_hour(btc_per_th_hour),
                "sats_per_th_day": current_sats_per_th_day,
                "sats_per_ph_day": _sats_per_ph_day(btc_per_th_hour),
                "rate_captured_at": rate_record_at,
                "rate_source": rate_source,
                "latest_rate_rejection_reason": latest_rate_rejection_reason,
                "hashes_last_hour": hashes_last_hour,
                "hashes_last_day": hashes_last_day,
                "stale_rejected_last_hour": stale_last_hour,
                "stale_rejected_last_day": stale_last_day,
                "stale_rejected_last_hour_percent": stale_last_hour_percent,
                "stale_rejected_last_day_percent": stale_last_day_percent,
                "stale_status": _stale_status(stale_last_hour_percent, stale_last_day_percent),
                "pool_hashrate_th_s": pool_hashrate_th_s,
                "pool_hashrate_source": pool_hashrate_source,
                "pool_hashrate_label": pool_hashrate_label,
                "pool_hashrate_is_f2pool": pool_hashrate_is_f2pool,
                "network_hashrate_th_s": network_hashrate_th_s,
                "current_difficulty": current_difficulty,
                "next_difficulty": next_difficulty,
                "difficulty_change_percent": difficulty_change_percent,
                "difficulty_adjustment_at": difficulty_adjustment_at,
                "network_context_source": network_context["source"],
                "network_context_label": network_context["label"],
                "network_context_is_f2pool": network_context["is_f2pool"],
                "shadow_signal": display_shadow.get("signal"),
                "profitability_ratio": display_profitability_ratio,
                "shadow_reason": shadow_reason,
                "baseline_mode": latest_baseline.get("mode"),
                "baseline_samples": latest_baseline.get("sample_count"),
                "baseline_btc_per_th_hour": baseline_btc_per_th_hour,
                "baseline_sats_per_th_day": _sats_per_th_day(baseline_btc_per_th_hour),
                "baseline_sats_per_ph_day": _sats_per_ph_day(baseline_btc_per_th_hour),
            },
            "baselines": mode_baselines,
            "baseline_audit": baseline_audit,
            "by_mode": by_mode,
            "history": [
                self._f2pool_history_row(record)
                for record in window_history[-144:]
            ],
            "pool_day_payouts": pool_day_payouts,
            "mode_changes": self._f2pool_mode_changes(normalized),
            "history_window_start": history_window_start.isoformat(),
            "history_window_hour": 2,
            "history_scope": "since_2am",
            "settlements": settlement,
            **meta,
        }

    def _normalize_f2pool_record(self, record: dict[str, Any]) -> dict[str, Any]:
        snapshot = record.get("snapshot") if isinstance(record.get("snapshot"), dict) else record
        safe_snapshot = self._safe_f2pool_snapshot(snapshot)
        captured_at = record.get("captured_at") or safe_snapshot.get("captured_at")
        return {
            "captured_at": captured_at,
            "miner_mode": record.get("miner_mode"),
            "mode_source": record.get("mode_source"),
            "snapshot": safe_snapshot,
            "rate": _mapping(record.get("rate")),
            "baseline": _mapping(record.get("baseline")),
            "shadow_decision": _mapping(record.get("shadow_decision")),
        }

    @staticmethod
    def _safe_f2pool_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
        raw = snapshot.get("raw") if isinstance(snapshot.get("raw"), dict) else {}
        safe_keys = {
            "captured_at",
            "currency",
            "mining_user",
            "hashrate_h_s",
            "hashrate_th_s",
            "hashes_last_hour",
            "hashes_last_day",
            "value_today",
            "balance",
            "paid",
            "paid_date",
            "today_paid",
            "value_last_day",
            "today_est_base",
            "today_est_tx_fee",
            "fixed_balance",
            "fixed_value",
            "value",
            "worker_length",
            "worker_length_online",
            "stale_hashes_rejected_last_hour",
            "stale_hashes_rejected_last_day",
            "worker_names",
            "pool_hashrate_h_s",
            "pool_hashrate_th_s",
            "pool_hashrate_source",
            "pool_hashrate_provider",
            "pool_hashrate_label",
            "pool_hashrate_estimate_source",
            "pool_hashrate_estimate_label",
            "pool_hashrate_estimate_h_s",
            "mempool_pool_hashrate_h_s",
            "mempool_pool_block_share_24h",
            "mempool_pool_block_share_1w",
            "f2pool_pool_hashrate_h_s",
            "f2pool_pool_hashrate_th_s",
            "f2pool_network_status_pool_hashrate_h_s",
            "f2pool_network_status_pool_hashrate_th_s",
            "pool_hashrate_f2pool_h_s",
            "pool_hashrate_f2pool_th_s",
            "network_hashrate_h_s",
            "network_hashrate_th_s",
            "global_hashrate_h_s",
            "global_hashrate_th_s",
            "f2pool_network_hashrate_h_s",
            "f2pool_network_hashrate_th_s",
            "f2pool_network_status_hashrate_h_s",
            "f2pool_network_status_hashrate_th_s",
            "f2pool_global_hashrate_h_s",
            "f2pool_global_hashrate_th_s",
            "current_difficulty",
            "network_difficulty",
            "difficulty",
            "f2pool_current_difficulty",
            "f2pool_difficulty",
            "f2pool_network_status_difficulty",
            "next_difficulty",
            "estimated_next_difficulty",
            "f2pool_next_difficulty",
            "f2pool_estimated_next_difficulty",
            "f2pool_network_status_next_difficulty",
            "difficulty_change_percent",
            "estimated_difficulty_change_percent",
            "next_difficulty_change_percent",
            "f2pool_difficulty_change_percent",
            "f2pool_estimated_difficulty_change_percent",
            "f2pool_network_status_difficulty_change_percent",
            "difficulty_adjustment_at",
            "difficulty_adjustment_time",
            "next_difficulty_time",
            "f2pool_difficulty_adjustment_at",
            "f2pool_difficulty_adjustment_time",
            "f2pool_next_difficulty_time",
            "network_context_source",
            "network_context_provider",
            "network_stats_source",
            "network_status_source",
            "pool_context_source",
            "pool_stats_source",
            "source_kind",
        }
        safe = {key: snapshot.get(key) for key in safe_keys if key in snapshot}
        for key in (
            "paid",
            "paid_date",
            "today_paid",
            "value_last_day",
            "today_est_base",
            "today_est_tx_fee",
            "fixed_balance",
            "fixed_value",
            "value",
            "pool_hashrate_h_s",
            "pool_hashrate_th_s",
            "pool_hashrate",
            "pool_hash_rate",
            "pool_rate_h_s",
            "pool_rate",
            "pool_hashrate_source",
            "pool_hashrate_provider",
            "pool_hashrate_label",
            "pool_hashrate_estimate_source",
            "pool_hashrate_estimate_label",
            "pool_hashrate_estimate_h_s",
            "mempool_pool_hashrate_h_s",
            "mempool_pool_block_share_24h",
            "mempool_pool_block_share_1w",
            "f2pool_pool_hashrate_h_s",
            "f2pool_pool_hashrate",
            "f2pool_network_status_pool_hashrate_h_s",
            "f2pool_network_status_pool_hashrate",
            "pool_hashrate_f2pool_h_s",
            "network_hashrate_h_s",
            "network_hashrate_th_s",
            "network_hashrate",
            "global_hashrate_h_s",
            "global_hashrate_th_s",
            "global_hashrate",
            "global_hash_rate",
            "f2pool_network_hashrate_h_s",
            "f2pool_network_hashrate",
            "f2pool_network_status_hashrate_h_s",
            "f2pool_network_status_hashrate",
            "f2pool_global_hashrate_h_s",
            "f2pool_global_hashrate",
            "current_difficulty",
            "network_difficulty",
            "difficulty",
            "f2pool_current_difficulty",
            "f2pool_difficulty",
            "f2pool_network_status_difficulty",
            "next_difficulty",
            "estimated_next_difficulty",
            "estimated_difficulty",
            "f2pool_next_difficulty",
            "f2pool_estimated_next_difficulty",
            "f2pool_network_status_next_difficulty",
            "difficulty_change_percent",
            "estimated_difficulty_change_percent",
            "next_difficulty_change_percent",
            "f2pool_difficulty_change_percent",
            "f2pool_estimated_difficulty_change_percent",
            "f2pool_network_status_difficulty_change_percent",
            "difficulty_adjustment_at",
            "difficulty_adjustment_time",
            "next_difficulty_time",
            "f2pool_difficulty_adjustment_at",
            "f2pool_difficulty_adjustment_time",
            "f2pool_next_difficulty_time",
            "network_context_source",
            "network_context_provider",
            "network_stats_source",
            "network_status_source",
            "pool_context_source",
            "pool_stats_source",
            "source_kind",
        ):
            if key not in safe and key in raw:
                safe[key] = raw[key]
        source = _safe_network_source_value(
            _first_value(
                {**raw, **safe},
                (
                    "network_context_source",
                    "network_context_provider",
                    "network_stats_source",
                    "network_status_source",
                    "pool_context_source",
                    "pool_stats_source",
                    "source_kind",
                    "source",
                ),
            )
        )
        if source:
            safe["network_context_source"] = source
        return safe

    @staticmethod
    def _f2pool_history_row(record: dict[str, Any]) -> dict[str, Any]:
        snapshot = _mapping(record.get("snapshot"))
        rate = _mapping(record.get("rate"))
        shadow = _mapping(record.get("shadow_decision"))
        return {
            "captured_at": record.get("captured_at"),
            "miner_mode": record.get("miner_mode") or "unknown",
            "hashrate_th_s": _number(snapshot.get("hashrate_th_s")),
            "estimated_today_sats": _btc_to_sats(_number(snapshot.get("value_today"))),
            "sats_per_hour": _btc_to_sats(_number(rate.get("btc_per_hour"))),
            "btc_per_th_hour": _number(rate.get("btc_per_th_hour")),
            "sats_per_th_day": _sats_per_th_day(_number(rate.get("btc_per_th_hour"))),
            "sample_usable_for_baseline": bool(rate.get("sample_usable_for_baseline")),
            "sample_rejection_reason": rate.get("sample_rejection_reason"),
            "shadow_signal": shadow.get("signal"),
            "profitability_ratio": _number(shadow.get("profitability_ratio")),
        }

    @staticmethod
    def _f2pool_pool_day_payouts(
        records: list[dict[str, Any]],
        *,
        limit: int = 8,
        reset_utc_hour: int = 0,
        settlement: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        by_pool_day: dict[str, dict[str, Any]] = {}
        ordered = sorted(records, key=lambda record: str(record.get("captured_at") or ""))
        reference_at = (
            ordered[-1].get("captured_at")
            if ordered
            else datetime.now().astimezone().isoformat()
        )
        reference_pool_day = _f2pool_pool_day_key(reference_at, reset_utc_hour)
        if _settlement_history_is_current(settlement, reference_pool_day):
            for row in settlement.get("history", []) if settlement else []:
                pool_day = _pool_day_date_key(row.get("pool_day") or row.get("settlement_time"))
                payout_btc = _number(row.get("amount_btc"))
                if (
                    not pool_day
                    or not _pool_day_in_recent_window(pool_day, reference_pool_day, days=14)
                    or payout_btc is None
                    or payout_btc <= 0
                ):
                    continue
                balance_btc = _number(row.get("balance_btc"))
                by_pool_day[pool_day] = {
                    "pool_day": pool_day,
                    "captured_at": row.get("settlement_time"),
                    "payout_btc": payout_btc,
                    "payout_sats": _btc_to_sats(payout_btc),
                    "balance_btc": balance_btc,
                    "balance_sats": _btc_to_sats(balance_btc),
                    "source": "settlement_csv",
                    "settlement_time": row.get("settlement_time"),
                    "avg_hashrate_per_day": row.get("avg_hashrate_per_day"),
                    "difficulty": row.get("difficulty"),
                    "description": row.get("description"),
                }

        payouts = sorted(
            by_pool_day.values(),
            key=lambda row: (str(row.get("pool_day") or ""), str(row.get("captured_at") or "")),
        )
        return payouts[-limit:]

    @staticmethod
    def _f2pool_mode_changes(records: list[dict[str, Any]], *, limit: int = 24) -> list[dict[str, Any]]:
        changes: list[dict[str, Any]] = []
        previous: dict[str, Any] | None = None
        ordered = sorted(records, key=lambda record: str(record.get("captured_at") or ""))
        for record in ordered:
            mode = _normalize_mode_key(record.get("miner_mode"))
            if mode == "unknown":
                continue
            if previous and previous["mode"] != mode:
                snapshot = _mapping(record.get("snapshot"))
                rate = _mapping(record.get("rate"))
                shadow = _mapping(record.get("shadow_decision"))
                changes.append(
                    {
                        "captured_at": record.get("captured_at"),
                        "from_mode": previous["mode"],
                        "to_mode": mode,
                        "previous_captured_at": previous.get("captured_at"),
                        "hashrate_th_s": _number(snapshot.get("hashrate_th_s")),
                        "sats_per_hour": _btc_to_sats(_number(rate.get("btc_per_hour"))),
                        "sats_per_th_day": _sats_per_th_day(_number(rate.get("btc_per_th_hour"))),
                        "shadow_signal": shadow.get("signal"),
                        "profitability_ratio": _number(shadow.get("profitability_ratio")),
                        "reason": _clip(shadow.get("reason"), 180),
                    }
                )
            previous = {"mode": mode, "captured_at": record.get("captured_at")}
        return changes[-limit:]

    def _nest_summary(
        self,
        readings: list[dict[str, Any]],
        meta: dict[str, int],
        monthly_runtime: dict[str, Any],
        poll_interval_seconds: float,
    ) -> dict[str, Any]:
        sanitized = [self._safe_nest_reading(reading) for reading in readings]
        sanitized = [reading for reading in sanitized if reading.get("captured_at")]
        latest = sanitized[-1] if sanitized else {}
        recent = sanitized[-60:]
        cooling_count = sum(
            1 for reading in recent
            if str(reading.get("hvac_status") or "").upper() == "COOLING"
        )
        temperatures = [
            value
            for value in (_number(reading.get("ambient_temp_f")) for reading in recent)
            if value is not None
        ]
        humidity = [
            value
            for value in (_number(reading.get("ambient_humidity_pct")) for reading in recent)
            if value is not None
        ]
        today_key = datetime.now().astimezone().date().isoformat()
        today_readings = [
            reading for reading in sanitized
            if _date_key(reading.get("captured_at")) == today_key
        ]
        recent_runtime = _hvac_runtime_minutes(recent, poll_interval_seconds=poll_interval_seconds)
        today_runtime = _hvac_runtime_minutes(today_readings, poll_interval_seconds=poll_interval_seconds)
        recent_measured_minutes = sum(
            recent_runtime.get(key, 0) or 0 for key in ("cooling", "heating", "idle")
        )
        today_measured_minutes = sum(
            today_runtime.get(key, 0) or 0 for key in ("cooling", "heating", "idle")
        )
        return {
            "latest": latest,
            "history": sanitized[-30:],
            "monthly_runtime": monthly_runtime,
            "summary": {
                "captured_at": latest.get("captured_at"),
                "hvac_status": latest.get("hvac_status"),
                "thermostat_mode": latest.get("thermostat_mode"),
                "ambient_temp_f": _number(latest.get("ambient_temp_f")),
                "ambient_humidity_pct": _number(latest.get("ambient_humidity_pct")),
                "cooling_readings_recent": cooling_count,
                "recent_readings": len(recent),
                "cooling_percent_recent": round(
                    recent_runtime.get("cooling", 0) / recent_measured_minutes * 100,
                    1,
                ) if recent_measured_minutes else 0,
                "today_date": today_key,
                "today_readings": len(today_readings),
                "today_cooling_minutes": today_runtime.get("cooling", 0),
                "today_heating_minutes": today_runtime.get("heating", 0),
                "today_idle_minutes": today_runtime.get("idle", 0),
                "today_measured_minutes": round(today_measured_minutes, 1),
                "recent_cooling_minutes": recent_runtime.get("cooling", 0),
                "recent_heating_minutes": recent_runtime.get("heating", 0),
                "recent_idle_minutes": recent_runtime.get("idle", 0),
                "recent_measured_minutes": round(recent_measured_minutes, 1),
                "average_temp_f_recent": round(sum(temperatures) / len(temperatures), 1) if temperatures else None,
                "average_humidity_recent": round(sum(humidity) / len(humidity), 1) if humidity else None,
                "connectivity_status": latest.get("connectivity_status"),
                "latest_monthly_runtime_minutes": monthly_runtime.get("latest", {}).get("total_runtime_minutes")
                if monthly_runtime.get("latest") else None,
                "latest_monthly_cool_minutes": monthly_runtime.get("latest", {}).get("cool_minutes")
                if monthly_runtime.get("latest") else None,
            },
            **meta,
        }

    @staticmethod
    def _safe_nest_reading(reading: dict[str, Any]) -> dict[str, Any]:
        return {
            "captured_at": reading.get("captured_at"),
            "custom_name": reading.get("custom_name"),
            "room": reading.get("room"),
            "hvac_status": reading.get("hvac_status"),
            "thermostat_mode": reading.get("thermostat_mode"),
            "ambient_temp_c": _number(reading.get("ambient_temp_c")),
            "ambient_temp_f": _number(reading.get("ambient_temp_f")),
            "ambient_humidity_pct": _number(reading.get("ambient_humidity_pct")),
            "heat_setpoint_c": _number(reading.get("heat_setpoint_c")),
            "cool_setpoint_c": _number(reading.get("cool_setpoint_c")),
            "eco_mode": reading.get("eco_mode"),
            "fan_timer_mode": reading.get("fan_timer_mode"),
            "fan_timer_timeout": reading.get("fan_timer_timeout"),
            "connectivity_status": reading.get("connectivity_status"),
        }

    @staticmethod
    def _settlement_summary(path: Path) -> dict[str, Any]:
        if not path.exists():
            return {"exists": False, "rows": 0, "latest": None, "file_last": None, "history": []}
        rows = 0
        newest = None
        newest_timestamp = None
        file_last = None
        history: list[dict[str, Any]] = []
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    rows += 1
                    settlement_time = _first_value(
                        row,
                        (
                            "Time of Settlement",
                            "Settlement Time",
                            "settlement_time",
                            "settlementTime",
                            "Time",
                        ),
                    )
                    avg_hashrate = _first_value(
                        row,
                        (
                            "Avg. Hashrate Per Day",
                            "Avg Hashrate Per Day",
                            "Average Hashrate Per Day",
                            "Avg. Hashrate",
                            "Average Hashrate",
                        ),
                    )
                    amount_total = _first_value(
                        row,
                        (
                            "Amount (Total)",
                            "Amount",
                            "amount_btc",
                            "amount",
                            "Revenue",
                            "Payout",
                        ),
                    )
                    amount_btc = _number(amount_total)
                    summary = {
                        "settlement_time": settlement_time,
                        "avg_hashrate_per_day": avg_hashrate,
                        "amount_total": amount_total,
                        "amount_btc": amount_btc,
                        "amount_sats": _btc_to_sats(amount_btc),
                        "unit": row.get("Unit"),
                        "difficulty": _first_value(row, ("Difficulty", "difficulty")),
                        "description": _first_value(row, ("Description", "description")),
                    }
                    summary["pool_day"] = _pool_day_date_key(summary.get("settlement_time"))
                    file_last = summary
                    parsed = _parse_datetime(summary.get("settlement_time"))
                    if summary.get("pool_day") and amount_btc is not None and amount_btc > 0:
                        history.append(summary)
                    if parsed is None:
                        continue
                    timestamp = parsed.astimezone().timestamp()
                    if newest_timestamp is None or timestamp > newest_timestamp:
                        newest = summary
                        newest_timestamp = timestamp
        except OSError:
            return {"exists": False, "rows": 0, "latest": None, "file_last": None}
        return {
            "exists": True,
            "rows": rows,
            "latest": newest or file_last,
            "file_last": file_last,
            "history": sorted(
                history,
                key=lambda row: (
                    str(row.get("pool_day") or ""),
                    str(row.get("settlement_time") or ""),
                ),
            ),
            "latest_source": "newest_settlement_time" if newest else "file_last",
        }

    @staticmethod
    def _nest_monthly_runtime_summary(path: Path) -> dict[str, Any]:
        if not path.exists():
            return {"exists": False, "rows": 0, "latest": None, "history": []}
        rows: list[dict[str, Any]] = []
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    month = row.get("month") or row.get("Month")
                    if not month:
                        continue
                    rows.append(
                        {
                            "month": month,
                            "total_runtime_minutes": _number(row.get("total_runtime_minutes")),
                            "cool_minutes": _number(row.get("cool_minutes")),
                            "heat_minutes": _number(row.get("heat_minutes")),
                            "daily_average_minutes": _number(row.get("daily_average_minutes")),
                            "comparison_text": _clip(row.get("comparison_text"), 160),
                            "leaves_earned": _number(row.get("leaves_earned")),
                            "source": row.get("source"),
                            "source_confidence": row.get("source_confidence"),
                            "notes": _clip(row.get("notes"), 160),
                        }
                    )
        except OSError:
            return {"exists": False, "rows": 0, "latest": None, "history": []}
        rows.sort(key=lambda item: str(item.get("month") or ""))
        return {
            "exists": True,
            "rows": len(rows),
            "latest": rows[-1] if rows else None,
            "history": rows[-12:],
        }


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip().replace(",", "")
        try:
            return float(text)
        except ValueError:
            match = re.search(r"-?\d+(?:\.\d+)?(?:e[+-]?\d+)?", text, re.IGNORECASE)
            if not match:
                return None
            try:
                return float(match.group(0))
            except ValueError:
                return None
    return None


def _first_number(values: dict[str, Any], keys: tuple[str, ...]) -> float | None:
    for key in keys:
        number = _number(values.get(key))
        if number is not None:
            return number
    return None


def _first_difficulty(values: dict[str, Any], keys: tuple[str, ...]) -> float | None:
    for key in keys:
        difficulty = _difficulty_value(values.get(key))
        if difficulty is not None:
            return difficulty
    return None


def _first_value(values: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        value = values.get(key)
        if value not in (None, ""):
            return value
    return None


def _safe_network_source_value(value: Any) -> str | None:
    if isinstance(value, dict):
        value = _first_value(value, ("kind", "name", "provider", "source", "label"))
    if value is None:
        return None
    text = str(value).strip()
    if not text or "://" in text:
        return None
    return _clip(text.replace("\\", "/"), 80)


def _safe_network_label_value(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or "://" in text:
        return None
    return _clip(text, 80)


def _network_source_label(source: str | None) -> str | None:
    text = (source or "").lower()
    if not text:
        return None
    if "mempool" in text:
        return "mempool.space public estimate"
    if "f2pool" in text:
        return "F2Pool Network Status"
    return text.replace("_", " ").replace("-", " ")


def _network_source_text(values: dict[str, Any]) -> str:
    source = _safe_network_source_value(
        _first_value(
            values,
            (
                "network_context_source",
                "network_context_provider",
                "network_stats_source",
                "network_status_source",
                "pool_context_source",
                "pool_stats_source",
                "source_kind",
            ),
        )
    )
    return (source or "").lower()


def _network_source_is_f2pool(values: dict[str, Any]) -> bool:
    return "f2pool" in _network_source_text(values)


def _network_context_payload(
    values: dict[str, Any],
    *,
    has_values: bool,
    is_f2pool: bool,
) -> dict[str, Any]:
    source_text = _network_source_text(values)
    if is_f2pool or "f2pool" in source_text:
        return {"source": "f2pool", "label": "F2Pool Network Status", "is_f2pool": True}
    if "mempool" in source_text:
        return {"source": "mempool_space", "label": "mempool.space public estimate", "is_f2pool": False}
    if source_text:
        label = source_text.replace("_", " ").replace("-", " ")
        return {"source": source_text, "label": label, "is_f2pool": False}
    if has_values:
        return {"source": "public_estimate", "label": "public network estimate", "is_f2pool": False}
    return {"source": None, "label": None, "is_f2pool": False}


def _hashrate_th_s_from_keys(
    values: dict[str, Any],
    *,
    th_keys: tuple[str, ...],
    h_keys: tuple[str, ...],
) -> float | None:
    for key in th_keys:
        th_value = _hashrate_th_s_value(values.get(key), default_unit="th")
        if th_value is not None:
            return th_value
    for key in h_keys:
        th_value = _hashrate_th_s_value(values.get(key), default_unit="h")
        if th_value is not None:
            return th_value
    return None


def _hashrate_th_s_value(value: Any, *, default_unit: str) -> float | None:
    number = _number(value)
    if number is None:
        return None
    unit = _unit_suffix(value, ("eh", "ph", "th", "gh", "mh", "kh", "h"))
    unit = unit or default_unit
    multipliers = {
        "eh": 1_000_000,
        "ph": 1_000,
        "th": 1,
        "gh": 0.001,
        "mh": 0.000001,
        "kh": 0.000000001,
        "h": 0.000000000001,
    }
    return number * multipliers.get(unit, multipliers[default_unit])


def _difficulty_value(value: Any) -> float | None:
    number = _number(value)
    if number is None:
        return None
    unit = _unit_suffix(value, ("e", "p", "t", "g", "m", "k"))
    multipliers = {
        "e": 1_000_000_000_000_000_000,
        "p": 1_000_000_000_000_000,
        "t": 1_000_000_000_000,
        "g": 1_000_000_000,
        "m": 1_000_000,
        "k": 1_000,
    }
    return number * multipliers.get(unit, 1)


def _unit_suffix(value: Any, units: tuple[str, ...]) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    for unit in units:
        if re.search(rf"(?<![a-z]){re.escape(unit)}(?:/s|ps)?(?![a-z])", text):
            return unit
    return None


def _clamped_hour(value: Any, *, default: int) -> int:
    number = _number(value)
    if number is None:
        return default
    return max(0, min(23, int(number)))


def _bool(value: Any, *, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1", "on"}


def _btc_to_sats(value: float | None) -> int | None:
    if value is None:
        return None
    return round(value * SATOSHIS_PER_BTC)


def _sats_per_th_hour(btc_per_th_hour: float | None) -> float | None:
    if btc_per_th_hour is None:
        return None
    return round(btc_per_th_hour * SATOSHIS_PER_BTC, 3)


def _sats_per_th_day(btc_per_th_hour: float | None) -> float | None:
    hourly = _sats_per_th_hour(btc_per_th_hour)
    if hourly is None:
        return None
    return round(hourly * 24, 3)


def _sats_per_ph_day(btc_per_th_hour: float | None) -> float | None:
    daily = _sats_per_th_day(btc_per_th_hour)
    if daily is None:
        return None
    return round(daily * 1_000, 3)


def _f2pool_pool_day_projection(
    *,
    captured_at: Any,
    value_today: float | None,
    btc_per_hour: float | None,
    reset_utc_hour: int,
) -> dict[str, Any]:
    captured = _parse_datetime(captured_at)
    reset_utc_hour = _clamped_hour(reset_utc_hour, default=0)
    if captured is None:
        return {"projected_btc": None, "hours_remaining": None, "reset_at": None, "reset_utc_hour": reset_utc_hour}

    captured_utc = captured.astimezone(timezone.utc)
    reset_utc = captured_utc.replace(hour=reset_utc_hour, minute=0, second=0, microsecond=0)
    if captured_utc >= reset_utc:
        reset_utc += timedelta(days=1)

    hours_remaining = max(0.0, (reset_utc - captured_utc).total_seconds() / 3600)
    projected = None
    if value_today is not None and btc_per_hour is not None and btc_per_hour >= 0:
        projected = value_today + (btc_per_hour * hours_remaining)

    return {
        "projected_btc": projected,
        "hours_remaining": round(hours_remaining, 3),
        "reset_at": reset_utc.astimezone(captured.tzinfo).isoformat(),
        "reset_utc_hour": reset_utc_hour,
    }


def _normalize_mode_key(value: Any) -> str:
    mode = str(value or "unknown").strip().lower().replace(" ", "_")
    return {
        "high": "super",
        "boost": "super",
        "performance": "super",
        "low": "eco",
        "economy": "eco",
    }.get(mode, mode or "unknown")


def _f2pool_mode_baselines(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    usable_rates: dict[str, list[float]] = {}
    scheduler_baselines: dict[str, dict[str, Any]] = {}
    latest_samples: dict[str, dict[str, Any]] = {}
    for record in records:
        rate = _mapping(record.get("rate"))
        baseline = _mapping(record.get("baseline"))
        mode = _normalize_mode_key(record.get("miner_mode") or baseline.get("mode"))
        btc_per_th_hour = _number(rate.get("btc_per_th_hour"))
        if mode != "unknown" and btc_per_th_hour and rate.get("sample_usable_for_baseline"):
            usable_rates.setdefault(mode, []).append(btc_per_th_hour)
            sample = _f2pool_baseline_sample_payload(record, btc_per_th_hour)
            if _sample_is_newer(sample, latest_samples.get(mode)):
                latest_samples[mode] = sample

        baseline_mode = _normalize_mode_key(baseline.get("mode") or mode)
        baseline_rate = _number(baseline.get("btc_per_th_hour_median"))
        if baseline_mode != "unknown" and baseline_rate:
            scheduler_baselines[baseline_mode] = {
                "mode": baseline_mode,
                "btc_per_th_hour": baseline_rate,
                "sample_count": _number(baseline.get("sample_count")),
                "source": "scheduler baseline",
            }

    summaries: dict[str, dict[str, Any]] = {}
    for mode, rates in usable_rates.items():
        baseline_rate = median(rates)
        summaries[mode] = _f2pool_baseline_payload(
            mode=mode,
            btc_per_th_hour=baseline_rate,
            sample_count=len(rates),
            source="recent usable samples",
            latest_sample=latest_samples.get(mode),
            accepted_sample_count=len(rates),
        )

    for mode, baseline in scheduler_baselines.items():
        scheduler_summary = _f2pool_baseline_payload(
            mode=mode,
            btc_per_th_hour=baseline["btc_per_th_hour"],
            sample_count=baseline.get("sample_count"),
            source=baseline["source"],
            latest_sample=latest_samples.get(mode),
        )
        recent_summary = summaries.get(mode)
        if recent_summary:
            scheduler_summary["recent_sample_count"] = recent_summary.get("sample_count")
            scheduler_summary["recent_sats_per_th_day"] = recent_summary.get("sats_per_th_day")
            scheduler_summary["accepted_sample_count"] = recent_summary.get("accepted_sample_count")
        summaries[mode] = scheduler_summary

    return summaries


def _f2pool_baseline_payload(
    *,
    mode: str,
    btc_per_th_hour: float,
    sample_count: float | int | None,
    source: str,
    latest_sample: dict[str, Any] | None = None,
    accepted_sample_count: int | None = None,
) -> dict[str, Any]:
    payload = {
        "mode": mode,
        "btc_per_th_hour": btc_per_th_hour,
        "sats_per_th_hour": _sats_per_th_hour(btc_per_th_hour),
        "sats_per_th_day": _sats_per_th_day(btc_per_th_hour),
        "sats_per_ph_day": _sats_per_ph_day(btc_per_th_hour),
        "sample_count": int(sample_count) if sample_count is not None else None,
        "source": source,
    }
    if latest_sample:
        payload["latest_accepted_sample"] = latest_sample
        payload["latest_accepted_at"] = latest_sample.get("captured_at")
        payload["latest_accepted_sats_per_th_day"] = latest_sample.get("sats_per_th_day")
        payload["latest_accepted_sample_source"] = latest_sample.get("sample_source")
    if accepted_sample_count is not None:
        payload["accepted_sample_count"] = int(accepted_sample_count)
    return payload


def _f2pool_baseline_sample_payload(
    record: dict[str, Any],
    btc_per_th_hour: float,
) -> dict[str, Any]:
    rate = _mapping(record.get("rate"))
    source = _mapping(record.get("source"))
    return {
        "captured_at": record.get("captured_at"),
        "btc_per_th_hour": btc_per_th_hour,
        "sats_per_th_hour": _sats_per_th_hour(btc_per_th_hour),
        "sats_per_th_day": _sats_per_th_day(btc_per_th_hour),
        "sample_source": rate.get("sample_source") or source.get("kind"),
    }


def _sample_is_newer(candidate: dict[str, Any], current: dict[str, Any] | None) -> bool:
    if not current:
        return True
    candidate_at = _parse_datetime(candidate.get("captured_at"))
    current_at = _parse_datetime(current.get("captured_at"))
    if candidate_at and current_at:
        return candidate_at > current_at
    if candidate_at and not current_at:
        return True
    return False


def _latest_f2pool_rate_record(
    records: list[dict[str, Any]],
    latest: dict[str, Any],
) -> dict[str, Any] | None:
    latest_mode = _normalize_mode_key(latest.get("miner_mode"))
    for record in reversed(records):
        if latest_mode != "unknown" and _normalize_mode_key(record.get("miner_mode")) != latest_mode:
            continue
        rate = _mapping(record.get("rate"))
        if _number(rate.get("btc_per_hour")) is None:
            continue
        if _number(rate.get("btc_per_th_hour")) is None:
            continue
        return record
    return None


def _f2pool_baseline_audit(
    latest: dict[str, Any],
    mode_baselines: dict[str, dict[str, Any]],
    f2pool_config: dict[str, Any],
    *,
    rate_record: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not latest:
        return {}

    baseline = _mapping(latest.get("baseline"))
    rate_source_record = rate_record or latest
    rate = _mapping(rate_source_record.get("rate"))
    shadow = _mapping(rate_source_record.get("shadow_decision"))
    latest_rate = _mapping(latest.get("rate"))
    miner_mode = _normalize_mode_key(latest.get("miner_mode") or baseline.get("mode"))
    baseline_mode = _normalize_mode_key(baseline.get("mode") or miner_mode)
    active_baseline = mode_baselines.get(baseline_mode) or mode_baselines.get(miner_mode)
    baseline_rate = _number(baseline.get("btc_per_th_hour_median"))
    if not active_baseline and baseline_mode != "unknown" and baseline_rate:
        active_baseline = _f2pool_baseline_payload(
            mode=baseline_mode,
            btc_per_th_hour=baseline_rate,
            sample_count=_number(baseline.get("sample_count")),
            source="scheduler baseline",
        )

    current_btc_per_th_hour = _number(rate.get("btc_per_th_hour"))
    current_sats_per_th_day = _sats_per_th_day(current_btc_per_th_hour)
    baseline_sats_per_th_day = _number(active_baseline.get("sats_per_th_day")) if active_baseline else None
    current_ratio = _number(shadow.get("profitability_ratio"))
    if current_ratio is None and current_sats_per_th_day is not None and baseline_sats_per_th_day:
        current_ratio = round(current_sats_per_th_day / baseline_sats_per_th_day, 4)

    enter_super_ratio = _number(f2pool_config.get("shadow_enter_super_ratio")) or 2.0
    hold_super_ratio = _number(f2pool_config.get("shadow_hold_super_ratio")) or 1.4
    exit_super_ratio = _number(f2pool_config.get("shadow_exit_super_ratio")) or 1.3
    min_samples = int(_number(f2pool_config.get("baseline_min_samples_per_mode")) or 24)
    sample_counts = []
    if active_baseline:
        for key in ("sample_count", "scheduler_sample_count"):
            value = _number(active_baseline.get(key))
            if value is not None:
                sample_counts.append(value)
    baseline_sample_count = _number(baseline.get("sample_count"))
    if baseline_sample_count is not None:
        sample_counts.append(baseline_sample_count)
    sample_count = max(sample_counts) if sample_counts else None
    sample_count_int = int(sample_count) if sample_count is not None else None

    if miner_mode == "super":
        trigger_label = "Hold Super"
        primary_ratio = hold_super_ratio
        secondary_label = "Return Eco"
        secondary_ratio = exit_super_ratio
    else:
        trigger_label = "Enter Super"
        primary_ratio = enter_super_ratio
        secondary_label = None
        secondary_ratio = None

    trigger_sats_per_th_day = (
        round(baseline_sats_per_th_day * primary_ratio, 3)
        if baseline_sats_per_th_day is not None
        else None
    )
    secondary_sats_per_th_day = (
        round(baseline_sats_per_th_day * secondary_ratio, 3)
        if baseline_sats_per_th_day is not None and secondary_ratio is not None
        else None
    )
    gap_sats_per_th_day = (
        round(current_sats_per_th_day - trigger_sats_per_th_day, 3)
        if current_sats_per_th_day is not None and trigger_sats_per_th_day is not None
        else None
    )
    ratio_to_trigger = (
        round(current_ratio / primary_ratio, 4)
        if current_ratio is not None and primary_ratio
        else None
    )

    status = "tracking"
    if not active_baseline:
        status = "no_baseline"
    elif sample_count_int is not None and sample_count_int < min_samples:
        status = "collecting_samples"
    elif current_ratio is None:
        status = "waiting_for_rate"
    elif miner_mode == "super" and current_ratio < exit_super_ratio:
        status = "below_return_eco_trigger"
    elif miner_mode == "super" and current_ratio >= hold_super_ratio:
        status = "above_hold_super_trigger"
    elif miner_mode == "super":
        status = "between_super_thresholds"
    elif current_ratio >= enter_super_ratio:
        status = "above_enter_super_trigger"
    else:
        status = "below_enter_super_trigger"

    rate_source = (
        "latest"
        if rate_source_record.get("captured_at") == latest.get("captured_at")
        else "recent_valid_same_mode"
    )
    latest_rate_rejection_reason = latest_rate.get("sample_rejection_reason")
    reason = shadow.get("reason")
    if rate_source != "latest" and latest_rate_rejection_reason:
        reason = (
            f"using most recent valid same-mode rate from {rate_source_record.get('captured_at')}; "
            f"latest sample {latest_rate_rejection_reason}"
        )

    return {
        "current_mode": miner_mode,
        "baseline_mode": baseline_mode,
        "current_btc_per_th_hour": current_btc_per_th_hour,
        "current_sats_per_th_day": current_sats_per_th_day,
        "current_ratio": current_ratio,
        "rate_captured_at": rate_source_record.get("captured_at"),
        "rate_source": rate_source,
        "latest_rate_rejection_reason": latest_rate_rejection_reason,
        "active_baseline": active_baseline,
        "min_samples_per_mode": min_samples,
        "sample_count": sample_count_int,
        "sample_status": "ready" if sample_count_int is not None and sample_count_int >= min_samples else "collecting",
        "trigger_label": trigger_label,
        "trigger_ratio": primary_ratio,
        "trigger_sats_per_th_day": trigger_sats_per_th_day,
        "secondary_trigger_label": secondary_label,
        "secondary_trigger_ratio": secondary_ratio,
        "secondary_trigger_sats_per_th_day": secondary_sats_per_th_day,
        "gap_sats_per_th_day": gap_sats_per_th_day,
        "ratio_to_trigger": ratio_to_trigger,
        "status": status,
        "shadow_signal": shadow.get("signal"),
        "reason": _clip(reason, 220),
    }


def _stale_rejection_percent(rejected: float | None, accepted: float | None) -> float | None:
    rejected = rejected or 0
    accepted = accepted or 0
    total = rejected + accepted
    if total <= 0:
        return None
    return round(rejected / total * 100, 2)


def _stale_status(hour_percent: float | None, day_percent: float | None) -> str:
    values = [value for value in (hour_percent, day_percent) if value is not None]
    if not values:
        return "unknown"
    worst = max(values)
    if worst < 0.5:
        return "low"
    if worst < 2:
        return "watch"
    return "high"


def _parse_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip())
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        return parsed.astimezone()
    return parsed


def _date_key(value: Any) -> str | None:
    parsed = _parse_datetime(value)
    if parsed is None:
        return None
    return parsed.astimezone().date().isoformat()


def _pool_day_date_key(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    match = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text)
    if match:
        year, month, day = (int(part) for part in match.groups())
        try:
            return datetime(year, month, day).date().isoformat()
        except ValueError:
            return None
    if re.fullmatch(r"\d{8}", text):
        try:
            return datetime(int(text[:4]), int(text[4:6]), int(text[6:])).date().isoformat()
        except ValueError:
            return None
    return _date_key(text)


def _pool_day_in_recent_window(pool_day: Any, reference_pool_day: Any, *, days: int) -> bool:
    pool_day_key = _pool_day_date_key(pool_day)
    reference_key = _pool_day_date_key(reference_pool_day)
    if not pool_day_key or not reference_key:
        return False
    try:
        pool_date = datetime.fromisoformat(pool_day_key).date()
        reference_date = datetime.fromisoformat(reference_key).date()
    except ValueError:
        return False
    return reference_date - timedelta(days=days) <= pool_date <= reference_date


def _settlement_history_is_current(
    settlement: dict[str, Any] | None,
    reference_pool_day: Any,
) -> bool:
    if not settlement or not settlement.get("history"):
        return False
    latest = settlement.get("latest") or {}
    latest_pool_day = latest.get("pool_day") or latest.get("settlement_time")
    return _pool_day_in_recent_window(latest_pool_day, reference_pool_day, days=2)


def _f2pool_pool_day_key(value: Any, reset_utc_hour: int) -> str | None:
    parsed = _parse_datetime(value)
    if parsed is None:
        return None
    reset_utc_hour = _clamped_hour(reset_utc_hour, default=0)
    shifted = parsed.astimezone(timezone.utc) - timedelta(hours=reset_utc_hour)
    return shifted.date().isoformat()


def _previous_f2pool_pool_day_key(value: Any, reset_utc_hour: int) -> str | None:
    parsed = _parse_datetime(value)
    if parsed is None:
        return None
    reset_utc_hour = _clamped_hour(reset_utc_hour, default=0)
    shifted = parsed.astimezone(timezone.utc) - timedelta(hours=reset_utc_hour, days=1)
    return shifted.date().isoformat()


def _operational_day_start(*, hour: int) -> datetime:
    now = datetime.now().astimezone()
    start = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if now < start:
        start -= timedelta(days=1)
    return start


def _record_at_or_after(value: Any, cutoff: datetime) -> bool:
    parsed = _parse_datetime(value)
    if parsed is None:
        return False
    return parsed.astimezone() >= cutoff


def _hvac_runtime_bucket(status: Any) -> str | None:
    normalized = str(status or "").strip().upper()
    if "COOL" in normalized:
        return "cooling"
    if "HEAT" in normalized:
        return "heating"
    if normalized in {"OFF", "IDLE", "INACTIVE"}:
        return "idle"
    return None


def _hvac_runtime_minutes(
    readings: list[dict[str, Any]],
    *,
    poll_interval_seconds: float,
) -> dict[str, float]:
    if len(readings) < 2:
        return {"cooling": 0, "heating": 0, "idle": 0}
    sorted_readings = sorted(readings, key=lambda reading: str(reading.get("captured_at") or ""))
    totals = {"cooling": 0.0, "heating": 0.0, "idle": 0.0}
    max_gap_seconds = max(300, poll_interval_seconds * 3)
    for previous, current in zip(sorted_readings, sorted_readings[1:]):
        previous_at = _parse_datetime(previous.get("captured_at"))
        current_at = _parse_datetime(current.get("captured_at"))
        if previous_at is None or current_at is None:
            continue
        seconds = (current_at - previous_at).total_seconds()
        if seconds <= 0 or seconds > max_gap_seconds:
            continue
        bucket = _hvac_runtime_bucket(previous.get("hvac_status"))
        if bucket in totals:
            totals[bucket] += seconds / 60
    return {key: round(value, 1) for key, value in totals.items()}


def _extract_tcp_command(value: Any) -> str | None:
    if value is None:
        return None
    match = re.search(r"(asc(?:set|get)\|[^\s,;]+(?:,[^\s,;]+)*)", str(value), re.IGNORECASE)
    if not match:
        return None
    return match.group(1).rstrip(".")


def _command_mode_label(command: str | None) -> str | None:
    if not command:
        return None
    lower = command.lower()
    if "workmode,set,0" in lower:
        return "Eco"
    if "workmode,set,1" in lower:
        return "Standard"
    if "workmode,set,2" in lower:
        return "Super"
    if "softoff" in lower:
        return "Off"
    if "softon" in lower:
        return "On"
    return None


def _summarize_scheduler_response(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    command = _extract_tcp_command(text)
    mode = _command_mode_label(command)
    lower = text.lower()
    if lower.startswith("dry run"):
        return f"Dry run: would set {mode}" if mode else "Dry run: command was not sent"
    if mode and any(token in lower for token in ("success", "ok", "accepted")):
        return f"Miner accepted {mode}"
    if mode:
        return f"Miner command: {mode}"
    return _clip(text, 120)


def _clip(value: Any, length: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if len(text) <= length:
        return text
    return f"{text[:length - 1]}..."


def _sanitize_log_line(value: str) -> str:
    value = re.sub(r"https?://\S+", _redact_url, value)
    value = re.sub(r"enterprises/[A-Za-z0-9_\-./]+", "enterprises/[redacted]", value)
    value = re.sub(r"energy_sites/\d+", "energy_sites/[redacted]", value)
    return value


def _redact_url(match: re.Match) -> str:
    url = match.group(0).rstrip('"')
    try:
        parsed = urlsplit(url)
    except ValueError:
        return "[redacted-url]"
    if not parsed.scheme or not parsed.netloc:
        return "[redacted-url]"
    return f"[{parsed.netloc}]"
