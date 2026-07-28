import json
import os
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

from health_integrations import HealthIntegrationStore, HealthSyncError
from hub_stats import ActivityStore


class HealthIntegrationStoreTests(unittest.TestCase):
    def make_store(self, temp_dir):
        old_token_file = os.environ.get("CODEX_HEALTH_TOKEN_FILE")
        os.environ["CODEX_HEALTH_TOKEN_FILE"] = str(Path(temp_dir) / "health_tokens.json")
        self.addCleanup(self.restore_token_file_env, old_token_file)
        activity = ActivityStore(str(Path(temp_dir) / "activity.db"))
        return HealthIntegrationStore(activity)

    def restore_token_file_env(self, old_value):
        if old_value is None:
            os.environ.pop("CODEX_HEALTH_TOKEN_FILE", None)
        else:
            os.environ["CODEX_HEALTH_TOKEN_FILE"] = old_value

    def test_fixture_observations_complete_required_daily_evidence(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            result = store.record_observations(
                store.fixture_observations(date(2026, 6, 30)),
                provider_hint="fixture_health_lab",
            )

            self.assertEqual(result["observations_seen"], 7)
            self.assertEqual(result["observations_inserted"], 7)
            dashboard = store.dashboard(date(2026, 6, 30))
            complete_checks = {
                item["key"]
                for item in dashboard["checks"]
                if item["complete"]
            }
            self.assertEqual(dashboard["required_complete"], 4)
            self.assertIn("weight", complete_checks)
            self.assertIn("morning_blood_pressure", complete_checks)
            self.assertIn("walk", complete_checks)
            self.assertIn("sleep", complete_checks)
            self.assertIn("body_composition", complete_checks)

    def test_afternoon_blood_pressure_does_not_complete_morning_check(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            store.record_observations(
                [
                    {
                        "provider": "withings",
                        "source_device": "BPM Connect",
                        "metric_key": "blood_pressure_systolic",
                        "observed_at": "2026-06-30T15:30:00",
                        "value": 122,
                        "unit": "mmHg",
                    }
                ],
                provider_hint="withings",
            )

            checks = {
                item["key"]: item
                for item in store.dashboard(date(2026, 6, 30))["checks"]
            }
            self.assertFalse(checks["morning_blood_pressure"]["complete"])
            self.assertEqual(checks["morning_blood_pressure"]["evidence"], [])

    def test_duplicate_observations_are_ignored_by_stable_id(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            observation = {
                "provider": "withings",
                "source_device": "Body Scan",
                "metric_key": "weight",
                "observed_at": "2026-06-30T07:12:00",
                "value": 123.4,
                "unit": "lb",
            }

            first = store.record_observations([observation], provider_hint="withings")
            second = store.record_observations([observation], provider_hint="withings")
            self.assertEqual(first["observations_inserted"], 1)
            self.assertEqual(second["observations_inserted"], 0)

    def test_dashboard_prefers_withings_weight_and_sleep(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            target_date = date(2026, 7, 1)
            store.record_observations(
                [
                    {
                        "observation_id": "withings-weight",
                        "provider": "withings",
                        "source_device": "Body Scan",
                        "metric_key": "weight",
                        "observed_at": "2026-07-01T07:00:00",
                        "value": 180,
                        "unit": "lb",
                    },
                    {
                        "observation_id": "google-weight",
                        "provider": "google_health",
                        "source_device": "Google Health",
                        "metric_key": "weight",
                        "observed_at": "2026-07-01T07:05:00",
                        "value": 999,
                        "unit": "lb",
                    },
                    {
                        "observation_id": "withings-sleep-score",
                        "provider": "withings",
                        "source_device": "Sleep Analyzer",
                        "metric_key": "sleep_score",
                        "observed_at": "2026-07-01T06:45:00",
                        "value": 82,
                        "unit": "score",
                    },
                    {
                        "observation_id": "google-sleep-score",
                        "provider": "google_health",
                        "source_device": "Pixel Watch",
                        "metric_key": "sleep_score",
                        "observed_at": "2026-07-01T06:50:00",
                        "value": 90,
                        "unit": "score",
                    },
                    {
                        "observation_id": "withings-sleep-duration",
                        "provider": "withings",
                        "source_device": "Sleep Analyzer",
                        "metric_key": "sleep_duration",
                        "observed_at": "2026-07-01T06:45:00",
                        "value": 7.4,
                        "unit": "hr",
                    },
                    {
                        "observation_id": "google-sleep-duration",
                        "provider": "google_health",
                        "source_device": "Pixel Watch",
                        "metric_key": "sleep_duration",
                        "observed_at": "2026-07-01T06:50:00",
                        "value": 6.9,
                        "unit": "hr",
                    },
                ],
                provider_hint="manual_test",
            )

            dashboard = store.dashboard(target_date)
            trends = {
                (item["provider"], item["metric_key"]): item
                for item in dashboard["trends"]
            }

            self.assertEqual(trends[("withings", "weight")]["latest"]["value"], 180)
            self.assertNotIn(("google_health", "weight"), trends)
            self.assertEqual(trends[("withings", "sleep_score")]["latest"]["value"], 82)
            self.assertEqual(trends[("withings", "sleep_duration")]["latest"]["value"], 7.4)
            self.assertNotIn(("google_health", "sleep_score"), trends)
            self.assertNotIn(("google_health", "sleep_duration"), trends)
            self.assertNotIn(("combined", "sleep_score"), trends)
            self.assertNotIn(("combined", "sleep_duration"), trends)
            sleep_check = next(item for item in dashboard["checks"] if item["key"] == "sleep")
            self.assertEqual(sleep_check["evidence"][0]["provider"], "withings")

    def test_sleep_trends_use_longest_session_instead_of_averaging_fragments(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            target_date = date(2026, 7, 21)
            main_details = {
                "withings_sleep_id": "main",
                "lightsleepduration": 11700,
                "deepsleepduration": 5100,
                "remsleepduration": 7440,
            }
            fragment_details = {
                "withings_sleep_id": "fragment",
                "lightsleepduration": 180,
                "deepsleepduration": 0,
                "remsleepduration": 0,
            }
            observations = []
            for record_id, observed_at, score, duration, deep, details in (
                ("main", "2026-07-21T06:28:00", 77, 6.73, 1.42, main_details),
                ("fragment", "2026-07-21T23:14:00", 20, 0.05, 0, fragment_details),
            ):
                for metric_key, value, unit in (
                    ("sleep_score", score, "score"),
                    ("sleep_duration", duration, "hr"),
                    ("sleep_deep_duration", deep, "hr"),
                ):
                    observations.append(
                        {
                            "observation_id": f"withings-{metric_key}-{record_id}",
                            "provider": "withings",
                            "source_device": "Withings Sleep",
                            "metric_key": metric_key,
                            "observed_at": observed_at,
                            "local_date": target_date.isoformat(),
                            "value": value,
                            "unit": unit,
                            "details": details,
                        }
                    )
            store.record_observations(observations, provider_hint="withings")

            trends = {
                item["metric_key"]: item
                for item in store.dashboard(target_date)["trends"]
            }

            self.assertEqual(trends["sleep_score"]["latest"]["value"], 77)
            self.assertEqual(trends["sleep_duration"]["latest"]["value"], 6.73)
            self.assertEqual(trends["sleep_deep_duration"]["latest"]["value"], 1.42)
            self.assertEqual(trends["sleep_score"]["latest"]["samples"], 1)

    def test_raw_trend_rows_preserve_provider_aggregation(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            target_date = date(2026, 7, 21)
            observations = []
            for index, (provider, active_energy, temperature) in enumerate(
                (
                    ("google_health", 10, 36),
                    ("google_health", 20, 38),
                    ("withings", 100, 40),
                )
            ):
                for metric_key, value, unit in (
                    ("active_energy", active_energy, "kcal"),
                    ("body_temperature", temperature, "C"),
                ):
                    observations.append(
                        {
                            "observation_id": f"{provider}-{metric_key}-{index}",
                            "provider": provider,
                            "source_device": provider,
                            "metric_key": metric_key,
                            "observed_at": f"2026-07-21T0{index + 6}:00:00",
                            "local_date": target_date.isoformat(),
                            "value": value,
                            "unit": unit,
                        }
                    )
            store.record_observations(observations, provider_hint="test")

            trends = {
                item["metric_key"]: item
                for item in store.dashboard(target_date)["trends"]
            }

            self.assertEqual(trends["active_energy"]["latest"]["value"], 65)
            self.assertEqual(trends["body_temperature"]["latest"]["value"], 38.5)
            self.assertEqual(trends["active_energy"]["latest"]["samples"], 3)

    def test_legacy_demo_observations_are_purged(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            target_date = date.today()
            inserted = store.record_observations(
                store._legacy_demo_observations(target_date),
                provider_hint="legacy_demo",
            )
            self.assertEqual(inserted["observations_inserted"], 7)

            result = store.purge_demo_observations()

            self.assertEqual(result["deleted"], 7)
            dashboard = store.dashboard(target_date)
            self.assertEqual(dashboard["observations_today"], 0)
            self.assertEqual(dashboard["required_complete"], 0)

    def test_provider_status_reports_missing_credentials(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_WITHINGS_CLIENT_ID": "",
                    "CODEX_WITHINGS_CLIENT_SECRET": "",
                    "CODEX_WITHINGS_REDIRECT_URI": "",
                    "CODEX_GOOGLE_HEALTH_CLIENT_ID": "",
                },
            ):
                store = self.make_store(temp_dir)
                statuses = {
                    provider["key"]: provider
                    for provider in store.provider_statuses()
                }

            self.assertEqual(statuses["withings"]["connection_status"], "needs_credentials")
            self.assertEqual(statuses["google_health"]["connection_status"], "needs_credentials")

    def test_google_health_provider_requires_google_health_credentials(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_GOOGLE_HEALTH_CLIENT_ID": "google-client",
                },
            ):
                store = self.make_store(temp_dir)
                google_status = {
                    provider["key"]: provider
                    for provider in store.provider_statuses()
                }["google_health"]
            self.assertEqual(google_status["connection_status"], "ready_to_authorize")
            self.assertEqual(google_status["missing_env"], [])

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_GOOGLE_HEALTH_CLIENT_ID": "",
                    "CODEX_FITBIT_CLIENT_ID": "fitbit-client",
                },
            ):
                store = self.make_store(temp_dir)
                fitbit_alias_status = {
                    provider["key"]: provider
                    for provider in store.provider_statuses()
                }["google_health"]
            self.assertEqual(fitbit_alias_status["connection_status"], "needs_credentials")
            self.assertEqual(
                fitbit_alias_status["missing_env"],
                ["CODEX_GOOGLE_HEALTH_CLIENT_ID"],
            )

    def test_google_health_old_fit_scope_requires_reconnect(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_GOOGLE_HEALTH_CLIENT_ID": "google-client",
                },
            ):
                store = self.make_store(temp_dir)
                store._save_provider_token(
                    "google_health",
                    {
                        "access_token": "google-access-token",
                        "refresh_token": "google-refresh-token",
                        "scope": "openid email profile https://www.googleapis.com/auth/fitness.activity.read",
                        "expires_in": 3600,
                        "token_type": "Bearer",
                    },
                )
                google_status = {
                    provider["key"]: provider
                    for provider in store.provider_statuses()
                }["google_health"]

            self.assertEqual(google_status["connection_status"], "ready_to_authorize")
            self.assertTrue(google_status["has_token"])
            self.assertIn("Reconnect Google Health", google_status["next_step"])

    def test_google_health_service_disabled_error_is_actionable_once(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            payload = {
                "error": {
                    "code": 403,
                    "message": "Google Health API has not been used in project 834405217437 before or it is disabled.",
                    "status": "PERMISSION_DENIED",
                    "details": [
                        {
                            "reason": "SERVICE_DISABLED",
                            "metadata": {
                                "serviceTitle": "Google Health API",
                                "containerInfo": "834405217437",
                                "activationUrl": "https://console.developers.google.com/apis/api/health.googleapis.com/overview?project=834405217437",
                            },
                        }
                    ],
                }
            }

            description = store._google_api_error_description(payload)
            summary = store._source_error_summary(
                "Google Health sync could not fetch any sources",
                {
                    "steps": f"Google API HTTP 403: {description}",
                    "distance": f"Google API HTTP 403: {description}",
                },
            )

            self.assertIn("Google Health API is disabled for project 834405217437", summary)
            self.assertIn("health.googleapis.com/overview?project=834405217437", summary)
            self.assertEqual(summary.count("Google API HTTP 403"), 1)
            self.assertNotIn("distance:", summary)

    def test_google_health_sync_logs_rollup_request_debug_on_google_error(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_GOOGLE_HEALTH_CLIENT_ID": "google-client",
                    "CODEX_GOOGLE_HEALTH_CLIENT_SECRET": "google-secret",
                },
            ):
                store = self.make_store(temp_dir)
                store._save_provider_token(
                    "google_health",
                    {
                        "access_token": "google-access-token",
                        "refresh_token": "google-refresh-token",
                        "scope": "openid email profile https://www.googleapis.com/auth/fitness.activity.read https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
                        "expires_in": 3600,
                        "token_type": "Bearer",
                    },
                )

                def fake_google_json_post(url, payload, access_token):
                    raise HealthSyncError(
                        "Google API HTTP 400: Invalid argument in request.",
                        {
                            "response": {
                                "error": {
                                    "code": 400,
                                    "message": "Invalid argument in request.",
                                    "status": "INVALID_ARGUMENT",
                                }
                            }
                        },
                    )

                with patch.object(
                    store,
                    "_google_health_get",
                    return_value={"sub": "google-user", "email": "user@example.test"},
                ), patch.object(
                    store,
                    "_google_health_json_post",
                    side_effect=fake_google_json_post,
                ):
                    result = store.sync_provider("google_health")

            self.assertFalse(result["ok"])
            self.assertIn("Google API HTTP 400", result["message"])
            latest = result["dashboard"]["sync_log"][0]
            self.assertEqual(latest["status"], "failed")
            debug = latest["details"]["google_health_debug"]
            distance_debug = debug["distance"]
            self.assertEqual(
                distance_debug["response"]["error"]["status"],
                "INVALID_ARGUMENT",
            )
            self.assertTrue(
                distance_debug["request"]["url"].endswith(
                    "/v4/users/me/dataTypes/distance/dataPoints:dailyRollUp"
                )
            )
            self.assertEqual(distance_debug["request"]["payload"]["windowSizeDays"], 1)
            self.assertEqual(distance_debug["request"]["payload"]["pageSize"], 14)
            self.assertNotIn("google-access-token", json.dumps(debug))

    def test_withings_authorization_url_uses_local_credentials(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_WITHINGS_CLIENT_ID": "client-123",
                    "CODEX_WITHINGS_CLIENT_SECRET": "secret-456",
                    "CODEX_WITHINGS_REDIRECT_URI": "http://127.0.0.1:8000/api/health/withings/callback",
                },
            ):
                store = self.make_store(temp_dir)
                result = store.begin_withings_authorization(
                    "http://192.168.86.40:8000/api/health/withings/callback"
                )

            query = parse_qs(urlparse(result["authorization_url"]).query)
            self.assertEqual(result["provider"], "withings")
            self.assertEqual(query["client_id"], ["client-123"])
            self.assertEqual(query["response_type"], ["code"])
            self.assertEqual(query["scope"], ["user.info,user.metrics,user.activity"])
            self.assertEqual(
                query["redirect_uri"],
                ["http://192.168.86.40:8000/api/health/withings/callback"],
            )
            self.assertTrue(query["state"][0].startswith("withings-"))

    def test_withings_callback_exchanges_code_and_stores_token_metadata(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_WITHINGS_CLIENT_ID": "client-123",
                    "CODEX_WITHINGS_CLIENT_SECRET": "secret-456",
                    "CODEX_WITHINGS_REDIRECT_URI": "http://127.0.0.1:8000/api/health/withings/callback",
                },
            ):
                store = self.make_store(temp_dir)
                callback_uri = "http://192.168.86.40:8000/api/health/withings/callback"
                state = parse_qs(
                    urlparse(
                        store.begin_withings_authorization(callback_uri)["authorization_url"]
                    ).query
                )["state"][0]

                def fake_withings_post(path, params, access_token=""):
                    if path == "/v2/signature":
                        self.assertEqual(params["action"], "getnonce")
                        self.assertEqual(params["client_id"], "client-123")
                        self.assertIn("signature", params)
                        return {"nonce": "nonce-abc"}
                    if path == "/v2/oauth2":
                        self.assertEqual(params["action"], "requesttoken")
                        self.assertEqual(params["code"], "auth-code")
                        self.assertEqual(params["redirect_uri"], callback_uri)
                        self.assertEqual(params["grant_type"], "authorization_code")
                        self.assertEqual(params["nonce"], "nonce-abc")
                        self.assertIn("signature", params)
                        return {
                            "userid": "user-789",
                            "access_token": "access-token",
                            "refresh_token": "refresh-token",
                            "scope": "user.info,user.metrics,user.activity",
                            "expires_in": 10800,
                            "token_type": "Bearer",
                        }
                    raise AssertionError(f"Unexpected Withings path: {path}")

                with patch.object(store, "_withings_post", side_effect=fake_withings_post):
                    result = store.complete_withings_authorization("auth-code", state)

                statuses = {
                    provider["key"]: provider
                    for provider in result["dashboard"]["providers"]
                }
                token_path = Path(os.environ["CODEX_HEALTH_TOKEN_FILE"])
                token_data = json.loads(token_path.read_text(encoding="utf-8"))

            self.assertTrue(result["ok"])
            self.assertEqual(statuses["withings"]["connection_status"], "connected")
            self.assertEqual(statuses["withings"]["authorized_user_id"], "user-789")
            self.assertNotIn("access_token", statuses["withings"])
            self.assertEqual(token_data["withings"]["refresh_token"], "refresh-token")

    def test_withings_refresh_preserves_existing_refresh_token_when_omitted(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_WITHINGS_CLIENT_ID": "client-123",
                    "CODEX_WITHINGS_CLIENT_SECRET": "secret-456",
                    "CODEX_WITHINGS_REDIRECT_URI": "http://127.0.0.1:8000/api/health/withings/callback",
                },
            ):
                store = self.make_store(temp_dir)
                token_record = {
                    "userid": "user-789",
                    "access_token": "old-access-token",
                    "refresh_token": "old-refresh-token",
                    "scope": "user.info,user.metrics,user.activity",
                    "expires_in": 0,
                    "token_type": "Bearer",
                }

                def fake_withings_post(path, params, access_token=""):
                    self.assertEqual(path, "/v2/oauth2")
                    self.assertEqual(params["grant_type"], "refresh_token")
                    self.assertEqual(params["refresh_token"], "old-refresh-token")
                    return {
                        "userid": "user-789",
                        "access_token": "new-access-token",
                        "scope": "user.info,user.metrics,user.activity",
                        "expires_in": 10800,
                        "token_type": "Bearer",
                    }

                with patch.object(store, "_withings_nonce", return_value="nonce-abc"), patch.object(
                    store,
                    "_withings_post",
                    side_effect=fake_withings_post,
                ):
                    refreshed = store._refresh_withings_access_token(token_record)

            self.assertEqual(refreshed["access_token"], "new-access-token")
            self.assertEqual(refreshed["refresh_token"], "old-refresh-token")

    def test_google_health_authorization_url_uses_desktop_loopback_and_pkce(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_PORT": "8000",
                    "CODEX_GOOGLE_HEALTH_CLIENT_ID": "google-client",
                    "CODEX_GOOGLE_HEALTH_CLIENT_SECRET": "google-secret",
                    "CODEX_GOOGLE_HEALTH_REDIRECT_URI": "",
                    "CODEX_GOOGLE_HEALTH_SCOPE": "openid email profile",
                },
            ):
                store = self.make_store(temp_dir)
                result = store.begin_google_health_authorization()

            query = parse_qs(urlparse(result["authorization_url"]).query)
            self.assertEqual(result["provider"], "google_health")
            self.assertEqual(query["client_id"], ["google-client"])
            self.assertEqual(query["response_type"], ["code"])
            self.assertEqual(query["scope"], ["openid email profile"])
            self.assertEqual(
                query["redirect_uri"],
                ["http://127.0.0.1:8000/api/health/google/callback"],
            )
            self.assertEqual(query["access_type"], ["offline"])
            self.assertEqual(query["prompt"], ["consent"])
            self.assertEqual(query["code_challenge_method"], ["S256"])
            self.assertTrue(query["state"][0].startswith("google-health-"))
            self.assertNotIn("=", query["code_challenge"][0])

    def test_google_health_callback_exchanges_code_and_stores_token_metadata(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_GOOGLE_HEALTH_CLIENT_ID": "google-client",
                    "CODEX_GOOGLE_HEALTH_CLIENT_SECRET": "google-secret",
                    "CODEX_GOOGLE_HEALTH_SCOPE": "openid email profile https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
                },
            ):
                store = self.make_store(temp_dir)
                callback_uri = "http://127.0.0.1:8000/api/health/google/callback"
                state = parse_qs(
                    urlparse(
                        store.begin_google_health_authorization(callback_uri)[
                            "authorization_url"
                        ]
                    ).query
                )["state"][0]

                def fake_google_post(url, params):
                    self.assertEqual(url, "https://oauth2.googleapis.com/token")
                    self.assertEqual(params["client_id"], "google-client")
                    self.assertEqual(params["client_secret"], "google-secret")
                    self.assertEqual(params["code"], "auth-code")
                    self.assertEqual(params["redirect_uri"], callback_uri)
                    self.assertEqual(params["grant_type"], "authorization_code")
                    self.assertTrue(params["code_verifier"])
                    return {
                        "access_token": "google-access-token",
                        "refresh_token": "google-refresh-token",
                        "scope": "openid email profile https://www.googleapis.com/auth/fitness.activity.read https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
                        "expires_in": 3600,
                        "token_type": "Bearer",
                    }

                with patch.object(store, "_google_health_post", side_effect=fake_google_post):
                    result = store.complete_google_health_authorization("auth-code", state)

                statuses = {
                    provider["key"]: provider
                    for provider in result["dashboard"]["providers"]
                }
                token_path = Path(os.environ["CODEX_HEALTH_TOKEN_FILE"])
                token_data = json.loads(token_path.read_text(encoding="utf-8"))

            self.assertTrue(result["ok"])
            self.assertEqual(statuses["google_health"]["connection_status"], "connected")
            self.assertNotIn("access_token", statuses["google_health"])
            self.assertEqual(
                token_data["google_health"]["refresh_token"],
                "google-refresh-token",
            )

    def test_dashboard_is_read_only_and_ignores_legacy_step_estimates(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            day = "2026-07-06"
            store._insert_normalized_observations(
                store._normalize_observation(item, "google_health")
                for item in [
                    {
                        "observation_id": f"google-fit-estimated-steps-{day}",
                        "provider": "google_health",
                        "metric_key": "steps",
                        "observed_at": f"{day}T23:59:00",
                        "local_date": day,
                        "value": 25490,
                        "unit": "steps",
                    },
                    {
                        "observation_id": f"google-health-walking-distance-{day}",
                        "provider": "google_health",
                        "metric_key": "walking_distance",
                        "observed_at": f"{day}T23:59:00",
                        "local_date": day,
                        "value": 0.2,
                        "unit": "mi",
                        "details": {"import_method": "dataPoints.dailyRollUp"},
                    },
                    {
                        "observation_id": f"google-health-active-minutes-{day}",
                        "provider": "google_health",
                        "metric_key": "active_minutes",
                        "observed_at": f"{day}T23:59:00",
                        "local_date": day,
                        "value": 2,
                        "unit": "min",
                        "details": {"import_method": "dataPoints.dailyRollUp"},
                    },
                    {
                        "observation_id": f"google-health-derived-walking_distance-{day}",
                        "provider": "google_health",
                        "metric_key": "walking_distance",
                        "observed_at": f"{day}T23:59:00",
                        "local_date": day,
                        "value": 12.07,
                        "unit": "mi",
                        "details": {"import_method": "step_count_estimate"},
                    },
                ]
            )
            with store.connect() as connection:
                before = [tuple(row) for row in connection.execute(
                    "SELECT observation_id, value FROM health_observations ORDER BY observation_id"
                ).fetchall()]

            first = store.dashboard(date(2026, 7, 6))
            second = store.dashboard(date(2026, 7, 6))
            with store.connect() as connection:
                after = [tuple(row) for row in connection.execute(
                    "SELECT observation_id, value FROM health_observations ORDER BY observation_id"
                ).fetchall()]

            observations = {item["metric_key"]: item for item in first["recent_observations"]}
            self.assertEqual(observations["walking_distance"]["value"], 0.2)
            self.assertEqual(observations["active_minutes"]["value"], 2)
            self.assertNotIn("activity_repair", first)
            self.assertEqual(first, second)
            self.assertEqual(before, after)

    def test_google_health_refresh_reconciles_zero_and_absent_rollups(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            first_day = date(2026, 7, 5)
            second_day = date(2026, 7, 6)
            store._insert_normalized_observations(
                store._normalize_observation(item, "google_health")
                for item in [
                    {
                        "observation_id": "old-total-calories-first",
                        "provider": "google_health",
                        "metric_key": "total_calories",
                        "observed_at": "2026-07-05T23:59:00",
                        "local_date": first_day.isoformat(),
                        "value": 2100,
                        "unit": "kcal",
                    },
                    {
                        "observation_id": "old-total-calories-second",
                        "provider": "google_health",
                        "metric_key": "total_calories",
                        "observed_at": "2026-07-06T23:59:00",
                        "local_date": second_day.isoformat(),
                        "value": 390,
                        "unit": "kcal",
                    },
                ]
            )
            zero_observation = store._google_health_rollup_observation(
                "total-calories",
                {
                    "civilStartTime": {
                        "date": {"year": 2026, "month": 7, "day": 6}
                    },
                    "totalCalories": {"kcalSum": "0"},
                },
            )
            self.assertIsNotNone(zero_observation)
            zero = store._normalize_observation(zero_observation, "google_health")

            result = store._refresh_google_health_observations(
                [zero],
                {"sources": {"total-calories": 1}, "errors": {}},
                first_day,
                second_day,
            )

            with store.connect() as connection:
                rows = [tuple(row) for row in connection.execute(
                    "SELECT local_date, value FROM health_observations "
                    "WHERE provider = 'google_health' AND metric_key = 'total_calories'"
                ).fetchall()]
            self.assertEqual(result["metrics_replaced"]["total_calories"], 2)
            self.assertEqual(rows, [(second_day.isoformat(), 0.0)])
            trend = next(
                item
                for item in store.dashboard(second_day)["trends"]
                if item["metric_key"] == "total_calories"
            )
            self.assertEqual(trend["latest"]["value"], 0)

    def test_google_health_refresh_rolls_back_cleanup_when_insert_fails(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            day = date(2026, 7, 6)
            original = [
                {
                    "observation_id": "old-steps",
                    "provider": "google_health",
                    "metric_key": "steps",
                    "observed_at": "2026-07-06T23:59:00",
                    "local_date": day.isoformat(),
                    "value": 9000,
                    "unit": "steps",
                },
                {
                    "observation_id": "google-health-derived-walking_distance-2026-07-06",
                    "provider": "google_health",
                    "metric_key": "walking_distance",
                    "observed_at": "2026-07-06T23:59:00",
                    "local_date": day.isoformat(),
                    "value": 4.2,
                    "unit": "mi",
                    "details": {"import_method": "step_count_estimate"},
                },
            ]
            store._insert_normalized_observations(
                store._normalize_observation(item, "google_health") for item in original
            )
            with store.connect() as connection:
                before = [tuple(row) for row in connection.execute(
                    "SELECT observation_id, metric_key, value FROM health_observations "
                    "ORDER BY observation_id"
                ).fetchall()]
                connection.execute(
                    """
                    CREATE TRIGGER fail_total_calories_refresh
                    BEFORE INSERT ON health_observations
                    WHEN NEW.metric_key = 'total_calories'
                    BEGIN
                        SELECT RAISE(ABORT, 'forced refresh failure');
                    END
                    """
                )
            normalized = [
                store._normalize_observation(
                    {
                        "observation_id": "new-steps",
                        "provider": "google_health",
                        "metric_key": "steps",
                        "observed_at": "2026-07-06T23:59:00",
                        "local_date": day.isoformat(),
                        "value": 13682,
                        "unit": "steps",
                    },
                    "google_health",
                ),
                store._normalize_observation(
                    {
                        "observation_id": "new-total-calories",
                        "provider": "google_health",
                        "metric_key": "total_calories",
                        "observed_at": "2026-07-06T23:59:00",
                        "local_date": day.isoformat(),
                        "value": 2728,
                        "unit": "kcal",
                    },
                    "google_health",
                ),
            ]

            with self.assertRaises(sqlite3.IntegrityError):
                store._refresh_google_health_observations(
                    normalized,
                    {"sources": {"steps": 1, "total-calories": 1}, "errors": {}},
                    day,
                    day,
                )

            with store.connect() as connection:
                after = [tuple(row) for row in connection.execute(
                    "SELECT observation_id, metric_key, value FROM health_observations "
                    "ORDER BY observation_id"
                ).fetchall()]
            self.assertEqual(before, after)


    def test_google_health_sync_imports_rollup_metrics(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            with patch.dict(
                os.environ,
                {
                    "CODEX_GOOGLE_HEALTH_CLIENT_ID": "google-client",
                    "CODEX_GOOGLE_HEALTH_CLIENT_SECRET": "google-secret",
                },
            ):
                store = self.make_store(temp_dir)
                store._save_provider_token(
                    "google_health",
                    {
                        "access_token": "google-access-token",
                        "refresh_token": "google-refresh-token",
                        "scope": "openid email profile https://www.googleapis.com/auth/fitness.activity.read https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
                        "expires_in": 3600,
                        "token_type": "Bearer",
                    },
                )

                today = date.today()
                start_date = date.fromordinal(today.toordinal() - 13)
                start_time = f"{today.isoformat()}T00:00:00-05:00"
                end_time = f"{today.isoformat()}T23:59:59-05:00"

                def rollup(field, value):
                    return {
                        "rollupDataPoints": [
                            {
                                "civilStartTime": {
                                    "date": {
                                        "year": today.year,
                                        "month": today.month,
                                        "day": today.day,
                                    }
                                },
                                "civilEndTime": {
                                    "date": {
                                        "year": today.year,
                                        "month": today.month,
                                        "day": today.day,
                                    }
                                },
                                field: value,
                            }
                        ]
                    }

                def fit_bucket(value):
                    return {
                        "bucket": [
                            {
                                "startTimeMillis": str(
                                    int(datetime.combine(today, datetime.min.time()).timestamp() * 1000)
                                ),
                                "endTimeMillis": str(
                                    int(datetime.combine(today, datetime.max.time()).timestamp() * 1000)
                                ),
                                "dataset": [
                                    {
                                        "point": [
                                            {
                                                "value": [
                                                    {
                                                        "intVal": str(value),
                                                    }
                                                ]
                                            }
                                        ]
                                    }
                                ],
                            }
                        ]
                    }

                requested_types = []
                listed_types = []
                fit_requests = []
                rollup_request_counts = {}
                rollup_responses = {
                    "steps": rollup("steps", {"countSum": "9194"}),
                    "distance": rollup("distance", {"millimetersSum": "9141074"}),
                    "active-minutes": rollup(
                        "activeMinutes",
                        {
                            "activeMinutesRollupByActivityLevel": [
                                {"activityLevel": "LIGHT", "activeMinutesSum": "30"},
                                {"activityLevel": "MODERATE", "activeMinutesSum": "15"},
                            ]
                        },
                    ),
                    "active-zone-minutes": rollup(
                        "activeZoneMinutes",
                        {
                            "sumInFatBurnHeartZone": "12",
                            "sumInCardioHeartZone": "14",
                            "sumInPeakHeartZone": "10",
                        },
                    ),
                    "active-energy-burned": rollup(
                        "activeEnergyBurned",
                        {"kcalSum": "555"},
                    ),
                    "total-calories": rollup(
                        "totalCalories",
                        {"kcalSum": "2728"},
                    ),
                    "heart-rate": rollup("heartRate", {"beatsPerMinuteAvg": 71.2}),
                    "core-body-temperature": rollup(
                        "coreBodyTemperature",
                        {"temperatureCelsiusAvg": 36.7},
                    ),
                }

                def fake_google_json_post(url, payload, access_token):
                    if url == "https://www.googleapis.com/fitness/v1/users/me/dataset:aggregate":
                        fit_requests.append(payload)
                        self.assertEqual(access_token, "google-access-token")
                        self.assertEqual(
                            payload["aggregateBy"][0]["dataSourceId"],
                            "derived:com.google.step_count.delta:com.google.android.gms:estimated_steps",
                        )
                        self.assertEqual(payload["bucketByTime"]["period"]["type"], "day")
                        self.assertEqual(payload["bucketByTime"]["period"]["value"], 1)
                        return fit_bucket(9194)
                    self.assertTrue(
                        url.startswith(
                            "https://health.googleapis.com/v4/users/me/dataTypes/"
                        )
                    )
                    self.assertTrue(url.endswith("/dataPoints:dailyRollUp"))
                    data_type = url.split("/dataTypes/", 1)[1].split("/", 1)[0]
                    requested_types.append(data_type)
                    rollup_request_counts[data_type] = rollup_request_counts.get(data_type, 0) + 1
                    self.assertEqual(access_token, "google-access-token")
                    self.assertEqual(payload["windowSizeDays"], 1)
                    self.assertEqual(payload["pageSize"], 14)
                    self.assertEqual(
                        payload["dataSourceFamily"],
                        "users/me/dataSourceFamilies/all-sources",
                    )
                    self.assertEqual(
                        payload["range"]["start"]["date"],
                        {"year": start_date.year, "month": start_date.month, "day": start_date.day},
                    )
                    self.assertEqual(
                        payload["range"]["end"]["date"],
                        {
                            "year": (today + timedelta(days=1)).year,
                            "month": (today + timedelta(days=1)).month,
                            "day": (today + timedelta(days=1)).day,
                        },
                    )
                    if rollup_request_counts[data_type] == 1:
                        if data_type == "distance":
                            return rollup("distance", {"millimetersSum": "1609344"})
                        if data_type == "active-energy-burned":
                            return rollup("activeEnergyBurned", {"kcalSum": "100"})
                        if data_type == "total-calories":
                            return rollup("totalCalories", {"kcalSum": "390"})
                    return rollup_responses[data_type]

                def fake_google_get(url, access_token):
                    self.assertEqual(access_token, "google-access-token")
                    if url == "https://www.googleapis.com/oauth2/v3/userinfo":
                        return {"sub": "google-user", "email": "user@example.test"}
                    data_type = url.split("/dataTypes/", 1)[1].split("/", 1)[0]
                    listed_types.append(data_type)
                    self.assertIn("filter=", url)
                    if data_type == "steps":
                        return {
                            "dataPoints": [
                                {
                                    "name": "users/me/dataTypes/steps/dataPoints/steps-1",
                                    "dataSource": {
                                        "application": {"name": "Fitbit"},
                                        "device": {"model": "Pixel Watch"},
                                    },
                                    "steps": {
                                        "interval": {
                                            "civilStartTime": {
                                                "date": {
                                                    "year": today.year,
                                                    "month": today.month,
                                                    "day": today.day,
                                                }
                                            },
                                            "startTime": start_time,
                                            "endTime": end_time,
                                        },
                                        "count": "9000",
                                    },
                                },
                                {
                                    "name": "users/me/dataTypes/steps/dataPoints/steps-2",
                                    "steps": {
                                        "interval": {
                                            "civilStartTime": {
                                                "date": {
                                                    "year": today.year,
                                                    "month": today.month,
                                                    "day": today.day,
                                                }
                                            },
                                            "startTime": start_time,
                                            "endTime": end_time,
                                        },
                                        "count": "194",
                                    },
                                },
                            ]
                        }
                    if data_type == "sleep":
                        return {
                            "dataPoints": [
                                {
                                    "name": "users/me/dataTypes/sleep/dataPoints/sleep-1",
                                    "sleep": {
                                        "interval": {
                                            "civilEndTime": {
                                                "date": {
                                                    "year": today.year,
                                                    "month": today.month,
                                                    "day": today.day,
                                                }
                                            },
                                            "startTime": f"{today.isoformat()}T00:00:00-05:00",
                                            "endTime": f"{today.isoformat()}T07:45:00-05:00",
                                        },
                                        "summary": {
                                            "minutesAsleep": "420",
                                            "sleepScore": 88,
                                        },
                                    },
                                }
                            ]
                        }
                    if data_type == "exercise":
                        final_sync = listed_types.count("exercise") > 1
                        return {
                            "dataPoints": [
                                {
                                    "name": "users/me/dataTypes/exercise/dataPoints/run-1",
                                    "dataSource": {
                                        "application": {"name": "Fitbit"},
                                        "device": {"model": "Pixel Watch"},
                                    },
                                    "exercise": {
                                        "interval": {
                                            "civilStartTime": {
                                                "date": {
                                                    "year": today.year,
                                                    "month": today.month,
                                                    "day": today.day,
                                                }
                                            },
                                            "startTime": f"{today.isoformat()}T18:00:00-05:00",
                                            "endTime": f"{today.isoformat()}T18:32:00-05:00",
                                        },
                                        "exerciseType": "running",
                                        "displayName": "Treadmill run",
                                        "activeDuration": "246s" if final_sync else "120s",
                                        "metricsSummary": {
                                            "caloriesKcal": 42 if final_sync else 20,
                                            "distanceMillimeters": 760000 if final_sync else 350000,
                                            "steps": "650" if final_sync else "300",
                                            "averageHeartRateBeatsPerMinute": 142 if final_sync else 129,
                                            "activeZoneMinutes": 7 if final_sync else 1,
                                            "averageSpeedMillimetersPerSecond": 3129.28,
                                            "averagePaceSecondsPerMeter": 0.3194,
                                        },
                                    },
                                }
                            ]
                        }
                    raise AssertionError(f"Unexpected Google Health list URL: {url}")

                store.record_observations(
                    [
                        {
                            "observation_id": f"google-health-steps-raw-{today.isoformat()}",
                            "provider": "google_health",
                            "source_device": "Old raw Google steps",
                            "metric_key": "steps",
                            "observed_at": end_time,
                            "local_date": today.isoformat(),
                            "value": 21,
                            "unit": "steps",
                            "details": {"import_method": "dataPoints.list"},
                        },
                        {
                            "observation_id": f"google-health-steps-{today.isoformat()}",
                            "provider": "google_health",
                            "source_device": "Old Google rollup",
                            "metric_key": "steps",
                            "observed_at": end_time,
                            "local_date": today.isoformat(),
                            "value": 6902,
                            "unit": "steps",
                            "details": {"import_method": "dataPoints.rollUp"},
                        },
                        {
                            "observation_id": f"google-health-derived-walking_distance-{today.isoformat()}",
                            "provider": "google_health",
                            "source_device": "Old step estimate",
                            "metric_key": "walking_distance",
                            "observed_at": end_time,
                            "local_date": today.isoformat(),
                            "value": 12.07,
                            "unit": "mi",
                            "details": {"import_method": "step_count_estimate"},
                        },
                        {
                            "observation_id": f"google-health-active_load-{today.isoformat()}",
                            "provider": "google_health",
                            "source_device": "Old Google rollup",
                            "metric_key": "active_load",
                            "observed_at": end_time,
                            "local_date": today.isoformat(),
                            "value": 99,
                            "unit": "AZM",
                            "details": {"import_method": "dataPoints.rollUp"},
                        },
                        {
                            "observation_id": "google-health-exercise_session-run-1",
                            "provider": "google_health",
                            "source_device": "Old Google exercise import",
                            "metric_key": "exercise_session",
                            "observed_at": f"{today.isoformat()}T18:32:00-05:00",
                            "local_date": today.isoformat(),
                            "value": 1,
                            "value_text": "Running 32 min",
                            "unit": "",
                            "details": {
                                "google_health_exercise_name": (
                                    "users/me/dataTypes/exercise/dataPoints/run-1"
                                )
                            },
                        },
                    ],
                    provider_hint="google_health",
                )

                with patch.object(
                    store,
                    "_google_health_get",
                    side_effect=fake_google_get,
                ), patch.object(
                    store,
                    "_google_health_json_post",
                    side_effect=fake_google_json_post,
                ):
                    result = store.sync_provider("google_health")
                    duplicate = store.sync_provider("google_health")

                token_path = Path(os.environ["CODEX_HEALTH_TOKEN_FILE"])
                token_data = json.loads(token_path.read_text(encoding="utf-8"))

            self.assertTrue(result["ok"])
            self.assertIn("Google Health sync checked", result["message"])
            self.assertEqual(
                set(requested_types),
                {
                    "steps",
                    "distance",
                    "active-minutes",
                    "active-zone-minutes",
                    "active-energy-burned",
                    "total-calories",
                    "heart-rate",
                    "core-body-temperature",
                },
            )
            self.assertEqual(len(fit_requests), 2)
            self.assertEqual(set(listed_types), {"steps", "sleep", "exercise"})
            self.assertEqual(result["dashboard"]["required_complete"], 2)
            self.assertEqual(result["observations_seen"], 12)
            self.assertEqual(result["observations_inserted"], 12)
            self.assertEqual(duplicate["observations_seen"], 12)
            self.assertEqual(duplicate["observations_inserted"], 12)
            self.assertEqual(token_data["google_health"]["userid"], "google-user")
            self.assertEqual(token_data["google_health"]["email"], "user@example.test")
            first_observations = {
                item["metric_key"]: item
                for item in result["dashboard"]["recent_observations"]
            }
            observations = {
                item["metric_key"]: item
                for item in duplicate["dashboard"]["recent_observations"]
            }
            first_details = next(
                item["details"]
                for item in result["dashboard"]["sync_log"]
                if item["message"].startswith("Google Health sync checked")
            )
            google_sync_details = [
                item["details"]
                for item in duplicate["dashboard"]["sync_log"]
                if item["message"].startswith("Google Health sync checked")
            ]
            details = google_sync_details[0]
            self.assertEqual(details["step_diagnostics"]["method"], "fitness.dataset.aggregate")
            self.assertEqual(
                details["step_diagnostics"]["data_source_id"],
                "derived:com.google.step_count.delta:com.google.android.gms:estimated_steps",
            )
            self.assertEqual(first_details["steps_replaced"], 2)
            self.assertEqual(first_details["legacy_activity_rows_removed"], 2)
            self.assertEqual(first_details["metrics_replaced"]["exercise_session"], 1)
            self.assertEqual(
                sorted(item["steps_replaced"] for item in google_sync_details),
                [1, 2],
            )
            self.assertEqual(
                sorted(item["legacy_activity_rows_removed"] for item in google_sync_details),
                [0, 2],
            )
            self.assertEqual(details["step_diagnostics"]["total_steps"], 9194)
            self.assertEqual(details["step_diagnostics"]["days"][0]["steps"], 9194)
            self.assertEqual(
                details["step_diagnostics"]["google_health_rollup"]["total_steps"],
                9194,
            )
            self.assertEqual(
                details["step_diagnostics"]["raw_data_points"]["total_steps"],
                9194,
            )
            self.assertEqual(
                details["step_diagnostics"]["raw_data_points"]["days"][0]["intervals"],
                2,
            )
            self.assertEqual(details["step_diagnostics"]["rollup_vs_raw_days"][0]["delta"], 0)
            self.assertIn(
                "Pixel Watch",
                details["step_diagnostics"]["raw_data_points"]["days"][0]["data_sources"][0],
            )
            self.assertEqual(observations["steps"]["value"], 9194)
            trend_keys = {
                item["metric_key"]: item
                for item in result["dashboard"]["trends"]
            }
            self.assertEqual(trend_keys["steps"]["latest"]["value"], 9194)
            self.assertEqual(trend_keys["active_zone_minutes"]["latest"]["value"], 36)
            self.assertEqual(
                duplicate["dashboard"]["active_zone_minutes_summary"]["this_week_total"],
                36,
            )
            self.assertEqual(first_observations["walking_distance"]["value"], 1)
            self.assertEqual(first_observations["active_energy"]["value"], 100)
            self.assertEqual(first_observations["total_calories"]["value"], 390)
            self.assertAlmostEqual(observations["walking_distance"]["value"], 5.68)
            self.assertEqual(observations["active_minutes"]["value"], 45)
            self.assertEqual(observations["active_zone_minutes"]["value"], 36)
            self.assertEqual(observations["active_energy"]["value"], 555)
            self.assertEqual(observations["total_calories"]["value"], 2728)
            self.assertEqual(observations["run_session"]["display_value"], "Treadmill Run 4.1 min")
            self.assertEqual(
                observations["run_session"]["details"]["workout_summary"],
                {
                    "active_duration_minutes": 4.1,
                    "active_zone_minutes": 7.0,
                    "average_heart_rate_bpm": 142.0,
                    "average_pace_minutes_per_mile": 8.57,
                    "average_speed_mph": 7.0,
                    "calories_kcal": 42.0,
                    "distance_miles": 0.47,
                    "steps": 650.0,
                },
            )
            self.assertEqual(duplicate["dashboard"]["recent_workouts"][0]["metric_key"], "run_session")
            self.assertEqual(len(duplicate["dashboard"]["recent_workouts"]), 1)
            self.assertNotIn("active_load", observations)
            self.assertEqual(observations["sleep_duration"]["value"], 7)
            self.assertEqual(observations["sleep_score"]["value"], 88)
            self.assertEqual(observations["heart_rate"]["value"], 71.2)
            self.assertEqual(observations["body_temperature"]["value"], 36.7)

    def test_google_health_sleep_stages_use_distinct_stable_ids(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            observations = store._google_health_sleep_stage_observations(
                {
                    "summary": {
                        "stagesSummary": [
                            {"type": "LIGHT", "minutes": "210"},
                            {"type": "DEEP", "minutes": "75"},
                            {"type": "REM", "minutes": "95"},
                            {"type": "AWAKE", "minutes": "20"},
                        ]
                    }
                },
                {"import_method": "dataPoints.list"},
                "sleep-1",
                "2026-07-21T07:00:00-05:00",
                "2026-07-21",
            )

            self.assertEqual(len(observations), 4)
            self.assertEqual(len({item["observation_id"] for item in observations}), 4)
            self.assertEqual(
                {item["observation_id"] for item in observations},
                {
                    "google-health-sleep_light_duration-sleep-1",
                    "google-health-sleep_deep_duration-sleep-1",
                    "google-health-sleep_rem_duration-sleep-1",
                    "google-health-sleep_awake_duration-sleep-1",
                },
            )

    def test_withings_sync_imports_measures_sleep_and_activity(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = self.make_store(temp_dir)
            store._save_provider_token(
                "withings",
                {
                    "userid": "user-789",
                    "access_token": "access-token",
                    "refresh_token": "refresh-token",
                    "scope": "user.info,user.metrics,user.activity",
                    "expires_in": 10800,
                    "token_type": "Bearer",
                },
            )
            today = date.today()
            previous_day = date.fromordinal(today.toordinal() - 1)
            measure_time = int(datetime(today.year, today.month, today.day, 7, 15).timestamp())
            sleep_start = int(
                datetime(previous_day.year, previous_day.month, previous_day.day, 23, 0).timestamp()
            )
            sleep_end = int(datetime(today.year, today.month, today.day, 6, 45).timestamp())

            def fake_withings_post(path, params, access_token=""):
                self.assertEqual(access_token, "access-token")
                if path == "/measure":
                    self.assertEqual(params["action"], "getmeas")
                    return {
                        "measuregrps": [
                            {
                                "grpid": 101,
                                "date": measure_time,
                                "deviceid": "scale-1",
                                "category": 1,
                                "measures": [
                                    {"type": 1, "value": 90000, "unit": -3},
                                    {"type": 6, "value": 223, "unit": -1},
                                ],
                            },
                            {
                                "grpid": 102,
                                "date": measure_time,
                                "deviceid": "bpm-1",
                                "category": 1,
                                "measures": [
                                    {"type": 10, "value": 120, "unit": 0},
                                    {"type": 9, "value": 80, "unit": 0},
                                ],
                            },
                        ]
                    }
                if path == "/v2/sleep":
                    self.assertEqual(params["action"], "getsummary")
                    return {
                        "series": [
                            {
                                "id": "sleep-1",
                                "date": today.isoformat(),
                                "startdate": sleep_start,
                                "enddate": sleep_end,
                                "data": {
                                    "lightsleepduration": 7200,
                                    "deepsleepduration": 5400,
                                    "remsleepduration": 3600,
                                    "sleep_score": 82,
                                },
                            }
                        ]
                    }
                if path == "/v2/measure":
                    self.assertEqual(params["action"], "getactivity")
                    return {
                        "activities": [
                            {
                                "date": today.isoformat(),
                                "steps": 1200,
                                "distance": 1609.344,
                                "active": 900,
                            }
                        ]
                    }
                raise AssertionError(f"Unexpected Withings path: {path}")

            with patch.object(store, "_withings_post", side_effect=fake_withings_post):
                result = store.sync_provider("withings")
                duplicate = store.sync_provider("withings")

            self.assertTrue(result["ok"])
            self.assertEqual(result["dashboard"]["required_complete"], 4)
            self.assertEqual(result["dashboard"]["observations_today"], 12)
            self.assertEqual(result["dashboard"]["metrics_today"], 12)
            self.assertEqual(result["dashboard"]["trend_days"], 365)
            self.assertTrue(result["dashboard"]["recent_day_status"][-1]["has_data"])
            trend_keys = {
                item["metric_key"]: item
                for item in result["dashboard"]["trends"]
            }
            self.assertIn("weight", trend_keys)
            self.assertIn("sleep_duration", trend_keys)
            self.assertIn("sleep_deep_duration", trend_keys)
            self.assertIn("sleep_rem_duration", trend_keys)
            self.assertEqual(result["observations_seen"], 12)
            self.assertEqual(result["observations_inserted"], 12)
            self.assertEqual(duplicate["observations_seen"], 12)
            self.assertEqual(duplicate["observations_inserted"], 0)
            observations = {
                item["metric_key"]: item
                for item in result["dashboard"]["recent_observations"]
            }
            self.assertEqual(observations["weight"]["unit"], "lb")
            self.assertAlmostEqual(observations["weight"]["value"], 198.42, places=2)
            self.assertEqual(observations["blood_pressure_systolic"]["value"], 120)
            self.assertEqual(observations["walking_distance"]["value"], 1)
            self.assertEqual(observations["active_minutes"]["value"], 15)
            self.assertEqual(observations["sleep_light_duration"]["value"], 2)
            self.assertEqual(observations["sleep_deep_duration"]["value"], 1.5)
            self.assertEqual(observations["sleep_rem_duration"]["value"], 1)


if __name__ == "__main__":
    unittest.main()
