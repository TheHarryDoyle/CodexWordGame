import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time as unix_time
import uuid
from datetime import date, datetime, timedelta, time
from typing import Dict, Iterable, List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # pragma: no cover - Python < 3.9 fallback
    ZoneInfo = None
    ZoneInfoNotFoundError = Exception


class HealthSyncError(ValueError):
    def __init__(self, message: str, details: Optional[Dict] = None):
        super().__init__(message)
        self.details = details or {}


PROVIDER_CAPABILITIES = [
    {
        "key": "withings",
        "name": "Withings",
        "status": "needs_connection",
        "auth": "OAuth 2.0 required for live sync",
        "device_scope": "Body Scan, Body Comp, Body Cardio, BPM, Sleep, Thermo",
        "credential_env": [
            "CODEX_WITHINGS_CLIENT_ID",
            "CODEX_WITHINGS_CLIENT_SECRET",
        ],
        "metrics": [
            "weight",
            "body_composition",
            "segmental_body_composition",
            "standing_heart_rate",
            "vascular_age",
            "pulse_wave_velocity",
            "blood_pressure",
            "sleep",
            "temperature",
        ],
    },
    {
        "key": "google_health",
        "name": "Google Health",
        "status": "needs_connection",
        "auth": "Google OAuth and Google Health API scopes required for live sync",
        "device_scope": "Fitbit app, Pixel Watch, and Google Health API sources",
        "credential_env": [
            "CODEX_GOOGLE_HEALTH_CLIENT_ID",
        ],
        "metrics": [
            "steps",
            "distance",
            "active_minutes",
            "active_zone_minutes",
            "active_energy",
            "total_calories",
            "heart_rate",
            "weight",
            "body_fat",
            "exercise",
            "temperature",
            "sleep_stages",
        ],
    },
]


TOKEN_FILE_ENV = "CODEX_HEALTH_TOKEN_FILE"
DEFAULT_TOKEN_FILE = os.path.join("data", "health_tokens.json")
WITHINGS_AUTH_URL = "https://account.withings.com/oauth2_user/authorize2"
WITHINGS_API_ENDPOINT = "https://wbsapi.withings.net"
WITHINGS_DEFAULT_SCOPE = "user.info,user.metrics,user.activity"
WITHINGS_STATE_MAX_AGE = timedelta(minutes=15)
WITHINGS_SYNC_DAYS = 14
GOOGLE_HEALTH_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_HEALTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_HEALTH_API_ENDPOINT = "https://health.googleapis.com"
GOOGLE_FIT_API_ENDPOINT = "https://www.googleapis.com/fitness/v1"
GOOGLE_FIT_ESTIMATED_STEPS_SOURCE = (
    "derived:com.google.step_count.delta:com.google.android.gms:estimated_steps"
)
GOOGLE_FIT_STEP_TYPE = "com.google.step_count.delta"
GOOGLE_FIT_TIME_ZONE = os.environ.get("CODEX_HEALTH_TIME_ZONE", "America/Chicago")
GOOGLE_HEALTH_DEFAULT_SCOPE = " ".join(
    [
        "openid",
        "email",
        "profile",
        "https://www.googleapis.com/auth/fitness.activity.read",
        "https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
        "https://www.googleapis.com/auth/googlehealth.health_metrics_and_measurements.readonly",
        "https://www.googleapis.com/auth/googlehealth.sleep.readonly",
        "https://www.googleapis.com/auth/googlehealth.profile.readonly",
    ]
)
KG_TO_LB = 2.2046226218
GOOGLE_HEALTH_SYNC_DAYS = 14
METERS_TO_MILES = 1 / 1609.344
ACTIVE_ZONE_MINUTES_DAILY_GUIDE = 22
ACTIVE_ZONE_MINUTES_WEEKLY_GUIDE = 150
HEALTH_WORKOUT_METRIC_KEYS = {
    "exercise_session",
    "run_session",
    "strength_session",
    "walk_session",
    "workout_session",
}
GOOGLE_HEALTH_SLEEP_METRIC_KEYS = {
    "sleep_awake_duration",
    "sleep_deep_duration",
    "sleep_duration",
    "sleep_light_duration",
    "sleep_rem_duration",
    "sleep_score",
    "sleep_session",
}
HIDDEN_DASHBOARD_OBSERVATION_SQL = """
NOT (
    (provider = 'google_health' AND metric_key IN ('weight', 'body_fat_percent'))
    OR (provider = 'google_health' AND metric_key = 'steps' AND observation_id LIKE 'google-health-steps-raw-%')
    OR (provider = 'google_health' AND observation_id LIKE 'google-health-derived-%')
    OR (provider = 'google_health' AND metric_key = 'active_load')
    OR (provider = 'withings' AND metric_key = 'steps')
)
"""
HEALTH_METRIC_PROVIDER_PREFERENCE = {
    "weight": ["withings", "google_health"],
    "body_fat_percent": ["withings", "google_health"],
    "fat_mass": ["withings"],
    "muscle_mass": ["withings"],
    "bone_mass": ["withings"],
    "water_mass": ["withings"],
    "visceral_fat": ["withings"],
    "steps": ["google_health"],
    "walking_distance": ["google_health", "withings"],
    "active_minutes": ["google_health", "withings"],
    "active_zone_minutes": ["google_health"],
    "sleep_duration": ["withings", "google_health"],
    "sleep_score": ["withings", "google_health"],
    "sleep_light_duration": ["withings", "google_health"],
    "sleep_deep_duration": ["withings", "google_health"],
    "sleep_rem_duration": ["withings", "google_health"],
    "sleep_awake_duration": ["withings", "google_health"],
}
HEALTH_PROVIDER_SPECIFIC_TREND_METRICS = {"sleep_session"}
HEALTH_ADDITIVE_TREND_METRICS = {
    "steps",
    "walking_distance",
    "active_minutes",
    "active_zone_minutes",
    "active_energy",
    "total_calories",
}
HEALTH_PRIMARY_SLEEP_TREND_METRICS = {
    "sleep_duration",
    "sleep_light_duration",
    "sleep_deep_duration",
    "sleep_rem_duration",
    "sleep_awake_duration",
    "sleep_score",
}

GOOGLE_HEALTH_ROLLUP_SPECS = {
    "steps": {
        "value_field": "steps",
        "metric_key": "steps",
        "unit": "steps",
        "category": "activity",
        "round": 0,
    },
    "distance": {
        "value_field": "distance",
        "metric_key": "walking_distance",
        "unit": "mi",
        "category": "activity",
        "convert": "millimeters_to_miles",
        "round": 2,
    },
    "active-minutes": {
        "value_field": "activeMinutes",
        "metric_key": "active_minutes",
        "unit": "min",
        "category": "activity",
        "round": 1,
    },
    "active-zone-minutes": {
        "value_field": "activeZoneMinutes",
        "metric_key": "active_zone_minutes",
        "unit": "AZM",
        "category": "activity",
        "round": 1,
    },
    "active-energy-burned": {
        "value_field": "activeEnergyBurned",
        "metric_key": "active_energy",
        "unit": "kcal",
        "category": "activity",
        "round": 0,
    },
    "total-calories": {
        "value_field": "totalCalories",
        "metric_key": "total_calories",
        "unit": "kcal",
        "category": "activity",
        "round": 0,
    },
    "heart-rate": {
        "value_field": "heartRate",
        "metric_key": "heart_rate",
        "unit": "bpm",
        "category": "heart",
        "round": 1,
    },
    "core-body-temperature": {
        "value_field": "coreBodyTemperature",
        "metric_key": "body_temperature",
        "unit": "C",
        "category": "temperature",
        "round": 1,
    },
}


WITHINGS_MEASURE_TYPES = {
    1: {"metric_key": "weight", "unit": "lb", "category": "body", "convert": "kg_to_lb"},
    5: {"metric_key": "fat_free_mass", "unit": "lb", "category": "body_composition", "convert": "kg_to_lb"},
    6: {"metric_key": "body_fat_percent", "unit": "%", "category": "body_composition"},
    8: {"metric_key": "fat_mass", "unit": "lb", "category": "body_composition", "convert": "kg_to_lb"},
    9: {"metric_key": "blood_pressure_diastolic", "unit": "mmHg", "category": "blood_pressure"},
    10: {"metric_key": "blood_pressure_systolic", "unit": "mmHg", "category": "blood_pressure"},
    11: {"metric_key": "heart_rate", "unit": "bpm", "category": "heart"},
    12: {"metric_key": "body_temperature", "unit": "C", "category": "temperature"},
    54: {"metric_key": "muscle_mass", "unit": "lb", "category": "body_composition", "convert": "kg_to_lb"},
    71: {"metric_key": "body_temperature", "unit": "C", "category": "temperature"},
    73: {"metric_key": "skin_temperature", "unit": "C", "category": "temperature"},
    76: {"metric_key": "muscle_mass", "unit": "lb", "category": "body_composition", "convert": "kg_to_lb"},
    88: {"metric_key": "bone_mass", "unit": "lb", "category": "body_composition", "convert": "kg_to_lb"},
    91: {"metric_key": "pulse_wave_velocity", "unit": "m/s", "category": "heart"},
    123: {"metric_key": "vascular_age", "unit": "yr", "category": "heart"},
    130: {"metric_key": "visceral_fat", "unit": "", "category": "body_composition"},
    135: {"metric_key": "water_mass", "unit": "lb", "category": "body_composition", "convert": "kg_to_lb"},
}

WITHINGS_SLEEP_FIELDS = [
    "wakeupduration",
    "lightsleepduration",
    "deepsleepduration",
    "remsleepduration",
    "durationtosleep",
    "durationtowakeup",
    "hr_average",
    "hr_min",
    "hr_max",
    "rr_average",
    "rr_min",
    "rr_max",
    "sleep_score",
]
WITHINGS_SLEEP_STAGE_METRICS = {
    "lightsleepduration": "sleep_light_duration",
    "deepsleepduration": "sleep_deep_duration",
    "remsleepduration": "sleep_rem_duration",
    "wakeupduration": "sleep_awake_duration",
}

WITHINGS_ACTIVITY_FIELDS = [
    "steps",
    "distance",
    "elevation",
    "soft",
    "moderate",
    "intense",
    "active",
    "calories",
    "totalcalories",
    "hr_average",
    "hr_min",
    "hr_max",
]


DAILY_HEALTH_CHECKS = [
    {
        "key": "weight",
        "label": "Weigh-in",
        "description": "Today-only. Completed when a Withings or Google Health weight observation exists for the dashboard date.",
        "metric_keys": ["weight"],
        "required": True,
    },
    {
        "key": "morning_blood_pressure",
        "label": "Morning blood pressure",
        "description": "Today-only. Completed when systolic or diastolic blood pressure appears before noon on the dashboard date.",
        "metric_keys": ["blood_pressure_systolic", "blood_pressure_diastolic"],
        "required": True,
        "before": "12:00",
    },
    {
        "key": "walk",
        "label": "Walk tracked",
        "description": "Today-only. Completed when steps, walking distance, a walk session, or active minutes exist for the dashboard date.",
        "metric_keys": ["steps", "walk_session", "walking_distance", "active_minutes"],
        "required": True,
    },
    {
        "key": "sleep",
        "label": "Sleep captured",
        "description": "Today-only. Completed when a sleep duration, sleep score, or sleep session appears for the dashboard date.",
        "metric_keys": [
            "sleep_duration",
            "sleep_score",
            "sleep_deep_duration",
            "sleep_rem_duration",
            "sleep_session",
        ],
        "required": True,
    },
    {
        "key": "body_composition",
        "label": "Body composition",
        "description": "Optional today-only body-scan detail such as fat mass, muscle mass, or water mass.",
        "metric_keys": [
            "body_fat_percent",
            "fat_mass",
            "muscle_mass",
            "bone_mass",
            "water_mass",
            "visceral_fat",
        ],
        "required": False,
    },
    {
        "key": "temperature",
        "label": "Temperature",
        "description": "Optional today-only thermometer baseline when the device is used.",
        "metric_keys": ["body_temperature", "skin_temperature"],
        "required": False,
    },
    {
        "key": "workout",
        "label": "Workout tracked",
        "description": "Optional today-only tracked workout or strength session. Walks count under Walk tracked.",
        "metric_keys": ["workout_session", "run_session", "strength_session", "exercise_session"],
        "required": False,
    },
]


METRIC_LABELS = {
    "active_energy": "Active energy",
    "active_minutes": "Active minutes",
    "active_zone_minutes": "Active Zone Minutes",
    "blood_pressure_diastolic": "Diastolic BP",
    "blood_pressure_systolic": "Systolic BP",
    "body_fat_percent": "Body fat",
    "body_temperature": "Body temperature",
    "bone_mass": "Bone mass",
    "distance": "Distance",
    "exercise_session": "Exercise session",
    "fat_free_mass": "Fat-free mass",
    "fat_mass": "Fat mass",
    "heart_rate": "Heart rate",
    "muscle_mass": "Muscle mass",
    "pulse_wave_velocity": "Pulse wave velocity",
    "run_session": "Run session",
    "sleep_duration": "Sleep duration",
    "sleep_awake_duration": "Awake duration",
    "sleep_deep_duration": "Deep sleep",
    "sleep_light_duration": "Light sleep",
    "sleep_rem_duration": "REM sleep",
    "sleep_score": "Sleep score",
    "sleep_session": "Sleep session",
    "skin_temperature": "Skin temperature",
    "spo2": "Blood oxygen",
    "standing_heart_rate": "Standing heart rate",
    "strength_session": "Strength session",
    "steps": "Steps",
    "total_calories": "Energy burned",
    "vascular_age": "Vascular age",
    "visceral_fat": "Visceral fat",
    "walk_session": "Walk session",
    "walking_distance": "Distance",
    "water_mass": "Water mass",
    "weight": "Weight",
    "workout_session": "Workout session",
}


METRIC_CATEGORIES = {
    "active_energy": "activity",
    "active_minutes": "activity",
    "active_zone_minutes": "activity",
    "blood_pressure_diastolic": "blood_pressure",
    "blood_pressure_systolic": "blood_pressure",
    "body_fat_percent": "body_composition",
    "body_temperature": "temperature",
    "bone_mass": "body_composition",
    "distance": "activity",
    "exercise_session": "activity",
    "fat_free_mass": "body_composition",
    "fat_mass": "body_composition",
    "heart_rate": "heart",
    "muscle_mass": "body_composition",
    "pulse_wave_velocity": "heart",
    "run_session": "activity",
    "sleep_duration": "sleep",
    "sleep_awake_duration": "sleep",
    "sleep_deep_duration": "sleep",
    "sleep_light_duration": "sleep",
    "sleep_rem_duration": "sleep",
    "sleep_score": "sleep",
    "sleep_session": "sleep",
    "skin_temperature": "temperature",
    "spo2": "oxygen",
    "standing_heart_rate": "heart",
    "steps": "activity",
    "total_calories": "activity",
    "strength_session": "activity",
    "vascular_age": "heart",
    "visceral_fat": "body_composition",
    "walk_session": "activity",
    "walking_distance": "activity",
    "water_mass": "body_composition",
    "weight": "body",
    "workout_session": "activity",
}


HEALTH_TREND_METRICS = [
    "weight",
    "body_fat_percent",
    "blood_pressure_systolic",
    "blood_pressure_diastolic",
    "sleep_duration",
    "sleep_deep_duration",
    "sleep_rem_duration",
    "sleep_score",
    "steps",
    "walking_distance",
    "active_minutes",
    "active_zone_minutes",
    "active_energy",
    "total_calories",
    "body_temperature",
    "skin_temperature",
]

HEALTH_TREND_DAYS = 365
HEALTH_ACTIVITY_METRIC_SEMANTICS = [
    {
        "metric_key": "walking_distance",
        "label": "Distance",
        "meaning": "Google Health's reconciled daily Distance value. It is not estimated from steps.",
    },
    {
        "metric_key": "active_minutes",
        "label": "Active minutes",
        "meaning": "Whole minutes Google classified as light, moderate, or vigorous activity. It is not a workout timer, Active Zone Minutes, or steps divided by pace.",
    },
    {
        "metric_key": "active_energy",
        "label": "Active energy",
        "meaning": "Energy attributed to activity, excluding resting or basal energy.",
    },
    {
        "metric_key": "total_calories",
        "label": "Energy burned",
        "meaning": "Total energy burned, including resting and active energy; this matches Google Health's Energy Burned screen.",
    },
    {
        "metric_key": "active_zone_minutes",
        "label": "Active Zone Minutes",
        "meaning": "Heart-rate intensity credit: moderate activity earns 1 per minute, while vigorous or peak activity earns 2. This is separate from Fitbit Cardio Load and Readiness.",
    },
]


class HealthIntegrationStore:
    """Normalized local health observations for provider sync and daily evidence."""

    def __init__(self, activity_store):
        self.activity_store = activity_store
        self.initialize()

    def connect(self):
        return self.activity_store.connect()

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS health_observations (
                    observation_id TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    source_device TEXT NOT NULL DEFAULT '',
                    metric_key TEXT NOT NULL,
                    metric_label TEXT NOT NULL,
                    category TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    local_date TEXT NOT NULL,
                    value REAL,
                    value_text TEXT NOT NULL DEFAULT '',
                    unit TEXT NOT NULL DEFAULT '',
                    details_json TEXT NOT NULL DEFAULT '{}',
                    imported_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_health_observations_date
                    ON health_observations(local_date, metric_key);
                CREATE INDEX IF NOT EXISTS idx_health_observations_provider
                    ON health_observations(provider, local_date);

                CREATE TABLE IF NOT EXISTS health_sync_log (
                    sync_id TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    observations_seen INTEGER NOT NULL DEFAULT 0,
                    observations_inserted INTEGER NOT NULL DEFAULT 0,
                    message TEXT NOT NULL DEFAULT '',
                    details_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS health_oauth_state (
                    state TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_health_oauth_state_provider
                    ON health_oauth_state(provider, created_at);
                """
            )
        self.purge_demo_observations()

    def dashboard(self, target_date: Optional[date] = None) -> Dict:
        target_date = target_date or date.today()
        local_date = target_date.isoformat()
        recent_start = target_date.toordinal() - 13
        trend_start = target_date - timedelta(days=HEALTH_TREND_DAYS - 1)
        trend_placeholders = ",".join("?" for _ in HEALTH_TREND_METRICS)
        workout_placeholders = ",".join("?" for _ in HEALTH_WORKOUT_METRIC_KEYS)
        with self.connect() as connection:
            today_rows = [
                self._public_observation(row)
                for row in connection.execute(
                    f"""
                    SELECT * FROM health_observations
                      WHERE local_date = ?
                      AND {HIDDEN_DASHBOARD_OBSERVATION_SQL}
                    ORDER BY observed_at DESC, metric_key
                    """,
                    (local_date,),
                ).fetchall()
            ]
            recent_rows = [
                self._public_observation(row)
                for row in connection.execute(
                    f"""
                    SELECT * FROM health_observations
                    WHERE local_date >= ?
                      AND {HIDDEN_DASHBOARD_OBSERVATION_SQL}
                    ORDER BY observed_at DESC, metric_key
                    LIMIT 80
                    """,
                    (date.fromordinal(recent_start).isoformat(),),
                ).fetchall()
            ]
            recent_workout_rows = [
                self._public_observation(row)
                for row in connection.execute(
                    f"""
                    SELECT * FROM health_observations
                    WHERE local_date >= ?
                      AND {HIDDEN_DASHBOARD_OBSERVATION_SQL}
                      AND metric_key IN ({workout_placeholders})
                    ORDER BY observed_at DESC, metric_key
                    LIMIT 12
                    """,
                    (
                        date.fromordinal(recent_start).isoformat(),
                        *sorted(HEALTH_WORKOUT_METRIC_KEYS),
                    ),
                ).fetchall()
            ]
            day_rows = connection.execute(
                f"""
                SELECT local_date,
                       COUNT(*) AS observations,
                       COUNT(DISTINCT metric_key) AS metrics,
                       COUNT(DISTINCT provider) AS providers
                FROM health_observations
                WHERE local_date >= ?
                  AND {HIDDEN_DASHBOARD_OBSERVATION_SQL}
                GROUP BY local_date
                ORDER BY local_date DESC
                LIMIT 14
                """,
                (date.fromordinal(recent_start).isoformat(),),
            ).fetchall()
            trend_rows = connection.execute(
                f"""
                SELECT local_date,
                       provider,
                       metric_key,
                       unit,
                       observation_id,
                       observed_at,
                       details_json,
                       value,
                       1 AS samples
                FROM health_observations
                WHERE local_date >= ?
                  AND value IS NOT NULL
                  AND {HIDDEN_DASHBOARD_OBSERVATION_SQL}
                  AND metric_key IN ({trend_placeholders})
                ORDER BY local_date, provider, metric_key, observed_at
                """,
                (trend_start.isoformat(), *HEALTH_TREND_METRICS),
            ).fetchall()
            sync_rows = connection.execute(
                """
                SELECT * FROM health_sync_log
                ORDER BY started_at DESC
                LIMIT 5
                """
            ).fetchall()

        checks = self._daily_checks(today_rows)
        required = [item for item in checks if item["required"]]
        complete_required = sum(1 for item in required if item["complete"])
        trends = self._trend_series(trend_rows)
        return {
            "ok": True,
            "date": local_date,
            "providers": self.provider_statuses(),
            "automation_first": True,
            "fixture_import_enabled": False,
            "checks": checks,
            "required_complete": complete_required,
            "required_total": len(required),
            "optional_complete": sum(1 for item in checks if not item["required"] and item["complete"]),
            "observations_today": len(today_rows),
            "metrics_today": len({item["metric_key"] for item in today_rows}),
            "today_by_category": self._group_by_category(today_rows),
            "recent_observations": recent_rows,
            "recent_workouts": recent_workout_rows,
            "recent_days": [dict(row) for row in day_rows],
            "recent_day_status": self._recent_day_status(day_rows, target_date),
            "trends": trends,
            "active_zone_minutes_summary": self._active_zone_minutes_summary(trends, target_date),
            "activity_metric_semantics": HEALTH_ACTIVITY_METRIC_SEMANTICS,
            "trend_days": HEALTH_TREND_DAYS,
            "sync_log": [self._public_sync(row) for row in sync_rows],
        }

    def provider_statuses(self) -> List[Dict]:
        tokens = self._token_store()
        providers = []
        for provider in PROVIDER_CAPABILITIES:
            provider = {**provider}
            missing_env = self._missing_provider_credentials(provider)
            token_record = tokens.get(provider["key"], {})
            has_refresh = bool(token_record.get("refresh_token"))
            needs_google_health_scope = (
                provider["key"] == "google_health"
                and has_refresh
                and not self._google_health_token_has_health_scopes(token_record)
            )
            if needs_google_health_scope:
                connection_status = "ready_to_authorize"
                next_step = (
                    "Reconnect Google Health to grant the googlehealth read-only "
                    "scopes needed for daily rollups."
                )
            elif has_refresh:
                connection_status = "connected"
                if provider["key"] == "google_health":
                    if self._google_fit_token_has_activity_scope(token_record):
                        next_step = (
                            "Connected. Pull latest imports app-matching Google Fit "
                            "estimated steps plus Google Health observations."
                        )
                    else:
                        next_step = (
                            "Connected. Pull latest can sync fallback Google Health "
                            "steps. Reconnect once to grant fitness.activity.read for "
                            "app-matching step totals."
                        )
                else:
                    next_step = (
                        "Connected. Pull latest imports recent device observations "
                        "into the local dashboard."
                    )
            elif missing_env:
                connection_status = "needs_credentials"
                next_step = "Set local OAuth credentials before this source can connect."
            else:
                connection_status = "ready_to_authorize"
                if provider["key"] == "withings":
                    next_step = "Click Connect Withings and approve this local app."
                else:
                    next_step = (
                        "Click Connect from the Hub computer so Google's loopback "
                        "callback lands on this local app."
                    )
            status_payload = {
                "connection_status": connection_status,
                "missing_env": missing_env,
                "has_token": has_refresh,
                "next_step": next_step,
            }
            if has_refresh:
                status_payload.update(
                    {
                        "authorized_user_id": str(
                            token_record.get("userid")
                            or token_record.get("user_id")
                            or ""
                        ),
                        "scope": str(token_record.get("scope") or ""),
                        "token_expires_at": str(token_record.get("expires_at") or ""),
                    }
                )
                if provider["key"] == "google_health":
                    status_payload["has_fit_step_scope"] = (
                        self._google_fit_token_has_activity_scope(token_record)
                    )
            provider.update(status_payload)
            providers.append(provider)
        return providers

    def _missing_provider_credentials(self, provider: Dict) -> List[str]:
        credential_groups = provider.get("credential_env_groups") or []
        if credential_groups:
            for group in credential_groups:
                missing = [key for key in group if not os.environ.get(key)]
                if not missing:
                    return []
            return [key for key in credential_groups[0] if not os.environ.get(key)]
        return [
            key for key in provider.get("credential_env", [])
            if not os.environ.get(key)
        ]

    def begin_withings_authorization(self, redirect_uri: str = "") -> Dict:
        credentials = self._withings_credentials(redirect_uri)
        if credentials["missing"]:
            raise ValueError(
                "Withings credentials are missing: "
                + ", ".join(credentials["missing"])
            )

        state = f"withings-{uuid.uuid4().hex}"
        now = datetime.now().isoformat(timespec="seconds")
        scope = os.environ.get("CODEX_WITHINGS_SCOPE", WITHINGS_DEFAULT_SCOPE).strip()
        details = {
            "redirect_uri": credentials["redirect_uri"],
            "scope": scope,
        }
        with self.connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO health_oauth_state (
                    state, provider, created_at, details_json
                ) VALUES (?, ?, ?, ?)
                """,
                (state, "withings", now, json.dumps(details, sort_keys=True)),
            )

        authorization_url = (
            f"{WITHINGS_AUTH_URL}?"
            + urlencode(
                {
                    "response_type": "code",
                    "client_id": credentials["client_id"],
                    "scope": scope,
                    "redirect_uri": credentials["redirect_uri"],
                    "state": state,
                }
            )
        )
        return {
            "ok": True,
            "provider": "withings",
            "authorization_url": authorization_url,
            "state": state,
        }

    def complete_withings_authorization(self, code: str, state: str) -> Dict:
        code = str(code or "").strip()
        state = str(state or "").strip()
        if not code:
            raise ValueError("Withings did not return an authorization code.")
        state_details = self._consume_oauth_state("withings", state)
        credentials = self._withings_credentials(state_details.get("redirect_uri", ""))
        if credentials["missing"]:
            raise ValueError(
                "Withings credentials are missing: "
                + ", ".join(credentials["missing"])
            )

        token_body = self._request_withings_authorization_token(code, credentials)
        token_record = self._save_provider_token("withings", token_body)
        now = datetime.now().isoformat(timespec="seconds")
        self._record_sync_log(
            "withings",
            now,
            now,
            "connected",
            0,
            0,
            "Withings OAuth authorization completed.",
            {
                "userid": token_record.get("userid", ""),
                "scope": token_record.get("scope", ""),
            },
        )
        return {
            "ok": True,
            "provider": "withings",
            "message": "Withings is connected to this local app.",
            "user_id": token_record.get("userid", ""),
            "scope": token_record.get("scope", ""),
            "expires_at": token_record.get("expires_at", ""),
            "dashboard": self.dashboard(),
        }

    def begin_google_health_authorization(self, redirect_uri: str = "") -> Dict:
        credentials = self._google_health_credentials(redirect_uri)
        if credentials["missing"]:
            raise ValueError(
                "Google Health credentials are missing: "
                + ", ".join(credentials["missing"])
            )

        state = f"google-health-{uuid.uuid4().hex}"
        now = datetime.now().isoformat(timespec="seconds")
        code_verifier = self._google_health_code_verifier()
        code_challenge = self._google_health_code_challenge(code_verifier)
        scope = (
            os.environ.get("CODEX_GOOGLE_HEALTH_SCOPE")
            or GOOGLE_HEALTH_DEFAULT_SCOPE
        ).strip()
        details = {
            "redirect_uri": credentials["redirect_uri"],
            "scope": scope,
            "code_verifier": code_verifier,
        }
        with self.connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO health_oauth_state (
                    state, provider, created_at, details_json
                ) VALUES (?, ?, ?, ?)
                """,
                (
                    state,
                    "google_health",
                    now,
                    json.dumps(details, sort_keys=True),
                ),
            )

        authorization_url = (
            f"{GOOGLE_HEALTH_AUTH_URL}?"
            + urlencode(
                {
                    "response_type": "code",
                    "client_id": credentials["client_id"],
                    "scope": scope,
                    "redirect_uri": credentials["redirect_uri"],
                    "state": state,
                    "access_type": "offline",
                    "prompt": "consent",
                    "code_challenge": code_challenge,
                    "code_challenge_method": "S256",
                }
            )
        )
        return {
            "ok": True,
            "provider": "google_health",
            "authorization_url": authorization_url,
            "state": state,
        }

    def complete_google_health_authorization(self, code: str, state: str) -> Dict:
        code = str(code or "").strip()
        state = str(state or "").strip()
        if not code:
            raise ValueError("Google did not return an authorization code.")
        state_details = self._consume_oauth_state("google_health", state)
        credentials = self._google_health_credentials(
            state_details.get("redirect_uri", "")
        )
        if credentials["missing"]:
            raise ValueError(
                "Google Health credentials are missing: "
                + ", ".join(credentials["missing"])
            )

        token_body = self._request_google_health_authorization_token(
            code,
            credentials,
            state_details,
        )
        token_record = self._save_provider_token("google_health", token_body)
        now = datetime.now().isoformat(timespec="seconds")
        self._record_sync_log(
            "google_health",
            now,
            now,
            "connected",
            0,
            0,
            "Google Health OAuth authorization completed.",
            {
                "scope": token_record.get("scope", ""),
            },
        )
        return {
            "ok": True,
            "provider": "google_health",
            "message": "Google Health is connected to this local app.",
            "scope": token_record.get("scope", ""),
            "expires_at": token_record.get("expires_at", ""),
            "dashboard": self.dashboard(),
        }

    def sync_provider(self, provider_key: str) -> Dict:
        provider_key = self._clean_key(provider_key)
        providers = {provider["key"]: provider for provider in self.provider_statuses()}
        provider = providers.get(provider_key)
        if not provider:
            return {
                "ok": False,
                "message": "Unknown health provider.",
                "dashboard": self.dashboard(),
            }

        now = datetime.now().isoformat(timespec="seconds")
        if provider["connection_status"] != "connected":
            message = (
                f"{provider['name']} is not connected yet. "
                f"{provider['next_step']}"
            )
            self._record_sync_log(
                provider_key,
                now,
                now,
                "blocked",
                0,
                0,
                message,
                {"missing_env": provider.get("missing_env", [])},
            )
            return {
                "ok": False,
                "message": message,
                "provider": provider,
                "dashboard": self.dashboard(),
            }

        try:
            if provider_key == "withings":
                sync_result = self._sync_withings_observations()
                status = "completed"
                ok = True
                message = (
                    f"Withings sync checked {sync_result['observations_seen']} "
                    f"observations and added {sync_result['observations_inserted']} new rows."
                )
                details = sync_result["details"]
                observations_seen = sync_result["observations_seen"]
                observations_inserted = sync_result["observations_inserted"]
            elif provider_key == "google_health":
                sync_result = self._sync_google_health_observations()
                status = "completed"
                ok = True
                message = (
                    f"Google Health sync checked {sync_result['observations_seen']} "
                    f"observations and refreshed {sync_result['observations_inserted']} rows."
                )
                details = sync_result["details"]
                observations_seen = sync_result["observations_seen"]
                observations_inserted = sync_result["observations_inserted"]
            else:
                status = "pending_connector"
                ok = False
                message = (
                    f"{provider['name']} has local token metadata, but live API "
                    "fetching is not implemented in this slice yet."
                )
                details = {}
                observations_seen = 0
                observations_inserted = 0
        except HealthSyncError as exc:
            status = "failed"
            ok = False
            message = str(exc)
            details = exc.details
            observations_seen = 0
            observations_inserted = 0
        except ValueError as exc:
            status = "failed"
            ok = False
            message = str(exc)
            details = getattr(exc, "details", {}) or {}
            observations_seen = 0
            observations_inserted = 0

        self._record_sync_log(
            provider_key,
            now,
            datetime.now().isoformat(timespec="seconds"),
            status,
            observations_seen,
            observations_inserted,
            message,
            details,
        )
        return {
            "ok": ok,
            "message": message,
            "provider": provider,
            "observations_seen": observations_seen,
            "observations_inserted": observations_inserted,
            "dashboard": self.dashboard(),
        }

    def _token_store(self) -> Dict:
        token_file = self._token_file()
        try:
            with open(token_file, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (FileNotFoundError, OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def _token_file(self) -> str:
        return os.environ.get(TOKEN_FILE_ENV, DEFAULT_TOKEN_FILE)

    def _write_token_store(self, data: Dict) -> None:
        token_file = self._token_file()
        directory = os.path.dirname(token_file)
        if directory:
            os.makedirs(directory, exist_ok=True)
        temp_file = f"{token_file}.tmp"
        with open(temp_file, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temp_file, token_file)

    def _save_provider_token(self, provider_key: str, token_body: Dict) -> Dict:
        now = datetime.now()
        expires_in = self._integer_or_zero(token_body.get("expires_in"))
        expires_at = (
            now + timedelta(seconds=expires_in)
            if expires_in
            else now
        ).isoformat(timespec="seconds")
        token_record = {
            "provider": provider_key,
            "userid": str(token_body.get("userid") or token_body.get("user_id") or ""),
            "access_token": str(token_body.get("access_token") or ""),
            "refresh_token": str(token_body.get("refresh_token") or ""),
            "scope": str(token_body.get("scope") or ""),
            "token_type": str(token_body.get("token_type") or "Bearer"),
            "expires_in": expires_in,
            "expires_at": expires_at,
            "obtained_at": now.isoformat(timespec="seconds"),
        }
        if not token_record["refresh_token"]:
            raise ValueError(
                f"{self._provider_display_name(provider_key)} did not return a refresh token."
            )
        if not token_record["access_token"]:
            raise ValueError(
                f"{self._provider_display_name(provider_key)} did not return an access token."
            )
        tokens = self._token_store()
        tokens[provider_key] = token_record
        self._write_token_store(tokens)
        return token_record

    def _consume_oauth_state(self, provider: str, state: str) -> Dict:
        provider_name = self._provider_display_name(provider)
        if not state:
            raise ValueError(f"{provider_name} OAuth state is missing.")
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM health_oauth_state
                WHERE provider = ? AND state = ?
                """,
                (provider, state),
            ).fetchone()
            connection.execute(
                "DELETE FROM health_oauth_state WHERE provider = ? AND state = ?",
                (provider, state),
            )
        if not row:
            raise ValueError(f"{provider_name} OAuth state did not match this local session.")
        try:
            created_at = datetime.fromisoformat(str(row["created_at"]))
        except ValueError as exc:
            raise ValueError(f"{provider_name} OAuth state was unreadable.") from exc
        if datetime.now() - created_at > WITHINGS_STATE_MAX_AGE:
            raise ValueError(f"{provider_name} OAuth state expired. Start Connect again.")
        return self._loads(str(row["details_json"]))

    def _provider_display_name(self, provider_key: str) -> str:
        for provider in PROVIDER_CAPABILITIES:
            if provider["key"] == provider_key:
                return provider["name"]
        return str(provider_key or "Health provider").replace("_", " ").title()

    def _google_health_credentials(self, redirect_uri: str = "") -> Dict:
        client_id = os.environ.get("CODEX_GOOGLE_HEALTH_CLIENT_ID", "").strip()
        client_secret = os.environ.get("CODEX_GOOGLE_HEALTH_CLIENT_SECRET", "").strip()
        redirect_value = (
            redirect_uri
            or os.environ.get("CODEX_GOOGLE_HEALTH_REDIRECT_URI", "")
            or self._default_google_health_redirect_uri()
        )
        missing = []
        if not client_id:
            missing.append("CODEX_GOOGLE_HEALTH_CLIENT_ID")
        return {
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": str(redirect_value).strip(),
            "missing": missing,
        }

    def _google_health_token_has_health_scopes(self, token_record: Dict) -> bool:
        scope = str(token_record.get("scope") or "").strip()
        if not scope:
            return True
        return any("googlehealth." in item for item in scope.split())

    def _google_fit_token_has_activity_scope(self, token_record: Dict) -> bool:
        scope = str(token_record.get("scope") or "").strip()
        if not scope:
            return False
        return "https://www.googleapis.com/auth/fitness.activity.read" in scope.split()

    def _default_google_health_redirect_uri(self) -> str:
        port = str(os.environ.get("CODEX_PORT", "8000") or "8000").strip() or "8000"
        return f"http://127.0.0.1:{port}/api/health/google/callback"

    def _google_health_code_verifier(self) -> str:
        return secrets.token_urlsafe(64)[:128]

    def _google_health_code_challenge(self, code_verifier: str) -> str:
        digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
        return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")

    def _request_google_health_authorization_token(
        self,
        code: str,
        credentials: Dict,
        state_details: Dict,
    ) -> Dict:
        params = {
            "client_id": credentials["client_id"],
            "code": code,
            "code_verifier": str(state_details.get("code_verifier") or ""),
            "grant_type": "authorization_code",
            "redirect_uri": credentials["redirect_uri"],
        }
        if credentials.get("client_secret"):
            params["client_secret"] = credentials["client_secret"]
        body = self._google_health_post(GOOGLE_HEALTH_TOKEN_URL, params)
        if not body.get("scope") and state_details.get("scope"):
            body["scope"] = state_details["scope"]
        return body

    def _ensure_google_health_access_token(self) -> Dict:
        token_record = self._token_store().get("google_health") or {}
        if not token_record.get("refresh_token"):
            raise ValueError("Google Health is not connected yet.")
        expires_at = self._parse_datetime(str(token_record.get("expires_at") or ""))
        if (
            token_record.get("access_token")
            and expires_at
            and expires_at > datetime.now() + timedelta(minutes=10)
        ):
            return token_record
        return self._refresh_google_health_access_token(token_record)

    def _refresh_google_health_access_token(self, token_record: Dict) -> Dict:
        credentials = self._google_health_credentials()
        if credentials["missing"]:
            raise ValueError(
                "Google Health credentials are missing: "
                + ", ".join(credentials["missing"])
            )
        params = {
            "client_id": credentials["client_id"],
            "grant_type": "refresh_token",
            "refresh_token": token_record.get("refresh_token", ""),
        }
        if credentials.get("client_secret"):
            params["client_secret"] = credentials["client_secret"]
        body = self._google_health_post(GOOGLE_HEALTH_TOKEN_URL, params)
        if not body.get("refresh_token"):
            body["refresh_token"] = token_record.get("refresh_token", "")
        if not body.get("scope") and token_record.get("scope"):
            body["scope"] = token_record["scope"]
        if not body.get("userid") and token_record.get("userid"):
            body["userid"] = token_record["userid"]
        refreshed = self._save_provider_token("google_health", body)
        metadata = {
            key: token_record[key]
            for key in ("user_id", "email")
            if token_record.get(key)
        }
        if metadata:
            refreshed = self._update_provider_token_metadata("google_health", metadata)
        return refreshed

    def _verify_google_health_account(self) -> Dict:
        token_record = self._ensure_google_health_access_token()
        account = self._google_health_get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            token_record.get("access_token", ""),
        )
        metadata = {
            key: account[key]
            for key in ("sub", "email")
            if account.get(key)
        }
        if metadata:
            account = {
                **account,
                **self._update_provider_token_metadata(
                    "google_health",
                    {
                        "user_id": metadata.get("sub", ""),
                        "email": metadata.get("email", ""),
                    },
                ),
            }
        return account

    def _sync_google_health_observations(self) -> Dict:
        account = self._verify_google_health_account()
        token_record = self._ensure_google_health_access_token()
        if not self._google_health_token_has_health_scopes(token_record):
            raise ValueError(
                "Google Health token was created with old or incomplete scopes. "
                "Click Connect again to grant googlehealth read-only scopes."
            )
        access_token = token_record.get("access_token", "")
        end_date = date.today()
        start_date = end_date - timedelta(days=GOOGLE_HEALTH_SYNC_DAYS - 1)
        observations: List[Dict] = []
        details = {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "sources": {},
            "errors": {},
            **{
                key: value
                for key, value in {
                    "email": account.get("email", ""),
                    "user_id": account.get("sub", "") or account.get("user_id", ""),
                }.items()
                if value
            },
        }

        observations.extend(
            self._google_health_step_source_observations(
                access_token,
                start_date,
                end_date,
                details,
                self._google_fit_token_has_activity_scope(token_record),
            )
        )
        observations.extend(
            self._google_health_list_source_observations(
                "sleep",
                access_token,
                start_date,
                end_date,
                details,
            )
        )
        observations.extend(
            self._google_health_list_source_observations(
                "exercise",
                access_token,
                start_date,
                end_date,
                details,
            )
        )

        for data_type in GOOGLE_HEALTH_ROLLUP_SPECS:
            if data_type == "steps":
                continue
            observations.extend(
                self._google_health_rollup_source_observations(
                    data_type,
                    access_token,
                    start_date,
                    end_date,
                    details,
                )
            )

        if not observations and details["errors"]:
            raise HealthSyncError(
                self._source_error_summary(
                    "Google Health sync could not fetch any sources",
                    details["errors"],
                ),
                details,
            )

        normalized = [self._normalize_observation(item, "google_health") for item in observations]
        refresh = self._refresh_google_health_observations(
            normalized,
            details,
            start_date,
            end_date,
        )
        details["legacy_activity_rows_removed"] = refresh["legacy_rows_removed"]
        details["metrics_replaced"] = refresh["metrics_replaced"]
        details["steps_replaced"] = refresh["metrics_replaced"].get("steps", 0)
        inserted = refresh["observations_refreshed"]
        return {
            "observations_seen": len(normalized),
            "observations_inserted": inserted,
            "details": details,
        }

    def _google_health_rollup_source_observations(
        self,
        data_type: str,
        access_token: str,
        start_date: date,
        end_date: date,
        details: Dict,
    ) -> List[Dict]:
        try:
            body = self._google_health_rollup(
                data_type,
                access_token,
                start_date,
                end_date,
            )
        except ValueError as exc:
            details["sources"][data_type] = 0
            details["errors"][data_type] = str(exc)
            error_details = getattr(exc, "details", {}) or {}
            if error_details:
                details.setdefault("google_health_debug", {})[data_type] = error_details
            return []
        observations = self._google_health_rollup_observations(data_type, body)
        details["sources"][data_type] = len(observations)
        return observations

    def _google_health_step_source_observations(
        self,
        access_token: str,
        start_date: date,
        end_date: date,
        details: Dict,
        prefer_fit_estimated_steps: bool,
    ) -> List[Dict]:
        if prefer_fit_estimated_steps:
            try:
                body = self._google_fit_estimated_steps(start_date, end_date, access_token)
            except ValueError as exc:
                details["errors"]["fitness_estimated_steps"] = str(exc)
                error_details = getattr(exc, "details", {}) or {}
                if error_details:
                    details.setdefault("google_health_debug", {})["fitness_estimated_steps"] = error_details
            else:
                observations = self._google_fit_estimated_step_observations(body)
                details["sources"]["fitness_estimated_steps"] = len(observations)
                details["sources"]["steps"] = len(observations)
                details["step_diagnostics"] = self._google_fit_step_diagnostics(
                    observations,
                    body,
                )
                details["step_diagnostics"]["fit_estimated_steps_available"] = True
                self._add_google_health_rollup_step_comparison(
                    access_token,
                    start_date,
                    end_date,
                    details,
                )
                self._add_google_health_raw_step_comparison(
                    access_token,
                    start_date,
                    end_date,
                    details,
                )
                return observations

        details.setdefault("step_diagnostics", {})["fit_estimated_steps_available"] = False
        if not prefer_fit_estimated_steps:
            details["step_diagnostics"]["missing_scope"] = (
                "https://www.googleapis.com/auth/fitness.activity.read"
            )
        try:
            body = self._google_health_rollup("steps", access_token, start_date, end_date)
        except ValueError as exc:
            details["sources"]["steps"] = 0
            details["errors"]["steps"] = str(exc)
            error_details = getattr(exc, "details", {}) or {}
            if error_details:
                details.setdefault("google_health_debug", {})["steps"] = error_details
            fallback = self._google_health_list_step_source_observations(
                access_token,
                start_date,
                end_date,
                details,
            )
            details.setdefault("step_diagnostics", {})["fallback_reason"] = str(exc)
            return fallback

        observations = self._google_health_rollup_observations("steps", body)
        details["sources"]["steps"] = len(observations)
        details["step_diagnostics"] = self._google_health_rollup_step_diagnostics(
            observations,
            body,
        )
        self._add_google_health_raw_step_comparison(
            access_token,
            start_date,
            end_date,
            details,
        )
        return observations

    def _google_fit_estimated_steps(
        self,
        start_date: date,
        end_date: date,
        access_token: str,
    ) -> Dict:
        url = f"{GOOGLE_FIT_API_ENDPOINT}/users/me/dataset:aggregate"
        payload = {
            "aggregateBy": [
                {
                    "dataTypeName": GOOGLE_FIT_STEP_TYPE,
                    "dataSourceId": GOOGLE_FIT_ESTIMATED_STEPS_SOURCE,
                }
            ],
            "bucketByTime": {
                "period": {
                    "type": "day",
                    "value": 1,
                    "timeZoneId": GOOGLE_FIT_TIME_ZONE,
                }
            },
            "startTimeMillis": self._google_fit_day_start_millis(start_date),
            "endTimeMillis": self._google_fit_range_end_millis(end_date),
        }
        try:
            return self._google_health_json_post(url, payload, access_token)
        except ValueError as exc:
            diagnostic = dict(getattr(exc, "details", {}) or {})
            diagnostic["request"] = {
                "data_type": "estimated_steps",
                "method": "POST",
                "url": url,
                "payload": payload,
            }
            raise HealthSyncError(str(exc), diagnostic) from exc

    def _google_fit_estimated_step_observations(self, body: Dict) -> List[Dict]:
        observations = []
        for bucket in body.get("bucket") or []:
            if not isinstance(bucket, dict):
                continue
            value = self._google_fit_bucket_step_value(bucket)
            if value is None or value == 0:
                continue
            day = self._google_fit_day_from_millis(bucket.get("startTimeMillis"))
            if not day:
                continue
            observed_at = self._google_fit_observed_at(bucket.get("endTimeMillis"), day)
            observations.append(
                {
                    "observation_id": f"google-fit-estimated-steps-{day}",
                    "provider": "google_health",
                    "source_device": "Google Fit estimated steps",
                    "metric_key": "steps",
                    "metric_label": METRIC_LABELS["steps"],
                    "category": "activity",
                    "observed_at": observed_at,
                    "local_date": day,
                    "value": int(round(value)),
                    "unit": "steps",
                    "details": {
                        "source_data_type": GOOGLE_FIT_STEP_TYPE,
                        "data_source_id": GOOGLE_FIT_ESTIMATED_STEPS_SOURCE,
                        "import_method": "fitness.dataset.aggregate",
                        "time_zone": GOOGLE_FIT_TIME_ZONE,
                    },
                }
            )
        return observations

    def _google_fit_bucket_step_value(self, bucket: Dict) -> Optional[float]:
        for dataset in bucket.get("dataset") or []:
            if not isinstance(dataset, dict):
                continue
            for point in dataset.get("point") or []:
                if not isinstance(point, dict):
                    continue
                for value in point.get("value") or []:
                    if not isinstance(value, dict):
                        continue
                    steps = self._number_from_keys(value, ("intVal", "fpVal", "value"))
                    if steps is not None:
                        return steps
        return None

    def _google_fit_step_diagnostics(self, observations: List[Dict], body: Dict) -> Dict:
        days = []
        total_steps = 0
        for observation in observations:
            value = int(round(float(observation.get("value") or 0)))
            total_steps += value
            days.append(
                {
                    "date": observation.get("local_date") or "",
                    "steps": value,
                    "method": "fitness.dataset.aggregate",
                    "data_source_id": GOOGLE_FIT_ESTIMATED_STEPS_SOURCE,
                }
            )
        return {
            "method": "fitness.dataset.aggregate",
            "data_source_id": GOOGLE_FIT_ESTIMATED_STEPS_SOURCE,
            "time_zone": GOOGLE_FIT_TIME_ZONE,
            "total_steps": total_steps,
            "days": days,
            "buckets": len(body.get("bucket") or []),
        }

    def _add_google_health_rollup_step_comparison(
        self,
        access_token: str,
        start_date: date,
        end_date: date,
        details: Dict,
    ) -> None:
        try:
            body = self._google_health_rollup("steps", access_token, start_date, end_date)
        except ValueError as exc:
            diagnostics = details.setdefault("step_diagnostics", {})
            diagnostics["google_health_rollup_error"] = str(exc)
            error_details = getattr(exc, "details", {}) or {}
            if error_details:
                details.setdefault("google_health_debug", {})["steps"] = error_details
            return
        rollup_observations = self._google_health_rollup_observations("steps", body)
        rollup_diagnostics = self._google_health_rollup_step_diagnostics(
            rollup_observations,
            body,
        )
        diagnostics = details.setdefault("step_diagnostics", {})
        diagnostics["google_health_rollup"] = rollup_diagnostics
        diagnostics["fit_vs_google_health_rollup_days"] = (
            self._google_health_step_diagnostic_comparison(
                diagnostics,
                rollup_diagnostics,
                "fit_estimated_steps",
                "google_health_rollup_steps",
            )
        )

    def _google_health_list_step_source_observations(
        self,
        access_token: str,
        start_date: date,
        end_date: date,
        details: Dict,
    ) -> List[Dict]:
        try:
            body = self._google_health_data_points(
                "steps",
                access_token,
                self._google_health_list_filter("steps", start_date, end_date),
                10000,
            )
        except ValueError as exc:
            details["sources"]["steps"] = 0
            details["errors"]["steps_raw_list"] = str(exc)
            error_details = getattr(exc, "details", {}) or {}
            if error_details:
                details.setdefault("google_health_debug", {})["steps_raw_list"] = error_details
            return []
        observations = self._google_health_step_observations(body)
        details["sources"]["steps"] = len(observations)
        details["step_diagnostics"] = self._google_health_step_diagnostics(observations)
        details["step_diagnostics"]["fallback_import"] = True
        return observations

    def _add_google_health_raw_step_comparison(
        self,
        access_token: str,
        start_date: date,
        end_date: date,
        details: Dict,
    ) -> None:
        try:
            body = self._google_health_data_points(
                "steps",
                access_token,
                self._google_health_list_filter("steps", start_date, end_date),
                10000,
            )
        except ValueError as exc:
            diagnostics = details.setdefault("step_diagnostics", {})
            diagnostics["raw_list_error"] = str(exc)
            error_details = getattr(exc, "details", {}) or {}
            if error_details:
                details.setdefault("google_health_debug", {})["steps_raw_list"] = error_details
            return
        raw_observations = self._google_health_step_observations(body)
        raw_diagnostics = self._google_health_step_diagnostics(raw_observations)
        diagnostics = details.setdefault("step_diagnostics", {})
        diagnostics["raw_data_points"] = raw_diagnostics
        diagnostics["rollup_vs_raw_days"] = self._google_health_step_diagnostic_comparison(
            diagnostics,
            raw_diagnostics,
        )

    def _google_health_list_source_observations(
        self,
        data_type: str,
        access_token: str,
        start_date: date,
        end_date: date,
        details: Dict,
    ) -> List[Dict]:
        try:
            body = self._google_health_data_points(
                data_type,
                access_token,
                self._google_health_list_filter(data_type, start_date, end_date),
                25 if data_type in {"sleep", "exercise"} else 10000,
            )
        except ValueError as exc:
            details["sources"][data_type] = 0
            details["errors"][data_type] = str(exc)
            error_details = getattr(exc, "details", {}) or {}
            if error_details:
                details.setdefault("google_health_debug", {})[data_type] = error_details
            return []
        if data_type == "steps":
            observations = self._google_health_step_observations(body)
            details["step_diagnostics"] = self._google_health_step_diagnostics(observations)
        elif data_type == "sleep":
            observations = self._google_health_sleep_observations(body)
        elif data_type == "exercise":
            observations = self._google_health_exercise_observations(body)
        else:
            observations = []
        details["sources"][data_type] = len(observations)
        return observations

    def _google_health_data_points(
        self,
        data_type: str,
        access_token: str,
        filter_expression: str,
        page_size: int,
    ) -> Dict:
        url = f"{GOOGLE_HEALTH_API_ENDPOINT}/v4/users/me/dataTypes/{data_type}/dataPoints"
        data_points = []
        page_token = ""
        while True:
            params = {
                "pageSize": str(page_size),
                "filter": filter_expression,
            }
            if page_token:
                params["pageToken"] = page_token
            request_url = f"{url}?{urlencode(params)}"
            try:
                body = self._google_health_get(request_url, access_token)
            except ValueError as exc:
                diagnostic = dict(getattr(exc, "details", {}) or {})
                diagnostic["request"] = {
                    "data_type": data_type,
                    "method": "GET",
                    "url": url,
                    "query": params,
                }
                raise HealthSyncError(str(exc), diagnostic) from exc
            data_points.extend(body.get("dataPoints") or [])
            page_token = str(body.get("nextPageToken") or "")
            if not page_token:
                break
        return {"dataPoints": data_points}

    def _google_health_list_filter(self, data_type: str, start_date: date, end_date: date) -> str:
        exclusive_end = (end_date + timedelta(days=1)).isoformat()
        if data_type == "sleep":
            return (
                f'sleep.interval.civil_end_time >= "{start_date.isoformat()}" '
                f'AND sleep.interval.civil_end_time < "{exclusive_end}"'
            )
        return (
            f'{data_type}.interval.civil_start_time >= "{start_date.isoformat()}" '
            f'AND {data_type}.interval.civil_start_time < "{exclusive_end}"'
        )

    def _google_health_rollup(
        self,
        data_type: str,
        access_token: str,
        start_date: date,
        end_date: date,
    ) -> Dict:
        url = (
            f"{GOOGLE_HEALTH_API_ENDPOINT}/v4/users/me/dataTypes/"
            f"{data_type}/dataPoints:dailyRollUp"
        )
        exclusive_end = end_date + timedelta(days=1)
        payload = {
            "range": {
                "start": {"date": self._google_health_civil_date(start_date)},
                "end": {"date": self._google_health_civil_date(exclusive_end)},
            },
            "windowSizeDays": 1,
            "pageSize": GOOGLE_HEALTH_SYNC_DAYS,
            "dataSourceFamily": "users/me/dataSourceFamilies/all-sources",
        }
        try:
            return self._google_health_json_post(
                url,
                payload,
                access_token,
            )
        except ValueError as exc:
            diagnostic = dict(getattr(exc, "details", {}) or {})
            diagnostic["request"] = self._google_health_request_debug(
                data_type,
                url,
                payload,
            )
            raise HealthSyncError(str(exc), diagnostic) from exc

    def _google_health_civil_date(self, value: date) -> Dict[str, int]:
        return {"year": value.year, "month": value.month, "day": value.day}

    def _google_health_request_debug(self, data_type: str, url: str, payload: Dict) -> Dict:
        return {
            "data_type": data_type,
            "method": "POST",
            "url": url,
            "payload": payload,
        }

    def _google_health_step_observations(self, body: Dict) -> List[Dict]:
        by_day: Dict[str, Dict] = {}
        for data_point in body.get("dataPoints") or []:
            if not isinstance(data_point, dict):
                continue
            payload = data_point.get("steps") or {}
            if not isinstance(payload, dict):
                continue
            count = self._number_from_keys(payload, ("count", "countSum", "count_sum"))
            if not count:
                continue
            interval = payload.get("interval") or {}
            if not isinstance(interval, dict):
                interval = {}
            day = self._google_health_interval_day(interval, "civilStartTime", "startTime")
            if not day:
                day = self._google_health_local_date_from_timestamp(interval.get("startTime"))
            if not day:
                continue
            observed_at = str(interval.get("endTime") or interval.get("startTime") or f"{day}T23:59:00")
            bucket = by_day.setdefault(
                day,
                {
                    "value": 0.0,
                    "observed_at": observed_at,
                    "sources": set(),
                    "intervals": 0,
                },
            )
            bucket["value"] += count
            bucket["intervals"] += 1
            if observed_at > bucket["observed_at"]:
                bucket["observed_at"] = observed_at
            source = self._google_health_data_source_label(data_point.get("dataSource") or {})
            if source:
                bucket["sources"].add(source)

        observations = []
        for day, bucket in sorted(by_day.items()):
            value = round(bucket["value"])
            if not value:
                continue
            observations.append(
                {
                    "observation_id": f"google-health-steps-raw-{day}",
                    "provider": "google_health",
                    "source_device": "Google Health steps",
                    "metric_key": "steps",
                    "metric_label": METRIC_LABELS["steps"],
                    "category": "activity",
                    "observed_at": bucket["observed_at"],
                    "local_date": day,
                    "value": value,
                    "unit": "steps",
                    "details": {
                        "source_data_type": "steps",
                        "import_method": "dataPoints.list",
                        "intervals": bucket["intervals"],
                        "data_sources": sorted(bucket["sources"]),
                    },
                }
            )
        return observations

    def _google_health_step_diagnostics(self, observations: List[Dict]) -> Dict:
        days = []
        total_steps = 0
        for observation in observations:
            value = int(round(float(observation.get("value") or 0)))
            total_steps += value
            details = observation.get("details") or {}
            days.append(
                {
                    "date": observation.get("local_date") or "",
                    "steps": value,
                    "intervals": int(details.get("intervals") or 0),
                    "data_sources": details.get("data_sources") or [],
                }
            )
        return {
            "method": "dataPoints.list",
            "total_steps": total_steps,
            "days": days,
        }

    def _google_health_rollup_step_diagnostics(
        self,
        observations: List[Dict],
        body: Dict,
    ) -> Dict:
        days = []
        total_steps = 0
        for observation in observations:
            value = int(round(float(observation.get("value") or 0)))
            total_steps += value
            days.append(
                {
                    "date": observation.get("local_date") or "",
                    "steps": value,
                    "method": "dataPoints.dailyRollUp",
                }
            )
        return {
            "method": "dataPoints.dailyRollUp",
            "total_steps": total_steps,
            "days": days,
            "rollup_points": len(body.get("rollupDataPoints") or []),
        }

    def _google_health_step_diagnostic_comparison(
        self,
        rollup_diagnostics: Dict,
        raw_diagnostics: Dict,
        rollup_label: str = "rollup_steps",
        raw_label: str = "raw_data_point_steps",
    ) -> List[Dict]:
        rollup_days = {
            item.get("date"): int(item.get("steps") or 0)
            for item in rollup_diagnostics.get("days", [])
            if item.get("date")
        }
        raw_days = {
            item.get("date"): int(item.get("steps") or 0)
            for item in raw_diagnostics.get("days", [])
            if item.get("date")
        }
        comparison = []
        for day in sorted(set(rollup_days) | set(raw_days)):
            rollup_steps = rollup_days.get(day, 0)
            raw_steps = raw_days.get(day, 0)
            comparison.append(
                {
                    "date": day,
                    rollup_label: rollup_steps,
                    raw_label: raw_steps,
                    "delta": rollup_steps - raw_steps,
                }
            )
        return comparison

    def _google_health_sleep_observations(self, body: Dict) -> List[Dict]:
        observations = []
        for data_point in body.get("dataPoints") or []:
            if not isinstance(data_point, dict):
                continue
            payload = data_point.get("sleep") or {}
            if not isinstance(payload, dict):
                continue
            interval = payload.get("interval") or {}
            if not isinstance(interval, dict):
                interval = {}
            day = self._google_health_interval_day(interval, "civilEndTime", "endTime")
            if not day:
                day = self._google_health_local_date_from_timestamp(interval.get("endTime"))
            if not day:
                continue
            observed_at = str(interval.get("endTime") or interval.get("startTime") or f"{day}T23:59:00")
            name = str(data_point.get("name") or "").strip()
            record_id = name.rsplit("/", 1)[-1] if name else f"{day}-{observed_at}"
            summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
            metadata = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
            details = {
                "source_data_type": "sleep",
                "import_method": "dataPoints.list",
                "google_health_sleep_name": name,
                "sleep_type": payload.get("type"),
                "summary": summary,
                "metadata": metadata,
                "data_source": self._google_health_data_source_label(data_point.get("dataSource") or {}),
            }
            sleep_hours = self._google_health_sleep_hours(payload, interval)
            if sleep_hours is not None:
                observations.append(
                    {
                        "observation_id": f"google-health-sleep-duration-{record_id}",
                        "provider": "google_health",
                        "source_device": "Google Health sleep",
                        "metric_key": "sleep_duration",
                        "metric_label": METRIC_LABELS["sleep_duration"],
                        "category": "sleep",
                        "observed_at": observed_at,
                        "local_date": day,
                        "value": round(sleep_hours, 2),
                        "unit": "hr",
                        "details": details,
                    }
                )
                observations.append(
                    {
                        "observation_id": f"google-health-sleep-session-{record_id}",
                        "provider": "google_health",
                        "source_device": "Google Health sleep",
                        "metric_key": "sleep_session",
                        "metric_label": METRIC_LABELS["sleep_session"],
                        "category": "sleep",
                        "observed_at": observed_at,
                        "local_date": day,
                        "value": 1,
                        "unit": "session",
                        "details": details,
                    }
                )
            sleep_score = self._google_health_sleep_score(payload)
            if sleep_score is not None:
                observations.append(
                    {
                        "observation_id": f"google-health-sleep-score-{record_id}",
                        "provider": "google_health",
                        "source_device": "Google Health sleep",
                        "metric_key": "sleep_score",
                        "metric_label": METRIC_LABELS["sleep_score"],
                        "category": "sleep",
                        "observed_at": observed_at,
                        "local_date": day,
                        "value": sleep_score,
                        "unit": "score",
                        "details": details,
                    }
                )
            observations.extend(
                self._google_health_sleep_stage_observations(
                    payload,
                    details,
                    record_id,
                    observed_at,
                    day,
                )
            )
        return observations

    def _google_health_sleep_stage_observations(
        self,
        payload: Dict,
        details: Dict,
        record_id: str,
        observed_at: str,
        day: str,
    ) -> List[Dict]:
        observations = []
        stage_specs = {
            "sleep_light_duration": (
                ("light", "lightSleep", "light_sleep"),
                ("lightSleepMinutes", "light_sleep_minutes", "minutesLightSleep", "minutes_light_sleep", "lightMinutes", "light_minutes"),
            ),
            "sleep_deep_duration": (
                ("deep", "deepSleep", "deep_sleep"),
                ("deepSleepMinutes", "deep_sleep_minutes", "minutesDeepSleep", "minutes_deep_sleep", "deepMinutes", "deep_minutes"),
            ),
            "sleep_rem_duration": (
                ("rem", "remSleep", "rem_sleep"),
                ("remSleepMinutes", "rem_sleep_minutes", "minutesRemSleep", "minutes_rem_sleep", "remMinutes", "rem_minutes"),
            ),
            "sleep_awake_duration": (
                ("wake", "awake", "wakeup", "wake_up"),
                ("awakeMinutes", "awake_minutes", "wakeMinutes", "wake_minutes", "minutesAwake", "minutes_awake"),
            ),
        }
        for metric_key, (stage_names, flat_keys) in stage_specs.items():
            minutes = self._google_health_sleep_stage_minutes(
                payload,
                stage_names,
                flat_keys,
            )
            if minutes is None:
                continue
            observations.append(
                {
                    "observation_id": f"google-health-{metric_key}-{record_id}",
                    "provider": "google_health",
                    "source_device": "Google Health sleep",
                    "metric_key": metric_key,
                    "metric_label": METRIC_LABELS[metric_key],
                    "category": "sleep",
                    "observed_at": observed_at,
                    "local_date": day,
                    "value": round(minutes / 60, 2),
                    "unit": "hr",
                    "details": details,
                }
            )
        return observations

    def _google_health_sleep_stage_minutes(
        self,
        payload: Dict,
        stage_names: Iterable[str],
        flat_keys: Iterable[str],
    ) -> Optional[float]:
        candidates = [payload]
        for key in ("summary", "metadata", "sleepSummary", "sleep_summary"):
            value = payload.get(key)
            if isinstance(value, dict):
                candidates.append(value)
        for candidate in candidates:
            minutes = self._number_from_keys(candidate, flat_keys)
            if minutes is not None:
                return minutes
            for group_key in (
                "levels",
                "stageSummary",
                "stagesSummary",
                "stage_summary",
                "sleepStages",
                "sleep_stages",
                "stages",
            ):
                group = candidate.get(group_key)
                if isinstance(group, list):
                    accepted_names = {str(name).strip().lower() for name in stage_names}
                    for stage in group:
                        if not isinstance(stage, dict):
                            continue
                        stage_name = str(
                            stage.get("type")
                            or stage.get("name")
                            or stage.get("stage")
                            or ""
                        ).strip().lower()
                        if stage_name not in accepted_names:
                            continue
                        minutes = self._number_from_keys(
                            stage,
                            ("minutes", "minute", "durationMinutes", "duration_minutes"),
                        )
                        if minutes is not None:
                            return minutes
                    continue
                if not isinstance(group, dict):
                    continue
                for stage_name in stage_names:
                    stage = group.get(stage_name)
                    if not isinstance(stage, dict):
                        continue
                    minutes = self._number_from_keys(
                        stage,
                        ("minutes", "minute", "durationMinutes", "duration_minutes"),
                    )
                    if minutes is not None:
                        return minutes
        return None

    def _google_health_exercise_observations(self, body: Dict) -> List[Dict]:
        observations = []
        for data_point in body.get("dataPoints") or []:
            if not isinstance(data_point, dict):
                continue
            payload = data_point.get("exercise") or {}
            if not isinstance(payload, dict):
                continue
            interval = payload.get("interval") or {}
            if not isinstance(interval, dict):
                interval = {}
            day = self._google_health_interval_day(interval, "civilStartTime", "startTime")
            if not day:
                day = self._google_health_local_date_from_timestamp(interval.get("startTime"))
            if not day:
                continue
            observed_at = str(interval.get("endTime") or interval.get("startTime") or f"{day}T23:59:00")
            name = str(data_point.get("name") or "").strip()
            record_id = name.rsplit("/", 1)[-1] if name else f"{day}-{observed_at}"
            label = self._google_health_exercise_label(payload)
            classification = " ".join(
                str(value or "")
                for value in (label, payload.get("exerciseType"), payload.get("exercise_type"))
            )
            metric_key = self._google_health_exercise_metric_key(classification)
            duration_minutes = self._google_health_duration_minutes(payload.get("activeDuration"))
            if duration_minutes is None:
                duration_minutes = self._google_health_interval_minutes(interval)
            metrics_summary = self._google_health_exercise_metrics_summary(payload)
            workout_summary = self._google_health_normalized_workout_summary(
                metrics_summary,
                duration_minutes,
            )
            value_text = self._google_health_exercise_value_text(label, duration_minutes)
            observations.append(
                {
                    "observation_id": f"google-health-{metric_key}-{record_id}",
                    "provider": "google_health",
                    "source_device": "Google Health exercise",
                    "metric_key": metric_key,
                    "metric_label": METRIC_LABELS.get(metric_key, "Exercise session"),
                    "category": "activity",
                    "observed_at": observed_at,
                    "local_date": day,
                    "value": 1,
                    "value_text": value_text,
                    "unit": "",
                    "details": {
                        "source_data_type": "exercise",
                        "import_method": "dataPoints.list",
                        "google_health_exercise_name": name,
                        "display_name": label,
                        "exercise_type": label,
                        "duration_minutes": duration_minutes,
                        "metrics_summary": metrics_summary,
                        "workout_summary": workout_summary,
                        "raw_exercise": payload,
                        "data_source": self._google_health_data_source_label(data_point.get("dataSource") or {}),
                    },
                }
            )
        return observations

    def _google_health_rollup_observations(self, data_type: str, body: Dict) -> List[Dict]:
        observations: List[Dict] = []
        for data_point in body.get("rollupDataPoints") or []:
            if not isinstance(data_point, dict):
                continue
            observation = self._google_health_rollup_observation(data_type, data_point)
            if observation:
                observations.append(observation)
        return observations

    def _google_health_rollup_observation(
        self,
        data_type: str,
        data_point: Dict,
    ) -> Optional[Dict]:
        spec = GOOGLE_HEALTH_ROLLUP_SPECS[data_type]
        value_field = spec["value_field"]
        value_payload = data_point.get(value_field) or {}
        if not isinstance(value_payload, dict):
            return None
        raw_value = self._google_health_rollup_value(data_type, value_payload)
        if raw_value is None:
            return None
        value = self._google_health_convert_value(raw_value, spec)
        if value is None:
            return None
        rounded = spec.get("round")
        if rounded is not None:
            value = round(value, int(rounded))
        day = self._google_health_rollup_day(data_point)
        observed_at = self._google_health_rollup_observed_at(data_point, day)
        metric_key = spec["metric_key"]
        return {
            "observation_id": f"google-health-{metric_key}-{day}",
            "provider": "google_health",
            "source_device": "Google Health API",
            "metric_key": metric_key,
            "metric_label": METRIC_LABELS.get(metric_key, metric_key.replace("_", " ").title()),
            "category": spec.get("category", METRIC_CATEGORIES.get(metric_key, "other")),
            "observed_at": observed_at,
            "local_date": day,
            "value": value,
            "unit": spec.get("unit", ""),
            "details": {
                "source_data_type": data_type,
                "import_method": "dataPoints.dailyRollUp",
                "rollup_field": value_field,
                "raw_value": raw_value,
                "raw_rollup": value_payload,
            },
        }

    def _google_health_rollup_value(self, data_type: str, value_payload: Dict) -> Optional[float]:
        if data_type == "steps":
            return self._number_from_keys(value_payload, ("countSum", "count_sum", "count"))
        if data_type == "distance":
            return self._number_from_keys(
                value_payload,
                ("millimetersSum", "millimeters_sum", "distanceMillimetersSum"),
            )
        if data_type == "active-minutes":
            entries = value_payload.get("activeMinutesRollupByActivityLevel") or []
            total = 0.0
            found = False
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                minutes = self._number_from_keys(
                    entry,
                    ("activeMinutesSum", "active_minutes_sum"),
                )
                if minutes is None:
                    continue
                found = True
                total += minutes
            if found:
                return total
            return self._number_from_keys(
                value_payload,
                ("activeMinutesSum", "active_minutes_sum"),
            )
        if data_type == "active-zone-minutes":
            official_zone_fields = (
                "sumInFatBurnHeartZone",
                "sumInCardioHeartZone",
                "sumInPeakHeartZone",
            )
            official_values = [
                self._numeric_or_none(value_payload.get(key))
                for key in official_zone_fields
                if key in value_payload
            ]
            official_values = [value for value in official_values if value is not None]
            if official_values:
                return sum(official_values)
            for key in (
                "activeZoneMinutesRollupByHeartRateZone",
                "active_zone_minutes_rollup_by_heart_rate_zone",
                "activeZoneMinutesByHeartRateZone",
                "active_zone_minutes_by_heart_rate_zone",
                "activeZoneMinutesRollupByActivityLevel",
                "active_zone_minutes_rollup_by_activity_level",
            ):
                entries = value_payload.get(key) or []
                total = 0.0
                found = False
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    minutes = self._number_from_keys(
                        entry,
                        (
                            "activeZoneMinutesSum",
                            "active_zone_minutes_sum",
                            "activeZoneMinutes",
                            "active_zone_minutes",
                            "minutesSum",
                            "minutes_sum",
                        ),
                    )
                    if minutes is None:
                        continue
                    found = True
                    total += minutes
                if found:
                    return total
            return self._number_from_keys(
                value_payload,
                (
                    "activeZoneMinutesSum",
                    "active_zone_minutes_sum",
                    "activeZoneMinutes",
                    "active_zone_minutes",
                    "minutesSum",
                    "minutes_sum",
                ),
            )
        if data_type in {"active-energy-burned", "total-calories"}:
            return self._number_from_keys(
                value_payload,
                (
                    "caloriesKcalSum",
                    "calories_kcal_sum",
                    "caloriesKcal",
                    "calories_kcal",
                    "kilocaloriesSum",
                    "kilocalories_sum",
                    "energyKcalSum",
                    "energy_kcal_sum",
                    "kcalSum",
                    "kcal_sum",
                ),
            )
        if data_type == "heart-rate":
            return self._number_from_keys(
                value_payload,
                ("beatsPerMinuteAvg", "beats_per_minute_avg"),
            )
        if data_type == "weight":
            return self._number_from_keys(
                value_payload,
                ("weightGramsAvg", "weight_grams_avg"),
            )
        if data_type == "body-fat":
            return self._number_from_keys(
                value_payload,
                ("bodyFatPercentageAvg", "body_fat_percentage_avg"),
            )
        if data_type == "core-body-temperature":
            return self._number_from_keys(
                value_payload,
                (
                    "temperatureCelsiusAvg",
                    "temperature_celsius_avg",
                    "degreesCelsiusAvg",
                    "degrees_celsius_avg",
                    "coreBodyTemperatureCelsiusAvg",
                ),
            )
        return None

    def _google_health_convert_value(self, value: float, spec: Dict) -> Optional[float]:
        if spec.get("convert") == "millimeters_to_miles":
            return (value / 1000) * METERS_TO_MILES
        if spec.get("convert") == "grams_to_lb":
            return (value / 1000) * KG_TO_LB
        return value

    def _google_health_sleep_hours(self, payload: Dict, interval: Dict) -> Optional[float]:
        summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
        minutes = self._number_from_keys(
            summary,
            ("minutesAsleep", "minutes_asleep", "minutesInSleepPeriod", "minutes_in_sleep_period"),
        )
        if minutes is not None:
            return minutes / 60
        start_time = str(interval.get("startTime") or "")
        end_time = str(interval.get("endTime") or "")
        start = self._parse_datetime(start_time)
        end = self._parse_datetime(end_time)
        if start and end and end > start:
            return (end - start).total_seconds() / 3600
        return None

    def _google_health_sleep_score(self, payload: Dict) -> Optional[float]:
        candidates = [payload]
        for key in ("summary", "metadata", "sleepSummary", "sleep_summary"):
            value = payload.get(key)
            if isinstance(value, dict):
                candidates.append(value)
        for item in candidates:
            score = self._number_from_keys(
                item,
                ("sleepScore", "sleep_score", "score", "overallScore", "overall_score"),
            )
            if score is not None:
                return score
        return None

    def _google_health_exercise_label(self, payload: Dict) -> str:
        for key in (
            "displayName",
            "display_name",
            "title",
            "name",
            "exerciseType",
            "exercise_type",
            "activityType",
            "activity_type",
            "type",
        ):
            value = payload.get(key)
            if isinstance(value, dict):
                value = value.get("name") or value.get("value") or value.get("type")
            text = str(value or "").strip()
            if text:
                return text.replace("_", " ").replace("-", " ").title()
        return ""

    def _google_health_exercise_metric_key(self, label: str) -> str:
        lowered = label.lower()
        if "walk" in lowered:
            return "walk_session"
        if "run" in lowered or "jog" in lowered or "treadmill" in lowered:
            return "run_session"
        if "strength" in lowered or "weightlifting" in lowered or "resistance" in lowered:
            return "strength_session"
        return "exercise_session"

    def _google_health_exercise_metrics_summary(self, payload: Dict) -> Dict:
        for key in ("metricsSummary", "metrics_summary", "summary"):
            value = payload.get(key)
            if isinstance(value, dict):
                return value
        return {}

    def _google_health_normalized_workout_summary(
        self,
        summary: Dict,
        duration_minutes: Optional[float],
    ) -> Dict:
        normalized: Dict[str, float] = {}
        if duration_minutes is not None:
            normalized["active_duration_minutes"] = duration_minutes

        field_specs = {
            "calories_kcal": ("caloriesKcal", "calories_kcal"),
            "steps": ("steps",),
            "average_heart_rate_bpm": (
                "averageHeartRateBeatsPerMinute",
                "average_heart_rate_beats_per_minute",
            ),
            "active_zone_minutes": ("activeZoneMinutes", "active_zone_minutes"),
        }
        for output_key, source_keys in field_specs.items():
            value = self._number_from_keys(summary, source_keys)
            if value is not None:
                normalized[output_key] = round(value, 1)

        distance_mm = self._number_from_keys(
            summary,
            ("distanceMillimeters", "distance_millimeters"),
        )
        if distance_mm is not None:
            normalized["distance_miles"] = round((distance_mm / 1000) * METERS_TO_MILES, 2)

        speed_mm_per_second = self._number_from_keys(
            summary,
            ("averageSpeedMillimetersPerSecond", "average_speed_millimeters_per_second"),
        )
        if speed_mm_per_second is not None:
            normalized["average_speed_mph"] = round(
                (speed_mm_per_second / 1000) * 2.2369362921,
                2,
            )

        pace_seconds_per_meter = self._number_from_keys(
            summary,
            ("averagePaceSecondsPerMeter", "average_pace_seconds_per_meter"),
        )
        if pace_seconds_per_meter is not None:
            normalized["average_pace_minutes_per_mile"] = round(
                pace_seconds_per_meter * 1609.344 / 60,
                2,
            )
        return normalized

    def _google_health_exercise_value_text(
        self,
        label: str,
        duration_minutes: Optional[float],
    ) -> str:
        text = label or "Exercise"
        if duration_minutes is None:
            return text
        if float(duration_minutes).is_integer():
            duration_text = str(int(duration_minutes))
        else:
            duration_text = f"{duration_minutes:.1f}".rstrip("0").rstrip(".")
        return f"{text} {duration_text} min"

    def _google_health_interval_minutes(self, interval: Dict) -> Optional[float]:
        start = self._parse_datetime(str(interval.get("startTime") or ""))
        end = self._parse_datetime(str(interval.get("endTime") or ""))
        if start and end and end > start:
            return round((end - start).total_seconds() / 60, 1)
        return None

    def _google_health_duration_minutes(self, value) -> Optional[float]:
        if value is None:
            return None
        text = str(value).strip()
        if text.endswith("s"):
            text = text[:-1]
        seconds = self._numeric_or_none(text)
        if seconds is None or seconds < 0:
            return None
        return round(seconds / 60, 1)

    def _google_fit_day_start_millis(self, target_date: date) -> int:
        timezone = self._google_fit_timezone()
        value = datetime.combine(target_date, time.min, tzinfo=timezone)
        if timezone is None:
            value = value.astimezone()
        return int(value.timestamp() * 1000)

    def _google_fit_range_end_millis(self, target_date: date) -> int:
        timezone = self._google_fit_timezone()
        if target_date >= date.today():
            value = datetime.now(tz=timezone) if timezone else datetime.now().astimezone()
        else:
            value = datetime.combine(target_date + timedelta(days=1), time.min, tzinfo=timezone)
            if timezone is None:
                value = value.astimezone()
        return int(value.timestamp() * 1000)

    def _google_fit_day_from_millis(self, value) -> str:
        try:
            millis = int(value)
        except (TypeError, ValueError):
            return ""
        timezone = self._google_fit_timezone()
        return datetime.fromtimestamp(millis / 1000, tz=timezone).date().isoformat()

    def _google_fit_observed_at(self, value, day: str) -> str:
        try:
            millis = int(value)
        except (TypeError, ValueError):
            return f"{day}T23:59:00"
        timezone = self._google_fit_timezone()
        return datetime.fromtimestamp(millis / 1000, tz=timezone).isoformat(timespec="seconds")

    def _google_fit_timezone(self):
        if ZoneInfo is None:
            return None
        try:
            return ZoneInfo(GOOGLE_FIT_TIME_ZONE)
        except ZoneInfoNotFoundError:
            return None

    def _google_health_interval_day(
        self,
        interval: Dict,
        civil_key: str,
        timestamp_key: str,
    ) -> str:
        civil = interval.get(civil_key) or {}
        if isinstance(civil, dict):
            date_payload = civil.get("date") or {}
            if isinstance(date_payload, dict):
                parsed = self._date_from_parts(date_payload)
                if parsed:
                    return parsed
            parsed = self._date_from_parts(civil)
            if parsed:
                return parsed
            for key in ("dateTime", "datetime", "isoDateTime", "iso_date_time"):
                value = str(civil.get(key) or "")
                if len(value) >= 10:
                    return value[:10]
        return self._google_health_local_date_from_timestamp(interval.get(timestamp_key))

    def _google_health_data_source_label(self, data_source: Dict) -> str:
        if not isinstance(data_source, dict):
            return ""
        device = data_source.get("device") if isinstance(data_source.get("device"), dict) else {}
        application = (
            data_source.get("application")
            if isinstance(data_source.get("application"), dict)
            else {}
        )
        candidates = [
            device.get("model"),
            device.get("manufacturer"),
            application.get("name"),
            application.get("packageName"),
            data_source.get("name"),
            data_source.get("id"),
        ]
        return " / ".join(str(item) for item in candidates if str(item or "").strip())

    def _google_health_rollup_day(self, data_point: Dict) -> str:
        civil = data_point.get("civilStartTime") or {}
        if isinstance(civil, dict):
            date_payload = civil.get("date") or {}
            if isinstance(date_payload, dict):
                parsed = self._date_from_parts(date_payload)
                if parsed:
                    return parsed
            parsed = self._date_from_parts(civil)
            if parsed:
                return parsed
            for key in ("dateTime", "datetime", "isoDateTime", "iso_date_time"):
                value = str(civil.get(key) or "")
                if len(value) >= 10:
                    return value[:10]
        for key in ("startTime", "endTime", "dateTime", "datetime"):
            parsed = self._google_health_local_date_from_timestamp(data_point.get(key))
            if parsed:
                return parsed
        return date.today().isoformat()

    def _google_health_rollup_observed_at(self, data_point: Dict, day: str) -> str:
        for key in ("endTime", "startTime", "dateTime", "datetime"):
            value = str(data_point.get(key) or "")
            if value:
                return value
        return f"{day}T23:59:00"

    def _google_health_local_date_from_timestamp(self, value) -> str:
        text = str(value or "").strip()
        if not text:
            return ""
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return text[:10] if len(text) >= 10 else ""
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone()
        return parsed.date().isoformat()

    def _date_from_parts(self, payload: Dict) -> str:
        year = self._integer_or_zero(payload.get("year"))
        month = self._integer_or_zero(payload.get("month"))
        day = self._integer_or_zero(payload.get("day"))
        if not year or not month or not day:
            return ""
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return ""

    def _number_from_keys(self, payload: Dict, keys: Iterable[str]) -> Optional[float]:
        for key in keys:
            if key not in payload:
                continue
            number = self._numeric_or_none(payload.get(key))
            if number is not None:
                return number
        return None

    def _update_provider_token_metadata(self, provider_key: str, metadata: Dict) -> Dict:
        tokens = self._token_store()
        token_record = tokens.get(provider_key) or {}
        if not token_record:
            return {}
        token_record.update(
            {
                str(key): str(value)
                for key, value in metadata.items()
                if str(value or "").strip()
            }
        )
        if token_record.get("user_id") and not token_record.get("userid"):
            token_record["userid"] = token_record["user_id"]
        tokens[provider_key] = token_record
        self._write_token_store(tokens)
        return token_record

    def _google_health_post(self, url: str, params: Dict) -> Dict:
        data = urlencode(params).encode("utf-8")
        request = Request(
            url,
            data=data,
            method="POST",
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        try:
            with urlopen(request, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            message, details = self._google_health_http_error_details(exc)
            raise HealthSyncError(message, details) from exc
        except URLError as exc:
            raise ValueError("Could not reach Google OAuth. Try again after the Hub has network access.") from exc
        except json.JSONDecodeError as exc:
            raise ValueError("Google OAuth returned an unreadable response.") from exc

        if not isinstance(payload, dict):
            raise ValueError("Google OAuth returned an unexpected response.")
        if payload.get("error"):
            raise ValueError(
                "Google OAuth failed: "
                + str(payload.get("error_description") or payload.get("error"))
            )
        return payload

    def _google_health_get(self, url: str, access_token: str) -> Dict:
        if not access_token:
            raise ValueError("Google Health access token is missing.")
        request = Request(
            url,
            method="GET",
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {access_token}",
            },
        )
        try:
            with urlopen(request, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            message, details = self._google_health_http_error_details(exc, "Google API")
            raise HealthSyncError(message, details) from exc
        except URLError as exc:
            raise ValueError("Could not reach Google API. Try again after the Hub has network access.") from exc
        except json.JSONDecodeError as exc:
            raise ValueError("Google API returned an unreadable response.") from exc

        if not isinstance(payload, dict):
            raise ValueError("Google API returned an unexpected response.")
        if payload.get("error"):
            raise ValueError(
                "Google API failed: "
                + str(payload.get("error_description") or payload.get("error"))
            )
        return payload

    def _google_health_json_post(self, url: str, payload: Dict, access_token: str) -> Dict:
        if not access_token:
            raise ValueError("Google Health access token is missing.")
        request = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=30) as response:
                response_payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            message, details = self._google_health_http_error_details(exc, "Google API")
            raise HealthSyncError(message, details) from exc
        except URLError as exc:
            raise ValueError("Could not reach Google API. Try again after the Hub has network access.") from exc
        except json.JSONDecodeError as exc:
            raise ValueError("Google API returned an unreadable response.") from exc

        if not isinstance(response_payload, dict):
            raise ValueError("Google API returned an unexpected response.")
        if response_payload.get("error"):
            raise ValueError(
                "Google API failed: "
                + str(response_payload.get("error_description") or response_payload.get("error"))
            )
        return response_payload

    def _google_health_http_error_message(self, exc: HTTPError, service_name: str = "Google OAuth") -> str:
        message, _details = self._google_health_http_error_details(exc, service_name)
        return message

    def _google_health_http_error_details(
        self,
        exc: HTTPError,
        service_name: str = "Google OAuth",
    ) -> tuple:
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except OSError:
            body = ""
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            payload = {}
        diagnostic = {
            "service": service_name,
            "http_status": exc.code,
        }
        if isinstance(payload, dict) and payload:
            diagnostic["response"] = payload
        elif body:
            diagnostic["response_text"] = body[:2000]
        if isinstance(payload, dict):
            description = self._google_api_error_description(payload)
            if description:
                return f"{service_name} HTTP {exc.code}: {description}", diagnostic
        if len(body) > 240:
            body = body[:240] + "..."
        return f"{service_name} HTTP {exc.code}: {body or exc.reason}", diagnostic

    def _google_api_error_description(self, payload: Dict) -> str:
        error = payload.get("error")
        if isinstance(error, dict):
            disabled = self._google_service_disabled_description(error)
            if disabled:
                return disabled
            return str(
                error.get("message")
                or error.get("status")
                or error.get("code")
                or ""
            )
        return str(payload.get("error_description") or error or "")

    def _google_service_disabled_description(self, error: Dict) -> str:
        if error.get("status") != "PERMISSION_DENIED":
            return ""
        for detail in error.get("details") or []:
            if not isinstance(detail, dict):
                continue
            if detail.get("reason") != "SERVICE_DISABLED":
                continue
            metadata = detail.get("metadata") or {}
            if not isinstance(metadata, dict):
                metadata = {}
            service_title = str(metadata.get("serviceTitle") or "Google API").strip()
            project = str(metadata.get("containerInfo") or metadata.get("consumer") or "").strip()
            if project.startswith("projects/"):
                project = project.split("/", 1)[1]
            activation_url = str(metadata.get("activationUrl") or "").strip()
            message = f"{service_title} is disabled"
            if project:
                message += f" for project {project}"
            if activation_url:
                message += f". Enable it here: {activation_url}"
            return message + "."
        return ""

    def _source_error_summary(self, prefix: str, errors: Dict) -> str:
        unique_messages = []
        seen = set()
        for message in errors.values():
            message = str(message)
            if message and message not in seen:
                unique_messages.append(message)
                seen.add(message)
        if len(unique_messages) == 1:
            return f"{prefix}. {unique_messages[0]}"
        return prefix + ". " + "; ".join(
            f"{source}: {message}"
            for source, message in errors.items()
        )

    def _withings_credentials(self, redirect_uri: str = "") -> Dict:
        values = {
            "CODEX_WITHINGS_CLIENT_ID": os.environ.get("CODEX_WITHINGS_CLIENT_ID", ""),
            "CODEX_WITHINGS_CLIENT_SECRET": os.environ.get("CODEX_WITHINGS_CLIENT_SECRET", ""),
            "CODEX_WITHINGS_REDIRECT_URI": redirect_uri
            or os.environ.get("CODEX_WITHINGS_REDIRECT_URI", ""),
        }
        missing = [key for key, value in values.items() if not str(value).strip()]
        return {
            "client_id": values["CODEX_WITHINGS_CLIENT_ID"].strip(),
            "client_secret": values["CODEX_WITHINGS_CLIENT_SECRET"].strip(),
            "redirect_uri": values["CODEX_WITHINGS_REDIRECT_URI"].strip(),
            "missing": missing,
        }

    def _withings_signature(self, params: Dict, client_secret: str) -> str:
        keys = [
            key
            for key in ("action", "client_id", "nonce", "timestamp")
            if params.get(key) is not None
        ]
        payload = ",".join(str(params[key]) for key in keys)
        return hmac.new(
            client_secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _withings_nonce(self, credentials: Dict) -> str:
        params = {
            "action": "getnonce",
            "client_id": credentials["client_id"],
            "timestamp": str(int(unix_time.time())),
        }
        params["signature"] = self._withings_signature(
            params,
            credentials["client_secret"],
        )
        body = self._withings_post("/v2/signature", params)
        nonce = str(body.get("nonce") or "")
        if not nonce:
            raise ValueError("Withings did not return a nonce.")
        return nonce

    def _request_withings_authorization_token(
        self,
        code: str,
        credentials: Dict,
    ) -> Dict:
        nonce = self._withings_nonce(credentials)
        params = {
            "action": "requesttoken",
            "client_id": credentials["client_id"],
            "redirect_uri": credentials["redirect_uri"],
            "code": code,
            "grant_type": "authorization_code",
            "nonce": nonce,
        }
        params["signature"] = self._withings_signature(
            params,
            credentials["client_secret"],
        )
        return self._withings_post("/v2/oauth2", params)

    def _ensure_withings_access_token(self) -> Dict:
        token_record = self._token_store().get("withings") or {}
        if not token_record.get("refresh_token"):
            raise ValueError("Withings is not connected yet.")
        expires_at = self._parse_datetime(str(token_record.get("expires_at") or ""))
        if (
            token_record.get("access_token")
            and expires_at
            and expires_at > datetime.now() + timedelta(minutes=10)
        ):
            return token_record
        return self._refresh_withings_access_token(token_record)

    def _refresh_withings_access_token(self, token_record: Dict) -> Dict:
        credentials = self._withings_credentials()
        if credentials["missing"]:
            raise ValueError(
                "Withings credentials are missing: "
                + ", ".join(credentials["missing"])
            )
        nonce = self._withings_nonce(credentials)
        params = {
            "action": "requesttoken",
            "client_id": credentials["client_id"],
            "grant_type": "refresh_token",
            "refresh_token": token_record.get("refresh_token", ""),
            "nonce": nonce,
        }
        params["signature"] = self._withings_signature(
            params,
            credentials["client_secret"],
        )
        body = self._withings_post("/v2/oauth2", params)
        if not body.get("refresh_token"):
            body["refresh_token"] = token_record.get("refresh_token", "")
        if not body.get("userid") and token_record.get("userid"):
            body["userid"] = token_record["userid"]
        if not body.get("scope") and token_record.get("scope"):
            body["scope"] = token_record["scope"]
        return self._save_provider_token("withings", body)

    def _withings_post(self, path: str, params: Dict, access_token: str = "") -> Dict:
        data = urlencode(params).encode("utf-8")
        request = Request(
            f"{WITHINGS_API_ENDPOINT}{path}",
            data=data,
            method="POST",
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        if access_token:
            request.add_header("Authorization", f"Bearer {access_token}")
        try:
            with urlopen(request, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            message = self._withings_http_error_message(exc)
            raise ValueError(message) from exc
        except URLError as exc:
            raise ValueError("Could not reach Withings API. Try again after the Hub has network access.") from exc
        except json.JSONDecodeError as exc:
            raise ValueError("Withings returned an unreadable response.") from exc

        if not isinstance(payload, dict):
            raise ValueError("Withings returned an unexpected response.")
        status = payload.get("status", 0)
        if str(status) != "0":
            body = payload.get("body")
            error = payload.get("error")
            raise ValueError(
                f"Withings API returned status {status}: "
                f"{error or body or 'request failed'}"
            )
        body = payload.get("body") or {}
        return body if isinstance(body, dict) else {}

    def _withings_http_error_message(self, exc: HTTPError) -> str:
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except OSError:
            body = ""
        if len(body) > 240:
            body = body[:240] + "..."
        return f"Withings API HTTP {exc.code}: {body or exc.reason}"

    def _sync_withings_observations(self) -> Dict:
        token_record = self._ensure_withings_access_token()
        access_token = token_record.get("access_token", "")
        end_date = date.today()
        start_date = end_date - timedelta(days=WITHINGS_SYNC_DAYS - 1)
        observations: List[Dict] = []
        details = {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "sources": {},
            "errors": {},
        }

        measure_observations = self._withings_source_observations(
            "measure",
            lambda: self._withings_measure_observations(
                access_token,
                start_date,
                end_date,
            ),
            details,
        )
        observations.extend(measure_observations)

        sleep_observations = self._withings_source_observations(
            "sleep",
            lambda: self._withings_sleep_observations(
                access_token,
                start_date,
                end_date,
            ),
            details,
        )
        observations.extend(sleep_observations)

        activity_observations = self._withings_source_observations(
            "activity",
            lambda: self._withings_activity_observations(
                access_token,
                start_date,
                end_date,
            ),
            details,
        )
        observations.extend(activity_observations)

        if not observations and details["errors"]:
            errors = "; ".join(
                f"{source}: {message}"
                for source, message in details["errors"].items()
            )
            raise ValueError(f"Withings sync could not fetch any sources. {errors}")

        normalized = [self._normalize_observation(item, "withings") for item in observations]
        inserted = self._insert_normalized_observations(normalized)
        return {
            "observations_seen": len(normalized),
            "observations_inserted": inserted,
            "details": details,
        }

    def _withings_source_observations(self, source: str, fetcher, details: Dict) -> List[Dict]:
        try:
            observations = fetcher()
        except ValueError as exc:
            details["sources"][source] = 0
            details["errors"][source] = str(exc)
            return []
        details["sources"][source] = len(observations)
        return observations

    def _withings_measure_observations(
        self,
        access_token: str,
        start_date: date,
        end_date: date,
    ) -> List[Dict]:
        body = self._withings_post(
            "/measure",
            {
                "action": "getmeas",
                "category": 1,
                "startdate": self._unix_date_start(start_date),
                "enddate": self._unix_date_end(end_date),
            },
            access_token=access_token,
        )
        observations = []
        for group in body.get("measuregrps") or []:
            if not isinstance(group, dict):
                continue
            observed_at = self._datetime_from_unix(group.get("date"))
            source_device = self._withings_source_device(group, "Withings Measure")
            group_id = str(group.get("grpid") or group.get("date") or uuid.uuid4().hex)
            for measure in group.get("measures") or []:
                observation = self._withings_measure_observation(
                    group,
                    measure,
                    group_id,
                    observed_at,
                    source_device,
                )
                if observation:
                    observations.append(observation)
        return observations

    def _withings_measure_observation(
        self,
        group: Dict,
        measure: Dict,
        group_id: str,
        observed_at: str,
        source_device: str,
    ) -> Optional[Dict]:
        try:
            measure_type = int(measure.get("type"))
        except (TypeError, ValueError):
            return None
        metric = WITHINGS_MEASURE_TYPES.get(measure_type)
        if not metric:
            return None
        raw_value = self._withings_measure_value(measure)
        if raw_value is None:
            return None
        value = raw_value * KG_TO_LB if metric.get("convert") == "kg_to_lb" else raw_value
        metric_key = metric["metric_key"]
        return {
            "observation_id": f"withings-measure-{group_id}-{metric_key}",
            "provider": "withings",
            "source_device": source_device,
            "metric_key": metric_key,
            "metric_label": METRIC_LABELS.get(metric_key, metric_key.replace("_", " ").title()),
            "category": metric.get("category", METRIC_CATEGORIES.get(metric_key, "other")),
            "observed_at": observed_at,
            "value": round(value, 2),
            "unit": metric.get("unit", ""),
            "details": {
                "withings_group_id": group_id,
                "withings_measure_type": measure_type,
                "withings_raw_value": measure.get("value"),
                "withings_raw_unit": measure.get("unit"),
                "withings_group_category": group.get("category"),
                "withings_attrib": group.get("attrib"),
            },
        }

    def _withings_sleep_observations(
        self,
        access_token: str,
        start_date: date,
        end_date: date,
    ) -> List[Dict]:
        body = self._withings_post(
            "/v2/sleep",
            {
                "action": "getsummary",
                "startdateymd": start_date.isoformat(),
                "enddateymd": end_date.isoformat(),
                "data_fields": ",".join(WITHINGS_SLEEP_FIELDS),
            },
            access_token=access_token,
        )
        observations = []
        for item in body.get("series") or []:
            if not isinstance(item, dict):
                continue
            day = str(item.get("date") or self._date_from_unix(item.get("enddate")) or "")
            observed_at = self._datetime_from_unix(item.get("enddate"), fallback_date=day)
            record_id = str(item.get("id") or day or observed_at)
            data = item.get("data") if isinstance(item.get("data"), dict) else {}
            sleep_hours = self._withings_sleep_hours(item, data)
            if sleep_hours is not None:
                observations.append(
                    {
                        "observation_id": f"withings-sleep-duration-{record_id}",
                        "provider": "withings",
                        "source_device": "Withings Sleep",
                        "metric_key": "sleep_duration",
                        "observed_at": observed_at,
                        "local_date": day or observed_at[:10],
                        "value": round(sleep_hours, 2),
                        "unit": "hr",
                        "details": {"withings_sleep_id": record_id, **data},
                    }
                )
                observations.append(
                    {
                        "observation_id": f"withings-sleep-session-{record_id}",
                        "provider": "withings",
                        "source_device": "Withings Sleep",
                        "metric_key": "sleep_session",
                        "observed_at": observed_at,
                        "local_date": day or observed_at[:10],
                        "value": 1,
                        "unit": "session",
                        "details": {"withings_sleep_id": record_id, **data},
                    }
                )
            sleep_score = self._numeric_or_none(data.get("sleep_score"))
            if sleep_score is not None:
                observations.append(
                    {
                        "observation_id": f"withings-sleep-score-{record_id}",
                        "provider": "withings",
                        "source_device": "Withings Sleep",
                        "metric_key": "sleep_score",
                        "observed_at": observed_at,
                        "local_date": day or observed_at[:10],
                        "value": sleep_score,
                        "unit": "score",
                        "details": {"withings_sleep_id": record_id, **data},
                    }
                )
            for source_field, metric_key in WITHINGS_SLEEP_STAGE_METRICS.items():
                seconds = self._numeric_or_none(data.get(source_field))
                if seconds is None:
                    continue
                observations.append(
                    {
                        "observation_id": f"withings-{metric_key}-{record_id}",
                        "provider": "withings",
                        "source_device": "Withings Sleep",
                        "metric_key": metric_key,
                        "observed_at": observed_at,
                        "local_date": day or observed_at[:10],
                        "value": round(seconds / 3600, 2),
                        "unit": "hr",
                        "details": {
                            "withings_sleep_id": record_id,
                            "withings_sleep_stage_field": source_field,
                            **data,
                        },
                    }
                )
        return observations

    def _withings_activity_observations(
        self,
        access_token: str,
        start_date: date,
        end_date: date,
    ) -> List[Dict]:
        body = self._withings_post(
            "/v2/measure",
            {
                "action": "getactivity",
                "startdateymd": start_date.isoformat(),
                "enddateymd": end_date.isoformat(),
                "data_fields": ",".join(WITHINGS_ACTIVITY_FIELDS),
            },
            access_token=access_token,
        )
        observations = []
        for item in body.get("activities") or []:
            if not isinstance(item, dict):
                continue
            day = str(item.get("date") or "")
            if not day:
                continue
            observed_at = f"{day}T23:59:00"
            details = {"withings_activity": item}
            distance_meters = self._numeric_or_none(item.get("distance"))
            if distance_meters:
                observations.append(
                    self._withings_daily_activity_observation(
                        day,
                        observed_at,
                        "walking_distance",
                        round(distance_meters / 1609.344, 2),
                        "mi",
                        details,
                    )
                )
            active_seconds = self._numeric_or_none(item.get("active"))
            if active_seconds:
                observations.append(
                    self._withings_daily_activity_observation(
                        day,
                        observed_at,
                        "active_minutes",
                        round(active_seconds / 60, 1),
                        "min",
                        details,
                    )
                )
        return observations

    def _withings_daily_activity_observation(
        self,
        day: str,
        observed_at: str,
        metric_key: str,
        value: float,
        unit: str,
        details: Dict,
    ) -> Dict:
        return {
            "observation_id": f"withings-activity-{day}-{metric_key}",
            "provider": "withings",
            "source_device": "Withings Activity",
            "metric_key": metric_key,
            "observed_at": observed_at,
            "local_date": day,
            "value": value,
            "unit": unit,
            "details": details,
        }

    def _withings_measure_value(self, measure: Dict) -> Optional[float]:
        value = self._numeric_or_none(measure.get("value"))
        unit = self._integer_or_zero(measure.get("unit"))
        if value is None:
            return None
        return value * (10 ** unit)

    def _withings_source_device(self, group: Dict, fallback: str) -> str:
        device = str(group.get("deviceid") or "").strip()
        if device:
            return f"{fallback} {device}"
        return fallback

    def _withings_sleep_hours(self, item: Dict, data: Dict) -> Optional[float]:
        stage_seconds = sum(
            self._numeric_or_none(data.get(key)) or 0
            for key in ("lightsleepduration", "deepsleepduration", "remsleepduration")
        )
        if stage_seconds:
            return stage_seconds / 3600
        start = self._integer_or_zero(item.get("startdate"))
        end = self._integer_or_zero(item.get("enddate"))
        if start and end and end > start:
            wake = self._numeric_or_none(data.get("wakeupduration")) or 0
            return max(0, end - start - wake) / 3600
        return None

    def _unix_date_start(self, target_date: date) -> int:
        return int(datetime.combine(target_date, time.min).timestamp())

    def _unix_date_end(self, target_date: date) -> int:
        return int(datetime.combine(target_date, time.max).timestamp())

    def _millis_date_start(self, target_date: date) -> int:
        return self._unix_date_start(target_date) * 1000

    def _millis_date_end(self, target_date: date) -> int:
        return self._unix_date_end(target_date) * 1000

    def _datetime_from_unix(self, value, fallback_date: str = "") -> str:
        timestamp = self._integer_or_zero(value)
        if timestamp:
            return datetime.fromtimestamp(timestamp).isoformat(timespec="seconds")
        if fallback_date:
            return f"{fallback_date}T00:00:00"
        return datetime.now().isoformat(timespec="seconds")

    def _datetime_from_millis(self, value) -> str:
        millis = self._integer_or_zero(value)
        if millis:
            return datetime.fromtimestamp(millis / 1000).isoformat(timespec="seconds")
        return datetime.now().isoformat(timespec="seconds")

    def _date_from_unix(self, value) -> str:
        timestamp = self._integer_or_zero(value)
        if not timestamp:
            return ""
        return datetime.fromtimestamp(timestamp).date().isoformat()

    def _record_sync_log(
        self,
        provider: str,
        started_at: str,
        completed_at: str,
        status: str,
        observations_seen: int,
        observations_inserted: int,
        message: str,
        details: Dict,
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                self._sync_log_sql(),
                self._sync_log_values(
                    provider,
                    started_at,
                    completed_at,
                    status,
                    observations_seen,
                    observations_inserted,
                    message,
                    details,
                ),
            )

    def _sync_log_sql(self) -> str:
        return """
            INSERT INTO health_sync_log (
                sync_id, provider, started_at, completed_at, status,
                observations_seen, observations_inserted, message, details_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

    def _sync_log_values(
        self,
        provider: str,
        started_at: str,
        completed_at: str,
        status: str,
        observations_seen: int,
        observations_inserted: int,
        message: str,
        details: Dict,
    ) -> tuple:
        return (
            f"health-sync-{uuid.uuid4().hex[:12]}",
            provider,
            started_at,
            completed_at,
            status,
            observations_seen,
            observations_inserted,
            message,
            json.dumps(details or {}, sort_keys=True),
        )

    def record_observations(self, observations: Iterable[Dict], provider_hint: str = "") -> Dict:
        normalized = [self._normalize_observation(item, provider_hint) for item in observations]
        now = datetime.now().isoformat(timespec="seconds")
        inserted = self._insert_normalized_observations(normalized)
        self._record_sync_log(
            provider_hint or "connector_import",
            now,
            datetime.now().isoformat(timespec="seconds"),
            "completed",
            len(normalized),
            inserted,
            "Health observations recorded.",
            {},
        )
        return {
            "ok": True,
            "observations_seen": len(normalized),
            "observations_inserted": inserted,
            "dashboard": self.dashboard(),
        }

    def _insert_normalized_observations(self, normalized: Iterable[Dict]) -> int:
        inserted = 0
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            for item in normalized:
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO health_observations (
                        observation_id, provider, source_device, metric_key,
                        metric_label, category, observed_at, local_date,
                        value, value_text, unit, details_json, imported_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["observation_id"],
                        item["provider"],
                        item["source_device"],
                        item["metric_key"],
                        item["metric_label"],
                        item["category"],
                        item["observed_at"],
                        item["local_date"],
                        item["value"],
                        item["value_text"],
                        item["unit"],
                        json.dumps(item["details"], sort_keys=True),
                        now,
                    ),
                )
                inserted += int(cursor.rowcount or 0)
        return inserted

    def _google_health_refresh_metric_keys(self, details: Dict) -> set:
        sources = details.get("sources") if isinstance(details.get("sources"), dict) else {}
        errors = details.get("errors") if isinstance(details.get("errors"), dict) else {}
        metric_keys = set()
        for data_type, spec in GOOGLE_HEALTH_ROLLUP_SPECS.items():
            if data_type in sources and data_type not in errors:
                metric_keys.add(spec["metric_key"])
        if "sleep" in sources and "sleep" not in errors:
            metric_keys.update(GOOGLE_HEALTH_SLEEP_METRIC_KEYS)
        if "exercise" in sources and "exercise" not in errors:
            metric_keys.update(HEALTH_WORKOUT_METRIC_KEYS)
        return metric_keys

    def _refresh_google_health_observations(
        self,
        normalized: Iterable[Dict],
        details: Dict,
        start_date: date,
        end_date: date,
    ) -> Dict:
        """Atomically reconcile successful Google sources and refresh stable daily IDs."""
        normalized = list(normalized)
        refresh_metric_keys = self._google_health_refresh_metric_keys(details)
        metrics_replaced: Dict[str, int] = {}
        refreshed = 0
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            legacy_cursor = connection.execute(
                """
                DELETE FROM health_observations
                WHERE provider = 'google_health'
                  AND local_date >= ?
                  AND local_date <= ?
                  AND (
                    observation_id LIKE 'google-health-derived-%'
                    OR metric_key = 'active_load'
                  )
                """,
                (start_date.isoformat(), end_date.isoformat()),
            )
            legacy_rows_removed = int(legacy_cursor.rowcount or 0)

            for metric_key in sorted(refresh_metric_keys):
                cursor = connection.execute(
                    """
                    DELETE FROM health_observations
                    WHERE provider = 'google_health'
                      AND metric_key = ?
                      AND local_date >= ?
                      AND local_date <= ?
                    """,
                    (metric_key, start_date.isoformat(), end_date.isoformat()),
                )
                metrics_replaced[metric_key] = int(cursor.rowcount or 0)

            for item in normalized:
                cursor = connection.execute(
                    """
                    INSERT INTO health_observations (
                        observation_id, provider, source_device, metric_key,
                        metric_label, category, observed_at, local_date,
                        value, value_text, unit, details_json, imported_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(observation_id) DO UPDATE SET
                        provider = excluded.provider,
                        source_device = excluded.source_device,
                        metric_key = excluded.metric_key,
                        metric_label = excluded.metric_label,
                        category = excluded.category,
                        observed_at = excluded.observed_at,
                        local_date = excluded.local_date,
                        value = excluded.value,
                        value_text = excluded.value_text,
                        unit = excluded.unit,
                        details_json = excluded.details_json,
                        imported_at = excluded.imported_at
                    """,
                    (
                        item["observation_id"],
                        item["provider"],
                        item["source_device"],
                        item["metric_key"],
                        item["metric_label"],
                        item["category"],
                        item["observed_at"],
                        item["local_date"],
                        item["value"],
                        item["value_text"],
                        item["unit"],
                        json.dumps(item["details"], sort_keys=True),
                        now,
                    ),
                )
                refreshed += int(cursor.rowcount or 0)

        return {
            "legacy_rows_removed": legacy_rows_removed,
            "metrics_replaced": metrics_replaced,
            "observations_refreshed": refreshed,
        }


    def fixture_observations(self, target_date: date) -> List[Dict]:
        day = target_date.isoformat()
        return [
            {
                "provider": "withings",
                "source_device": "Fixture Body Scan",
                "metric_key": "weight",
                "observed_at": f"{day}T07:12:00",
                "value": 101.01,
                "unit": "lb",
                "details": {"fixture_only": True},
            },
            {
                "provider": "withings",
                "source_device": "Fixture Body Scan",
                "metric_key": "body_fat_percent",
                "observed_at": f"{day}T07:12:00",
                "value": 10.1,
                "unit": "%",
                "details": {"fixture_only": True},
            },
            {
                "provider": "withings",
                "source_device": "Fixture BPM",
                "metric_key": "blood_pressure_systolic",
                "observed_at": f"{day}T07:18:00",
                "value": 101,
                "unit": "mmHg",
                "details": {"fixture_only": True},
            },
            {
                "provider": "withings",
                "source_device": "Fixture BPM",
                "metric_key": "blood_pressure_diastolic",
                "observed_at": f"{day}T07:18:00",
                "value": 61,
                "unit": "mmHg",
                "details": {"fixture_only": True},
            },
            {
                "provider": "google_health",
                "source_device": "Fixture Watch",
                "metric_key": "sleep_duration",
                "observed_at": f"{day}T06:45:00",
                "value": 1.1,
                "unit": "hr",
                "details": {"fixture_only": True, "source_metric": "sleep_session"},
            },
            {
                "provider": "google_health",
                "source_device": "Fixture Watch",
                "metric_key": "walk_session",
                "observed_at": f"{day}T17:40:00",
                "value": 11,
                "unit": "min",
                "details": {"fixture_only": True, "distance_miles": 0.1},
            },
            {
                "provider": "google_health",
                "source_device": "Fixture Watch",
                "metric_key": "steps",
                "observed_at": f"{day}T23:59:00",
                "value": 1010,
                "unit": "steps",
                "details": {"fixture_only": True},
            },
        ]

    def purge_demo_observations(self, days: int = 120) -> Dict:
        ids = set()
        today = date.today()
        for offset in range(days):
            target_date = today - timedelta(days=offset)
            for observation in self.fixture_observations(target_date):
                ids.add(self._normalize_observation(observation)["observation_id"])
            for observation in self._legacy_demo_observations(target_date):
                ids.add(self._normalize_observation(observation)["observation_id"])
        deleted = 0
        ids = sorted(ids)
        with self.connect() as connection:
            for index in range(0, len(ids), 500):
                chunk = ids[index:index + 500]
                placeholders = ",".join("?" for _ in chunk)
                cursor = connection.execute(
                    f"DELETE FROM health_observations WHERE observation_id IN ({placeholders})",
                    chunk,
                )
                deleted += int(cursor.rowcount or 0)
            if deleted:
                now = datetime.now().isoformat(timespec="seconds")
                connection.execute(
                    self._sync_log_sql(),
                    self._sync_log_values(
                        "health_demo_cleanup",
                        now,
                        now,
                        "completed",
                        deleted,
                        0,
                        "Removed deterministic demo health rows.",
                        {"days_checked": days},
                    ),
                )
        return {"ok": True, "deleted": deleted}

    def _legacy_demo_observations(self, target_date: date) -> List[Dict]:
        day = target_date.isoformat()
        return [
            {
                "provider": "withings",
                "source_device": "Body Scan",
                "metric_key": "weight",
                "observed_at": f"{day}T07:12:00",
                "value": 184.2,
                "unit": "lb",
                "details": {"demo_only": True},
            },
            {
                "provider": "withings",
                "source_device": "Body Scan",
                "metric_key": "body_fat_percent",
                "observed_at": f"{day}T07:12:00",
                "value": 22.4,
                "unit": "%",
                "details": {"demo_only": True},
            },
            {
                "provider": "withings",
                "source_device": "BPM Connect",
                "metric_key": "blood_pressure_systolic",
                "observed_at": f"{day}T07:18:00",
                "value": 118,
                "unit": "mmHg",
                "details": {"demo_only": True},
            },
            {
                "provider": "withings",
                "source_device": "BPM Connect",
                "metric_key": "blood_pressure_diastolic",
                "observed_at": f"{day}T07:18:00",
                "value": 76,
                "unit": "mmHg",
                "details": {"demo_only": True},
            },
            {
                "provider": "google_health",
                "source_device": "Pixel Watch / Fitbit",
                "metric_key": "sleep_duration",
                "observed_at": f"{day}T06:45:00",
                "value": 7.35,
                "unit": "hr",
                "details": {"source_metric": "sleep_session", "demo_only": True},
            },
            {
                "provider": "google_health",
                "source_device": "Pixel Watch / Fitbit",
                "metric_key": "walk_session",
                "observed_at": f"{day}T17:40:00",
                "value": 32,
                "unit": "min",
                "details": {"distance_miles": 1.8, "demo_only": True},
            },
            {
                "provider": "google_health",
                "source_device": "Pixel Watch / Fitbit",
                "metric_key": "steps",
                "observed_at": f"{day}T23:59:00",
                "value": 8234,
                "unit": "steps",
                "details": {"demo_only": True},
            },
        ]

    def _daily_checks(self, observations: List[Dict]) -> List[Dict]:
        checks = []
        for check in DAILY_HEALTH_CHECKS:
            evidence = [
                item
                for item in observations
                if item["metric_key"] in check["metric_keys"]
                and self._matches_time_window(item, check)
            ]
            evidence.sort(key=lambda item: item["observed_at"], reverse=True)
            evidence.sort(key=lambda item: self._daily_check_rank(item, check))
            checks.append(
                {
                    **check,
                    "complete": bool(evidence),
                    "evidence": evidence[:3],
                }
            )
        return checks

    def _matches_time_window(self, observation: Dict, check: Dict) -> bool:
        before = check.get("before")
        if not before:
            return True
        observed_time = self._time_from_iso(observation.get("observed_at", ""))
        if not observed_time:
            return True
        hour, minute = [int(part) for part in before.split(":", 1)]
        return observed_time < time(hour, minute)

    def _daily_check_rank(self, observation: Dict, check: Dict) -> tuple:
        metric_key = observation.get("metric_key", "")
        metric_keys = check.get("metric_keys") or []
        metric_rank = metric_keys.index(metric_key) if metric_key in metric_keys else len(metric_keys)
        provider_preference = HEALTH_METRIC_PROVIDER_PREFERENCE.get(metric_key, [])
        provider = observation.get("provider", "")
        provider_rank = (
            provider_preference.index(provider)
            if provider in provider_preference
            else len(provider_preference)
        )
        return (metric_rank, provider_rank)

    def _normalize_observation(self, observation: Dict, provider_hint: str = "") -> Dict:
        if not isinstance(observation, dict):
            raise ValueError("Each health observation must be an object.")
        metric_key = self._clean_key(observation.get("metric_key") or observation.get("type"))
        if not metric_key:
            raise ValueError("Health observation is missing metric_key.")
        provider = self._clean_key(observation.get("provider") or provider_hint or "unknown")
        observed_at = self._normalize_observed_at(str(observation.get("observed_at") or ""))
        local_date = str(observation.get("local_date") or observed_at[:10])
        value = self._numeric_or_none(observation.get("value"))
        value_text = str(observation.get("value_text") or "").strip()
        if not value_text and value is not None:
            value_text = self._format_value(value)
        details = observation.get("details") or {}
        if not isinstance(details, dict):
            details = {"raw_details": details}
        source_device = str(observation.get("source_device") or observation.get("device") or "").strip()
        unit = str(observation.get("unit") or "").strip()
        observation_id = str(observation.get("observation_id") or "").strip()
        if not observation_id:
            observation_id = self._stable_observation_id(
                provider,
                source_device,
                metric_key,
                observed_at,
                value_text,
                unit,
            )
        return {
            "observation_id": observation_id,
            "provider": provider,
            "source_device": source_device,
            "metric_key": metric_key,
            "metric_label": str(observation.get("metric_label") or METRIC_LABELS.get(metric_key) or metric_key.replace("_", " ").title()),
            "category": str(observation.get("category") or METRIC_CATEGORIES.get(metric_key) or "other"),
            "observed_at": observed_at,
            "local_date": local_date,
            "value": value,
            "value_text": value_text,
            "unit": unit,
            "details": details,
        }

    def _normalize_observed_at(self, observed_at: str) -> str:
        observed_at = observed_at.strip()
        if not observed_at:
            return datetime.now().isoformat(timespec="seconds")
        try:
            return datetime.fromisoformat(observed_at.replace("Z", "+00:00")).isoformat(timespec="seconds")
        except ValueError:
            return f"{date.today().isoformat()}T00:00:00"

    def _stable_observation_id(
        self,
        provider: str,
        source_device: str,
        metric_key: str,
        observed_at: str,
        value_text: str,
        unit: str,
    ) -> str:
        raw = "|".join([provider, source_device, metric_key, observed_at, value_text, unit])
        digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]
        return f"health-{digest}"

    def _public_observation(self, row: sqlite3.Row) -> Dict:
        details = self._loads(row["details_json"])
        return {
            "observation_id": row["observation_id"],
            "provider": row["provider"],
            "source_device": row["source_device"],
            "metric_key": row["metric_key"],
            "metric_label": row["metric_label"],
            "category": row["category"],
            "observed_at": row["observed_at"],
            "local_date": row["local_date"],
            "value": row["value"],
            "value_text": row["value_text"],
            "unit": row["unit"],
            "details": details,
            "display_value": self._display_value(row["value_text"], row["unit"]),
        }

    def _public_sync(self, row: sqlite3.Row) -> Dict:
        return {
            "sync_id": row["sync_id"],
            "provider": row["provider"],
            "started_at": row["started_at"],
            "completed_at": row["completed_at"],
            "status": row["status"],
            "observations_seen": int(row["observations_seen"] or 0),
            "observations_inserted": int(row["observations_inserted"] or 0),
            "message": row["message"],
            "details": self._loads(row["details_json"]),
        }

    def _group_by_category(self, observations: List[Dict]) -> Dict[str, Dict]:
        grouped: Dict[str, Dict] = {}
        for item in observations:
            category = item["category"]
            bucket = grouped.setdefault(category, {"count": 0, "metrics": []})
            bucket["count"] += 1
            if item["metric_key"] not in bucket["metrics"]:
                bucket["metrics"].append(item["metric_key"])
        return grouped

    def _recent_day_status(self, day_rows: Iterable[sqlite3.Row], target_date: date) -> List[Dict]:
        rows_by_date = {row["local_date"]: dict(row) for row in day_rows}
        days = []
        for offset in range(13, -1, -1):
            day = target_date - timedelta(days=offset)
            row = rows_by_date.get(day.isoformat(), {})
            observations = int(row.get("observations") or 0)
            days.append(
                {
                    "local_date": day.isoformat(),
                    "has_data": observations > 0,
                    "observations": observations,
                    "metrics": int(row.get("metrics") or 0),
                    "providers": int(row.get("providers") or 0),
                }
            )
        return days

    def _active_zone_minutes_summary(self, trends: List[Dict], target_date: date) -> Dict:
        series = self._active_zone_minutes_series(trends)
        if not series:
            return {}
        points_by_date = {
            point["date"]: point
            for point in series.get("points", [])
            if point.get("date")
        }
        year_points = []
        values_by_date: Dict[str, float] = {}
        start_date = target_date - timedelta(days=HEALTH_TREND_DAYS - 1)
        for offset in range(HEALTH_TREND_DAYS):
            day = start_date + timedelta(days=offset)
            day_key = day.isoformat()
            point = points_by_date.get(day_key)
            value = self._numeric_or_none(point.get("value") if point else None)
            if value is not None:
                values_by_date[day_key] = value
            year_points.append(
                {
                    "date": day_key,
                    "value": value,
                    "status": self._active_zone_minutes_point_status(value),
                }
            )

        current_days = [
            (target_date - timedelta(days=offset)).isoformat()
            for offset in range(6, -1, -1)
        ]
        previous_days = [
            (target_date - timedelta(days=offset)).isoformat()
            for offset in range(13, 6, -1)
        ]
        current_total = sum(values_by_date.get(day, 0) for day in current_days)
        previous_total = sum(values_by_date.get(day, 0) for day in previous_days)
        current_samples = sum(1 for day in current_days if day in values_by_date)
        latest = next(
            (
                point
                for point in reversed(year_points)
                if point.get("value") is not None
            ),
            None,
        )
        status, status_label, trend_message = self._active_zone_minutes_week_status(
            current_total,
            previous_total,
            current_samples,
        )
        metric_key = str(series.get("metric_key") or "")
        return {
            "metric_key": metric_key,
            "metric_label": series.get("metric_label"),
            "provider": series.get("provider"),
            "source_label": "Google Health Active Zone Minutes",
            "unit": series.get("unit"),
            "daily_guide": ACTIVE_ZONE_MINUTES_DAILY_GUIDE,
            "weekly_guide": ACTIVE_ZONE_MINUTES_WEEKLY_GUIDE,
            "this_week_total": round(current_total, 1),
            "previous_week_total": round(previous_total, 1),
            "current_week_samples": current_samples,
            "status": status,
            "status_label": status_label,
            "trend_message": trend_message,
            "latest": latest,
            "points": year_points,
            "is_cardio_load": False,
            "distinction": (
                "Active Zone Minutes are intensity minutes, not Fitbit Cardio Load or Readiness."
            ),
        }

    def _active_zone_minutes_series(self, trends: List[Dict]) -> Optional[Dict]:
        for series in trends:
            if series.get("metric_key") == "active_zone_minutes" and series.get("points"):
                return series
        return None

    def _active_zone_minutes_point_status(self, value: Optional[float]) -> str:
        if value is None:
            return "missing"
        if value >= ACTIVE_ZONE_MINUTES_DAILY_GUIDE:
            return "good"
        if value >= ACTIVE_ZONE_MINUTES_DAILY_GUIDE * 0.5:
            return "mixed"
        return "low"

    def _active_zone_minutes_week_status(
        self,
        current_total: float,
        previous_total: float,
        current_samples: int,
    ) -> tuple:
        if current_samples < 2:
            return (
                "building",
                "Building",
                "Need a few more days before calling the week.",
            )
        if current_total >= ACTIVE_ZONE_MINUTES_WEEKLY_GUIDE:
            return (
                "good",
                "Good week",
                f"{round(current_total, 1)} AZM this week is at or above the general weekly guide.",
            )
        if previous_total and current_total >= previous_total * 1.15:
            return (
                "improving",
                "Improving",
                f"Up {round(current_total - previous_total, 1)} from the previous week.",
            )
        if previous_total and current_total <= previous_total * 0.75:
            return (
                "bad",
                "Low week",
                f"Down {round(previous_total - current_total, 1)} from the previous week.",
            )
        return (
            "steady",
            "Steady",
            f"{round(current_total, 1)} this week; the general weekly guide is {ACTIVE_ZONE_MINUTES_WEEKLY_GUIDE} AZM.",
        )

    def _trend_series(self, rows: Iterable[sqlite3.Row]) -> List[Dict]:
        rows = list(rows)
        primary_withings_sleep_sessions = self._primary_withings_sleep_sessions(rows)
        rows = self._daily_provider_trend_rows(
            rows,
            primary_withings_sleep_sessions,
        )
        series_by_key: Dict[str, Dict] = {}
        metric_order = {metric: index for index, metric in enumerate(HEALTH_TREND_METRICS)}
        for row in rows:
            provider = row["provider"]
            metric_key = row["metric_key"]
            unit = row["unit"] or ""
            provider_specific = metric_key in HEALTH_PROVIDER_SPECIFIC_TREND_METRICS
            key = f"{provider}:{metric_key}:{unit}" if provider_specific else f"{metric_key}:{unit}"
            value = self._numeric_or_none(row["value"])
            if value is None:
                continue
            series = series_by_key.setdefault(
                key,
                {
                    "key": key,
                    "provider": provider if provider_specific else "combined",
                    "metric_key": metric_key,
                    "metric_label": METRIC_LABELS.get(metric_key, metric_key.replace("_", " ").title()),
                    "unit": unit,
                    "points_by_date": {},
                    "order": metric_order.get(metric_key, 999),
                    "provider_specific": provider_specific,
                },
            )
            points = series["points_by_date"].setdefault(row["local_date"], [])
            points.append(
                {
                    "provider": provider,
                    "value": value,
                    "samples": int(row["samples"] or 0),
                }
            )
        trends = []
        for series in series_by_key.values():
            points = []
            for day in sorted(series["points_by_date"]):
                point = self._combined_trend_point(
                    day,
                    series["metric_key"],
                    series["points_by_date"][day],
                )
                if point:
                    points.append(point)
            values = [point["value"] for point in points]
            latest = points[-1] if points else None
            providers = sorted(
                {
                    provider
                    for point in points
                    for provider in point.get("providers", [])
                }
            )
            provider = (
                series["provider"]
                if series.get("provider_specific")
                else providers[0]
                if len(providers) == 1
                else "combined"
            )
            trends.append(
                {
                    **series,
                    "provider": provider,
                    "points": points,
                    "days": len(points),
                    "latest": latest,
                    "min": min(values) if values else None,
                    "max": max(values) if values else None,
                }
            )
        trends.sort(key=lambda item: (item["order"], item["provider"], item["metric_key"]))
        for item in trends:
            item.pop("order", None)
            item.pop("points_by_date", None)
            item.pop("provider_specific", None)
        return trends

    def _combined_trend_point(self, day: str, metric_key: str, rows: List[Dict]) -> Optional[Dict]:
        if not rows:
            return None
        selected = rows
        preference = HEALTH_METRIC_PROVIDER_PREFERENCE.get(metric_key)
        if preference:
            for provider in preference:
                preferred = [row for row in rows if row["provider"] == provider]
                if preferred:
                    selected = preferred
                    break
        values = [row["value"] for row in selected if row.get("value") is not None]
        if not values:
            return None
        return {
            "date": day,
            "value": round(sum(values) / len(values), 2),
            "samples": sum(int(row.get("samples") or 0) for row in selected),
            "providers": sorted({row["provider"] for row in selected}),
        }

    def _daily_provider_trend_rows(
        self,
        rows: Iterable[sqlite3.Row],
        primary_withings_sleep_sessions: Dict[tuple, str],
    ) -> List[Dict]:
        grouped: Dict[tuple, Dict] = {}
        for row in rows:
            provider = row["provider"]
            metric_key = row["metric_key"]
            details = self._loads(row["details_json"])
            if provider == "withings" and metric_key in HEALTH_PRIMARY_SLEEP_TREND_METRICS:
                session_id = str(details.get("withings_sleep_id") or "")
                primary_session_id = primary_withings_sleep_sessions.get(
                    (row["local_date"], provider)
                )
                if primary_session_id and session_id and session_id != primary_session_id:
                    continue
            value = self._numeric_or_none(row["value"])
            if value is None:
                continue
            key = (row["local_date"], provider, metric_key, row["unit"] or "")
            bucket = grouped.setdefault(
                key,
                {
                    "local_date": row["local_date"],
                    "provider": provider,
                    "metric_key": metric_key,
                    "unit": row["unit"] or "",
                    "values": [],
                    "samples": 0,
                },
            )
            bucket["values"].append(value)
            bucket["samples"] += int(row["samples"] or 0)

        aggregated = []
        for bucket in grouped.values():
            values = bucket.pop("values")
            bucket["value"] = (
                sum(values)
                if bucket["metric_key"] in HEALTH_ADDITIVE_TREND_METRICS
                else sum(values) / len(values)
            )
            aggregated.append(bucket)
        return aggregated

    def _primary_withings_sleep_sessions(
        self,
        rows: Iterable[sqlite3.Row],
    ) -> Dict[tuple, str]:
        sessions: Dict[tuple, Dict] = {}
        for row in rows:
            if (
                row["provider"] != "withings"
                or row["metric_key"] not in HEALTH_PRIMARY_SLEEP_TREND_METRICS
            ):
                continue
            details = self._loads(row["details_json"])
            session_id = str(details.get("withings_sleep_id") or "")
            if not session_id:
                continue
            session_key = (row["local_date"], row["provider"], session_id)
            session = sessions.setdefault(
                session_key,
                {
                    "duration": None,
                    "observed_at": "",
                    "session_id": session_id,
                },
            )
            session["observed_at"] = max(
                session["observed_at"],
                str(row["observed_at"] or ""),
            )
            duration = None
            if row["metric_key"] == "sleep_duration":
                duration = self._numeric_or_none(row["value"])
            if duration is None:
                stage_seconds = sum(
                    self._numeric_or_none(details.get(key)) or 0
                    for key in (
                        "lightsleepduration",
                        "deepsleepduration",
                        "remsleepduration",
                    )
                )
                if stage_seconds:
                    duration = stage_seconds / 3600
            if duration is not None:
                session["duration"] = max(session["duration"] or 0, duration)

        primary: Dict[tuple, Dict] = {}
        for (local_date, provider, _session_id), session in sessions.items():
            if session["duration"] is None:
                continue
            day_key = (local_date, provider)
            current = primary.get(day_key)
            rank = (
                session["duration"],
                session["observed_at"],
                session["session_id"],
            )
            current_rank = (
                current["duration"],
                current["observed_at"],
                current["session_id"],
            ) if current else None
            if current_rank is None or rank > current_rank:
                primary[day_key] = session
        return {key: session["session_id"] for key, session in primary.items()}

    def _time_from_iso(self, value: str) -> Optional[time]:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).time().replace(tzinfo=None)
        except ValueError:
            return None

    def _numeric_or_none(self, value):
        if value is None or value == "":
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _integer_or_zero(self, value) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    def _parse_datetime(self, value: str) -> Optional[datetime]:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            return None

    def _format_value(self, value: float) -> str:
        if float(value).is_integer():
            return str(int(value))
        return f"{value:.2f}".rstrip("0").rstrip(".")

    def _display_value(self, value_text: str, unit: str) -> str:
        return " ".join(part for part in [value_text, unit] if part).strip()

    def _clean_key(self, value) -> str:
        return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")

    def _loads(self, value: str) -> Dict:
        try:
            parsed = json.loads(value or "{}")
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
