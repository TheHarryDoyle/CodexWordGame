import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from avalon_dashboard import AvalonDashboardStore


class AvalonDashboardStoreTests(unittest.TestCase):
    def test_discovery_finds_github_clone_sibling_folder(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            downloads = Path(temp_dir) / "Downloads"
            avalon = downloads / "CodexAvalonScheduler"
            live = downloads / "avalon_q_scheduler_live"
            package = avalon / "avalon_q_scheduler"
            package.mkdir(parents=True)
            (package / "main.py").write_text("", encoding="utf-8")
            live_package = live / "avalon_q_scheduler"
            live_package.mkdir(parents=True)
            (live_package / "main.py").write_text("", encoding="utf-8")

            discovered = AvalonDashboardStore._discover_project_dirs([downloads])

            self.assertIn(avalon, discovered)
            self.assertIn(live, discovered)

    def test_f2pool_summary_uses_recent_valid_rate_when_latest_poll_is_too_close(self):
        store = AvalonDashboardStore()
        records = [
            {
                "captured_at": "2026-07-03T19:12:00-05:00",
                "miner_mode": "super",
                "snapshot": {
                    "captured_at": "2026-07-03T19:12:00-05:00",
                    "currency": "bitcoin",
                    "mining_user": "example-miner",
                    "hashrate_th_s": 75,
                    "value_today": 0.000030,
                },
                "rate": {
                    "btc_per_hour": 0.000001,
                    "btc_per_th_hour": 0.00000002,
                    "sample_usable_for_baseline": True,
                    "sample_source": "live_f2pool_poll",
                },
                "baseline": {
                    "mode": "super",
                    "sample_count": 30,
                    "btc_per_th_hour_median": 0.00000002,
                },
                "shadow_decision": {
                    "signal": "normal",
                    "profitability_ratio": 1.0,
                    "reason": "current rate is normal",
                },
            },
            {
                "captured_at": "2026-07-03T19:18:00-05:00",
                "miner_mode": "super",
                "snapshot": {
                    "captured_at": "2026-07-03T19:18:00-05:00",
                    "currency": "bitcoin",
                    "mining_user": "example-miner",
                    "hashrate_th_s": 73.4,
                    "value_today": 0.00000032,
                    "pool_hashrate_th_s": 118_800_000,
                    "network_hashrate_th_s": 941_970_000,
                    "current_difficulty": 133_870_000_000_000,
                    "next_difficulty": 132_050_000_000_000,
                    "difficulty_change_percent": -1.4,
                    "difficulty_adjustment_at": "2026-07-11T01:59:00-05:00",
                },
                "rate": {
                    "btc_per_hour": None,
                    "btc_per_th_hour": None,
                    "sample_usable_for_baseline": False,
                    "sample_rejection_reason": "previous snapshot is too close",
                },
                "baseline": {
                    "mode": "super",
                    "sample_count": 31,
                    "btc_per_th_hour_median": 0.00000002,
                },
                "shadow_decision": {
                    "signal": "collecting_rate",
                    "profitability_ratio": None,
                    "reason": "previous snapshot is too close",
                },
            },
        ]

        payload = store._f2pool_summary(
            records,
            {"records_loaded": 2, "records_total": 2},
            {},
            {
                "baseline_min_samples_per_mode": 24,
                "shadow_enter_super_ratio": 2.0,
                "shadow_hold_super_ratio": 1.4,
                "shadow_exit_super_ratio": 1.3,
            },
        )

        summary = payload["summary"]
        self.assertEqual(summary["hashrate_th_s"], 73.4)
        self.assertEqual(summary["estimated_today_sats"], 32)
        self.assertEqual(summary["pool_hashrate_th_s"], 118_800_000)
        self.assertEqual(summary["sats_per_hour"], 100)
        self.assertEqual(summary["sats_per_th_day"], 48)
        self.assertEqual(summary["rate_source"], "recent_valid_same_mode")
        self.assertEqual(summary["rate_captured_at"], "2026-07-03T19:12:00-05:00")
        self.assertEqual(summary["latest_rate_rejection_reason"], "previous snapshot is too close")
        self.assertEqual(summary["shadow_signal"], "normal")
        self.assertEqual(summary["profitability_ratio"], 1)
        self.assertEqual(payload["baseline_audit"]["current_sats_per_th_day"], 48)
        self.assertEqual(payload["baseline_audit"]["rate_source"], "recent_valid_same_mode")
        self.assertEqual(payload["baseline_audit"]["status"], "below_return_eco_trigger")

    def test_dashboard_reads_scheduler_files_and_strips_raw_provider_payloads(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            project = Path(temp_dir)
            package = project / "avalon_q_scheduler"
            package.mkdir()
            (package / "main.py").write_text("", encoding="utf-8")
            (project / "config.yaml").write_text(
                "\n".join(
                    [
                        "timezone: America/Chicago",
                        "automation:",
                        "  dry_run: true",
                        "  enable_powerwall_policy: true",
                        "nest:",
                        "  enabled: true",
                        "  readings_log_path: outputs/nest_readings.jsonl",
                        "f2pool:",
                        "  enabled: true",
                        "  snapshots_log_path: outputs/f2pool_profitability.jsonl",
                        "  historical_settlement_csv_path: data/settlements.csv",
                    ]
                ),
                encoding="utf-8",
            )
            (project / "state.json").write_text(
                json.dumps(
                    {
                        "current_known_mode": "eco",
                        "last_reason": "peak solar forecast not strong enough",
                        "last_api_response": "DRY RUN: would send raw TCP command: ascset|0,workmode,set,0",
                        "energy_policy_snapshot": {
                            "captured_at": "2026-06-29T18:00:00-05:00",
                            "month_start": "2026-06-01",
                            "imported_kwh": 100,
                            "exported_kwh": 150,
                            "net_exported_kwh": 50,
                        },
                    }
                ),
                encoding="utf-8",
            )
            outputs = project / "outputs"
            outputs.mkdir()
            today_start = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
            (outputs / "f2pool_profitability.jsonl").write_text(
                "\n".join(
                    json.dumps(record)
                    for record in [
                        {
                            "captured_at": "2026-06-29T18:08:57-05:00",
                            "miner_mode": "super",
                            "mode_source": "state.current_known_mode",
                            "snapshot": {
                                "hashrate_th_s": 82.0,
                                "value_today": 0.00004,
                                "balance": 0.004,
                                "raw": {
                                    "paid_date": "2026-06-28",
                                    "value_last_day": 0.000024,
                                },
                            },
                            "rate": {
                                "btc_per_hour": 0.000002,
                                "btc_per_th_hour": 0.00000004,
                                "sample_usable_for_baseline": True,
                                "sample_source": "live_f2pool_poll",
                            },
                            "baseline": {
                                "mode": "super",
                                "sample_count": 12,
                                "btc_per_th_hour_median": 0.00000004,
                            },
                            "shadow_decision": {"signal": "watching_super"},
                        },
                        {
                            "captured_at": "2026-06-29T18:18:57-05:00",
                            "miner_mode": "eco",
                            "mode_source": "state.current_known_mode",
                            "snapshot": {
                                "hashrate_th_s": 55.5,
                                "hashes_last_hour": 990,
                                "hashes_last_day": 9990,
                                "stale_hashes_rejected_last_hour": 10,
                                "stale_hashes_rejected_last_day": 10,
                                "value_today": 0.000025,
                                "balance": 0.004,
                                "raw": {
                                    "paid": 0.01,
                                    "paid_date": "2026-06-29",
                                    "today_paid": 0.00002,
                                    "value_last_day": 0.000027,
                                    "pool_hashrate": 9.5e18,
                                    "network_hashrate": 6.2e20,
                                    "difficulty": 83_000_000_000_000,
                                    "next_difficulty": 84_200_000_000_000,
                                    "difficulty_change_percent": 1.45,
                                    "next_difficulty_time": "2026-06-30T12:00:00Z",
                                    "network_context_source": "mempool_space",
                                    "payout_history": ["not safe for dashboard"],
                                },
                            },
                            "rate": {
                                "btc_per_hour": 0.000001,
                                "btc_per_th_hour": 0.00000002,
                                "sample_usable_for_baseline": True,
                                "sample_source": "live_f2pool_poll",
                            },
                            "baseline": {
                                "mode": "eco",
                                "sample_count": 24,
                                "btc_per_th_hour_median": 0.00000002,
                            },
                            "shadow_decision": {
                                "signal": "normal",
                                "profitability_ratio": 1.0,
                                "reason": "current rate is normal",
                            },
                        },
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (outputs / "nest_readings.jsonl").write_text(
                "\n".join(
                    json.dumps(
                        {
                            "captured_at": (today_start + timedelta(minutes=offset)).isoformat(),
                            "custom_name": "Hallway Thermostat",
                            "room": "Hallway",
                            "device_id": "secret-device-id",
                            "hvac_status": status,
                            "thermostat_mode": "HEATCOOL",
                            "ambient_temp_f": 74.5 + offset,
                            "ambient_humidity_pct": 55,
                            "connectivity_status": "ONLINE",
                            "raw": {"device": "large provider blob"},
                        }
                    )
                    for offset, status in enumerate(["COOLING", "HEATING", "OFF"])
                )
                + "\n",
                encoding="utf-8",
            )
            (outputs / "nest_energy_dashboard_monthly_backfill.csv").write_text(
                "month,total_runtime_minutes,heat_minutes,cool_minutes,daily_average_minutes,comparison_text,leaves_earned,source,source_confidence,notes\n"
                "2026-06,780,0,780,26,13 hours this month,3,screenshot,manual,from Nest monthly view\n",
                encoding="utf-8",
            )
            data_dir = project / "data"
            data_dir.mkdir()
            (data_dir / "settlements.csv").write_text(
                "Time of Settlement,Avg. Hashrate Per Day,Amount (Total),Unit\n"
                "2026-06-28 00:00,55,0.00002,TH/s\n"
                "2025-07-12 07:00,45,0.00001,TH/s\n",
                encoding="utf-8",
            )

            payload = AvalonDashboardStore(project).dashboard_payload()

            self.assertTrue(payload["ok"])
            self.assertEqual(payload["scheduler"]["effective_mode"], "eco")
            self.assertEqual(payload["scheduler"]["last_response_summary"], "Dry run: would set Eco")
            self.assertEqual(payload["scheduler"]["last_raw_command"], "ascset|0,workmode,set,0")
            self.assertEqual(payload["f2pool"]["summary"]["hashrate_th_s"], 55.5)
            self.assertEqual(payload["f2pool"]["summary"]["estimated_today_sats"], 2500)
            self.assertEqual(payload["f2pool"]["summary"]["pool_day_projected_sats"], 2568)
            self.assertEqual(payload["f2pool"]["summary"]["pool_day_hours_remaining"], 0.684)
            self.assertEqual(payload["f2pool"]["summary"]["pool_day_reset_at"], "2026-06-29T19:00:00-05:00")
            self.assertEqual(payload["f2pool"]["summary"]["pool_day_reset_utc_hour"], 0)
            self.assertEqual(payload["f2pool"]["summary"]["total_paid_sats"], 1_000_000)
            self.assertEqual(payload["f2pool"]["summary"]["value_last_day_sats"], 2700)
            self.assertEqual(payload["f2pool"]["summary"]["yesterday_sats"], 2000)
            self.assertEqual(payload["f2pool"]["summary"]["yesterday_source"], "settlement_csv")
            self.assertEqual(payload["f2pool"]["summary"]["sats_per_th_day"], 48)
            self.assertEqual(payload["f2pool"]["summary"]["stale_rejected_last_hour_percent"], 1.0)
            self.assertEqual(payload["f2pool"]["summary"]["pool_hashrate_th_s"], 9_500_000)
            self.assertEqual(payload["f2pool"]["summary"]["network_hashrate_th_s"], 620_000_000)
            self.assertEqual(payload["f2pool"]["summary"]["current_difficulty"], 83_000_000_000_000)
            self.assertEqual(payload["f2pool"]["summary"]["next_difficulty"], 84_200_000_000_000)
            self.assertEqual(payload["f2pool"]["summary"]["difficulty_change_percent"], 1.45)
            self.assertEqual(payload["f2pool"]["summary"]["network_context_source"], "mempool_space")
            self.assertEqual(payload["f2pool"]["summary"]["network_context_label"], "mempool.space public estimate")
            self.assertFalse(payload["f2pool"]["summary"]["network_context_is_f2pool"])
            self.assertEqual(
                payload["f2pool"]["summary"]["difficulty_adjustment_at"],
                "2026-06-30T12:00:00Z",
            )
            self.assertEqual(payload["f2pool"]["baselines"]["eco"]["sats_per_th_day"], 48)
            self.assertEqual(payload["f2pool"]["baselines"]["eco"]["sample_count"], 24)
            self.assertEqual(payload["f2pool"]["baselines"]["eco"]["accepted_sample_count"], 1)
            self.assertEqual(
                payload["f2pool"]["baselines"]["eco"]["latest_accepted_at"],
                "2026-06-29T18:18:57-05:00",
            )
            self.assertEqual(payload["f2pool"]["baselines"]["eco"]["latest_accepted_sats_per_th_day"], 48)
            self.assertEqual(
                payload["f2pool"]["baselines"]["eco"]["latest_accepted_sample_source"],
                "live_f2pool_poll",
            )
            self.assertEqual(payload["f2pool"]["baselines"]["super"]["sats_per_th_day"], 96)
            self.assertEqual(payload["f2pool"]["baselines"]["super"]["accepted_sample_count"], 1)
            self.assertEqual(
                payload["f2pool"]["baselines"]["super"]["latest_accepted_at"],
                "2026-06-29T18:08:57-05:00",
            )
            self.assertEqual(payload["f2pool"]["baseline_audit"]["trigger_sats_per_th_day"], 96)
            self.assertEqual(payload["f2pool"]["baseline_audit"]["gap_sats_per_th_day"], -48)
            self.assertEqual(payload["f2pool"]["baseline_audit"]["status"], "below_enter_super_trigger")
            self.assertEqual(payload["f2pool"]["mode_changes"][0]["from_mode"], "super")
            self.assertEqual(payload["f2pool"]["mode_changes"][0]["to_mode"], "eco")
            self.assertEqual(len(payload["f2pool"]["pool_day_payouts"]), 1)
            self.assertEqual(payload["f2pool"]["pool_day_payouts"][0]["pool_day"], "2026-06-28")
            self.assertEqual(payload["f2pool"]["pool_day_payouts"][0]["payout_sats"], 2000)
            self.assertEqual(payload["f2pool"]["pool_day_payouts"][0]["source"], "settlement_csv")
            self.assertEqual(payload["f2pool"]["settlements"]["rows"], 2)
            self.assertEqual(payload["f2pool"]["settlements"]["latest"]["settlement_time"], "2026-06-28 00:00")
            self.assertEqual(payload["f2pool"]["settlements"]["file_last"]["settlement_time"], "2025-07-12 07:00")
            self.assertEqual(payload["nest"]["summary"]["hvac_status"], "OFF")
            self.assertEqual(payload["nest"]["summary"]["today_readings"], 3)
            self.assertEqual(payload["nest"]["summary"]["today_cooling_minutes"], 1)
            self.assertEqual(payload["nest"]["summary"]["today_heating_minutes"], 1)
            self.assertEqual(payload["nest"]["summary"]["cooling_percent_recent"], 50)
            self.assertEqual(payload["nest"]["monthly_runtime"]["latest"]["total_runtime_minutes"], 780)
            self.assertEqual(payload["tesla"]["monthly_energy"]["net_exported_kwh"], 50)

            encoded = json.dumps(payload)
            self.assertNotIn("payout_history", encoded)
            self.assertNotIn("secret-device-id", encoded)
            self.assertNotIn("large provider blob", encoded)

    def test_f2pool_network_status_fields_are_preferred_over_public_estimates(self):
        store = AvalonDashboardStore()
        records = [
            {
                "captured_at": "2026-07-03T19:25:00-05:00",
                "miner_mode": "super",
                "snapshot": {
                    "hashrate_th_s": 95.4,
                    "pool_hashrate": 107.33e18,
                    "network_hashrate": 941.97e18,
                    "difficulty": 133.87e12,
                    "next_difficulty": 131.91e12,
                    "difficulty_change_percent": -1.5,
                    "network_context_source": "mempool_space",
                    "raw": {
                        "f2pool_pool_hashrate": 128.19e18,
                        "f2pool_network_status_hashrate": 949.83e18,
                        "f2pool_network_status_difficulty": 133.87e12,
                        "f2pool_network_status_next_difficulty": 132.09e12,
                        "f2pool_network_status_difficulty_change_percent": -1.33,
                        "network_context_source": "f2pool_network_status",
                    },
                },
                "rate": {
                    "btc_per_hour": 0.0000024,
                    "btc_per_th_hour": 0.000000025,
                    "sample_usable_for_baseline": True,
                },
                "baseline": {
                    "mode": "super",
                    "sample_count": 30,
                    "btc_per_th_hour_median": 0.00000002,
                },
            }
        ]

        summary = store._f2pool_summary(records, {"records_loaded": 1, "records_total": 1}, {}, {})["summary"]

        self.assertEqual(round(summary["pool_hashrate_th_s"]), 128_190_000)
        self.assertEqual(round(summary["network_hashrate_th_s"]), 949_830_000)
        self.assertEqual(summary["next_difficulty"], 132.09e12)
        self.assertEqual(summary["difficulty_change_percent"], -1.33)
        self.assertEqual(summary["network_context_source"], "f2pool")
        self.assertEqual(summary["network_context_label"], "F2Pool Network Status")
        self.assertTrue(summary["network_context_is_f2pool"])

    def test_f2pool_network_status_display_units_are_normalized(self):
        store = AvalonDashboardStore()
        records = [
            {
                "captured_at": "2026-07-03T20:22:00-05:00",
                "miner_mode": "super",
                "snapshot": {
                    "hashrate_th_s": 95.4,
                    "pool_hashrate": 107.61e18,
                    "network_hashrate": 939.42e18,
                    "difficulty": 133.87e12,
                    "next_difficulty": 131.6e12,
                    "difficulty_change_percent": -1.6,
                    "network_context_source": "mempool_space",
                    "raw": {
                        "f2pool_network_status_pool_hashrate": "128.08 EH/s",
                        "f2pool_network_status_hashrate": "943.95 EH/s",
                        "f2pool_network_status_difficulty": "133.87 T",
                        "f2pool_network_status_next_difficulty": "131.84 T",
                        "f2pool_network_status_difficulty_change_percent": "-1.51%",
                        "network_context_source": "f2pool_network_status",
                    },
                },
            }
        ]

        summary = store._f2pool_summary(records, {"records_loaded": 1, "records_total": 1}, {}, {})["summary"]

        self.assertEqual(round(summary["pool_hashrate_th_s"]), 128_080_000)
        self.assertEqual(round(summary["network_hashrate_th_s"]), 943_950_000)
        self.assertEqual(summary["current_difficulty"], 133.87e12)
        self.assertEqual(summary["next_difficulty"], 131.84e12)
        self.assertEqual(summary["difficulty_change_percent"], -1.51)
        self.assertEqual(summary["network_context_source"], "f2pool")
        self.assertEqual(summary["network_context_label"], "F2Pool Network Status")
        self.assertTrue(summary["network_context_is_f2pool"])

    def test_mempool_pool_hashrate_can_supplement_f2pool_network_status(self):
        store = AvalonDashboardStore()
        records = [
            {
                "captured_at": "2026-07-03T20:25:00-05:00",
                "miner_mode": "super",
                "snapshot": {
                    "hashrate_th_s": 95.4,
                    "pool_hashrate_h_s": 140.08e18,
                    "network_context_source": "f2pool_network_status",
                    "raw": {
                        "pool_hashrate_source": "mempool_space",
                        "pool_hashrate_label": "mempool.space public estimate",
                        "f2pool_network_status_hashrate": "943.95 EH/s",
                        "f2pool_network_status_difficulty": "133.87 T",
                        "f2pool_network_status_next_difficulty": "131.84 T",
                        "f2pool_network_status_difficulty_change_percent": "-1.51%",
                    },
                },
            }
        ]

        summary = store._f2pool_summary(records, {"records_loaded": 1, "records_total": 1}, {}, {})["summary"]

        self.assertEqual(round(summary["pool_hashrate_th_s"]), 140_080_000)
        self.assertEqual(summary["pool_hashrate_source"], "mempool_space")
        self.assertEqual(summary["pool_hashrate_label"], "mempool.space public estimate")
        self.assertFalse(summary["pool_hashrate_is_f2pool"])
        self.assertEqual(round(summary["network_hashrate_th_s"]), 943_950_000)
        self.assertEqual(summary["network_context_source"], "f2pool")
        self.assertTrue(summary["network_context_is_f2pool"])

    def test_pool_day_payouts_ignore_value_today_estimate_buckets(self):
        store = AvalonDashboardStore()
        records = [
            {
                "captured_at": "2026-06-25T18:00:00-05:00",
                "snapshot": {"value_today": 0.00002, "balance": 0.004},
            },
            {
                "captured_at": "2026-06-25T18:50:00-05:00",
                "snapshot": {"value_today": 0.000024, "balance": 0.0041},
            },
            {
                "captured_at": "2026-06-26T18:55:00-05:00",
                "snapshot": {"value_today": 0.000033, "balance": 0.0042},
            },
        ]
        normalized = [store._normalize_f2pool_record(record) for record in records]

        payouts = store._f2pool_pool_day_payouts(normalized, limit=8, reset_utc_hour=0)

        self.assertEqual(payouts, [])

    def test_pool_day_payouts_ignore_undated_last_day_values(self):
        store = AvalonDashboardStore()
        records = [
            {
                "captured_at": "2026-07-03T19:31:00-05:00",
                "miner_mode": "super",
                "snapshot": {
                    "value_today": 0.00000102,
                    "value_last_day": 0.00003069,
                    "balance": 0.00479813,
                },
                "rate": {
                    "btc_per_hour": 0.0000018,
                    "btc_per_th_hour": 0.000000017,
                    "sample_usable_for_baseline": True,
                },
                "baseline": {
                    "mode": "super",
                    "sample_count": 30,
                    "btc_per_th_hour_median": 0.00000002,
                },
            }
        ]
        normalized = [store._normalize_f2pool_record(record) for record in records]

        payouts = store._f2pool_pool_day_payouts(normalized, limit=8, reset_utc_hour=0)
        summary = store._f2pool_summary(records, {"records_loaded": 1, "records_total": 1}, {}, {})["summary"]

        self.assertEqual(payouts, [])
        self.assertEqual(summary["value_last_day_sats"], 3069)
        self.assertIsNone(summary["yesterday_sats"])
        self.assertIsNone(summary["yesterday_source"])

    def test_pool_day_payouts_ignore_dated_snapshot_summary_values(self):
        store = AvalonDashboardStore()
        records = [
            {
                "captured_at": "2026-07-03T19:50:00-05:00",
                "miner_mode": "super",
                "snapshot": {
                    "value_today": 0.00000142,
                    "balance": 0.00479813,
                    "raw": {
                        "paid_date": "2026-07-03",
                        "value_last_day": 0.00003075,
                    },
                },
                "rate": {
                    "btc_per_hour": 0.00000174,
                    "btc_per_th_hour": 0.000000018,
                    "sample_usable_for_baseline": True,
                },
                "baseline": {
                    "mode": "super",
                    "sample_count": 30,
                    "btc_per_th_hour_median": 0.00000002,
                },
            }
        ]
        normalized = [store._normalize_f2pool_record(record) for record in records]

        payouts = store._f2pool_pool_day_payouts(normalized, limit=8, reset_utc_hour=0)
        summary = store._f2pool_summary(records, {"records_loaded": 1, "records_total": 1}, {}, {})["summary"]

        self.assertEqual(payouts, [])
        self.assertEqual(summary["value_last_day_sats"], 3075)
        self.assertIsNone(summary["yesterday_sats"])
        self.assertIsNone(summary["yesterday_source"])

    def test_pool_day_payouts_use_current_settlement_csv_rows(self):
        store = AvalonDashboardStore()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            csv_path = Path(temp_dir) / "settlements.csv"
            csv_path.write_text(
                "Time of Settlement,Avg. Hashrate Per Day,Amount (Total),Unit\n"
                "2026-07-02 19:00,67.66 TH/s,0.00002362,BTC\n"
                "2026-07-01 19:00,49.54 TH/s,0.00002282 BTC,BTC\n"
                "2026-06-30 19:00,48.87 TH/s,0.00003032,BTC\n",
                encoding="utf-8",
            )
            settlement = store._settlement_summary(csv_path)
            records = [
                store._normalize_f2pool_record(
                    {
                        "captured_at": "2026-07-03T19:26:00-05:00",
                        "snapshot": {"value_today": 0.00000072, "balance": 0.00479813},
                    }
                )
            ]

            payouts = store._f2pool_pool_day_payouts(
                records,
                limit=8,
                reset_utc_hour=0,
                settlement=settlement,
            )

        self.assertEqual([row["pool_day"] for row in payouts], ["2026-06-30", "2026-07-01", "2026-07-02"])
        self.assertEqual([row["payout_sats"] for row in payouts], [3032, 2282, 2362])
        self.assertTrue(all(row["source"] == "settlement_csv" for row in payouts))

    def test_pool_day_payouts_use_f2pool_rewards_export_columns(self):
        store = AvalonDashboardStore()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            csv_path = Path(temp_dir) / "f2pool_rewards.csv"
            csv_path.write_text(
                "Settlement Time,Avg. Hashrate Per Day,Amount,Difficulty,Description\n"
                "2026-07-02 19:00,67.66 TH/s,0.00002362 BTC,133.87T,With PPLNS\n"
                "2026-07-01 19:00,49.54 TH/s,0.00002282 BTC,133.87T,With PPLNS\n"
                "2026-06-30 19:00,48.87 TH/s,0.00003032 BTC,133.87T,With PPLNS\n"
                "2026-06-29 19:00,56.92 TH/s,0.00002919 BTC,133.87T,With PPLNS\n"
                "2026-06-28 19:00,58.55 TH/s,0.00002459 BTC,133.87T,With PPLNS\n",
                encoding="utf-8",
            )
            settlement = store._settlement_summary(csv_path)
            records = [
                store._normalize_f2pool_record(
                    {
                        "captured_at": "2026-07-03T19:50:00-05:00",
                        "snapshot": {
                            "value_today": 0.00000142,
                            "paid_date": "2026-07-03",
                            "value_last_day": 0.00003075,
                        },
                    }
                )
            ]

            payouts = store._f2pool_pool_day_payouts(
                records,
                limit=8,
                reset_utc_hour=0,
                settlement=settlement,
            )
            summary = store._f2pool_summary(
                records,
                {"records_loaded": 1, "records_total": 1},
                settlement,
                {},
            )["summary"]

        self.assertEqual(
            [row["pool_day"] for row in payouts],
            ["2026-06-28", "2026-06-29", "2026-06-30", "2026-07-01", "2026-07-02"],
        )
        self.assertEqual([row["payout_sats"] for row in payouts], [2459, 2919, 3032, 2282, 2362])
        self.assertEqual(payouts[-1]["difficulty"], "133.87T")
        self.assertEqual(payouts[-1]["description"], "With PPLNS")
        self.assertIsNone(summary["yesterday_sats"])
        self.assertIsNone(summary["yesterday_source"])

    def test_pool_day_payouts_ignore_stale_settlement_seed_rows(self):
        store = AvalonDashboardStore()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            csv_path = Path(temp_dir) / "settlements.csv"
            csv_path.write_text(
                "Time of Settlement,Avg. Hashrate Per Day,Amount (Total),Unit\n"
                "2026-06-21 07:00,45 TH/s,0.00003400,BTC\n",
                encoding="utf-8",
            )
            settlement = store._settlement_summary(csv_path)
            records = [
                store._normalize_f2pool_record(
                    {
                        "captured_at": "2026-07-03T19:26:00-05:00",
                        "snapshot": {"value_today": 0.00000072},
                    }
                )
            ]

            payouts = store._f2pool_pool_day_payouts(
                records,
                limit=8,
                reset_utc_hour=0,
                settlement=settlement,
            )

        self.assertEqual(payouts, [])


if __name__ == "__main__":
    unittest.main()
