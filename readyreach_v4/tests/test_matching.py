from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from readyreach import (
    HandoverHistory,
    Hospital,
    InboundCommitment,
    InboundLedger,
    MatchRequest,
    PreAlertState,
    ResourceObservation,
    evaluate_match,
    load_config,
)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = load_config(ROOT / "configs/resources.yaml", ROOT / "configs/pathways.yaml")
NOW = datetime(2026, 12, 21, 1, 30, tzinfo=timezone.utc)


def obs(value, minutes_old=2, source_tier="TIER_2", source="HOSPITAL_PORTAL"):
    return ResourceObservation(
        value=value,
        source_tier=source_tier,
        source=source,
        observed_at=NOW - timedelta(minutes=minutes_old),
    )


def stroke_hospital(
    hospital_id,
    ct_value=1,
    ct_age=2,
    stroke_team=True,
    diversion=False,
    prep=10,
):
    return Hospital(
        hospital_id=hospital_id,
        display_name=hospital_id,
        static_capabilities={
            "emergency_resuscitation": True,
            "ct_24x7": True,
            "acute_stroke_service": True,
        },
        resource_observations={
            "ct_scanner": obs(ct_value, ct_age),
            "stroke_team_available": obs(stroke_team, 2),
            "diversion_active": obs(diversion, 2),
        },
        prep_minutes_by_pathway={"STROKE": prep},
    )


def stroke_request(etas, inter=None, **kwargs):
    return MatchRequest(
        incident_id=kwargs.get("incident_id", "RR-001"),
        pathway_id="STROKE",
        now=NOW,
        eta_from_origin_minutes=etas,
        inter_hospital_eta_minutes=inter or {},
        intake_flags=kwargs.get("intake_flags", {}),
        excluded_hospital_ids=kwargs.get("excluded_hospital_ids", ()),
        pre_alerts=kwargs.get("pre_alerts", {}),
        histories=kwargs.get("histories", {}),
    )


def cardiac_hospital(hospital_id, icu_beds=2, icu_age=2):
    return Hospital(
        hospital_id=hospital_id,
        display_name=hospital_id,
        static_capabilities={
            "emergency_resuscitation": True,
            "advanced_resuscitation_capability": True,
            "critical_care": True,
        },
        resource_observations={
            "resuscitation_team_available": obs(True, 2),
            "icu_beds": obs(icu_beds, icu_age),
            "ventilators": obs(2, 2),
            "diversion_active": obs(False, 2),
        },
    )


class MatchingEngineTests(unittest.TestCase):
    def test_stale_essential_resource_guardrail_flips_h1_to_h2(self):
        # H1 is 10 minutes faster by road, but its essential CT report is stale.
        h1 = stroke_hospital("H1", ct_value=1, ct_age=55)
        h2 = stroke_hospital("H2", ct_value=1, ct_age=2)
        h3 = stroke_hospital("H3", ct_value=1, ct_age=2)
        request = stroke_request(
            {"H1": 7, "H2": 17, "H3": 23},
            {
                ("H1", "H2"): 8,
                ("H1", "H3"): 13,
                ("H2", "H1"): 8,
                ("H2", "H3"): 6,
                ("H3", "H2"): 6,
            },
        )
        result = evaluate_match([h1, h2, h3], request, CONFIG)
        self.assertEqual(result.plan_a.hospital_id, "H2")
        self.assertEqual(result.plan_b.hospital_id, "H3")
        self.assertEqual(result.plan_c.hospital_id, "H1")
        self.assertTrue(result.plan_c.plan_a_restricted)
        self.assertIn("stale/unknown", " ".join(result.warnings))

    def test_fresh_ct_unavailable_hard_excludes_h1(self):
        h1 = stroke_hospital("H1", ct_value=0, ct_age=2)
        h2 = stroke_hospital("H2", ct_value=1, ct_age=2)
        result = evaluate_match(
            [h1, h2], stroke_request({"H1": 7, "H2": 17}), CONFIG
        )
        self.assertEqual(result.plan_a.hospital_id, "H2")
        self.assertIn("H1", result.excluded)
        self.assertIn("ct_scanner", " ".join(result.excluded["H1"]))

    def test_no_response_keeps_h1_unverified_not_available_and_selects_verified_h2(self):
        # A stale report and no new response must not be promoted to available.
        h1 = stroke_hospital("H1", ct_value=1, ct_age=55)
        h2 = stroke_hospital("H2", ct_value=1, ct_age=2)
        result = evaluate_match(
            [h1, h2], stroke_request({"H1": 7, "H2": 17}), CONFIG
        )
        self.assertEqual(result.plan_a.hospital_id, "H2")
        h1_score = next(c for c in result.ranked_candidates if c.hospital_id == "H1")
        ct_status = next(s for s in h1_score.requirement_statuses if s.key == "ct_scanner")
        self.assertEqual(ct_status.state, "STALE")

    def test_stale_age_risk_is_smooth_near_ttl_boundary(self):
        definition = CONFIG.resources["ct_scanner"]
        from readyreach.risk import smooth_freshness_risk
        obs_29 = ResourceObservation(1, "TIER_2", "PORTAL", NOW - timedelta(minutes=29))
        obs_31 = ResourceObservation(1, "TIER_2", "PORTAL", NOW - timedelta(minutes=31))
        r29 = smooth_freshness_risk(obs_29, definition, NOW, CONFIG.scoring)
        r31 = smooth_freshness_risk(obs_31, definition, NOW, CONFIG.scoring)
        self.assertLess(abs(r31 - r29), 0.01)

    def test_ct_is_serial_queue_not_subtracted_capacity(self):
        h1 = stroke_hospital("H1", ct_value=1, ct_age=2, prep=10)
        h2 = stroke_hospital("H2", ct_value=1, ct_age=2, prep=12)
        ledger = InboundLedger([
            InboundCommitment(
                event_id="EV-1",
                incident_id="RR-OTHER",
                hospital_id="H1",
                created_at=NOW - timedelta(minutes=1),
                status="ACCEPTED",
                serial_service_minutes={"ct_scanner": 20},
            )
        ])
        result = evaluate_match(
            [h1, h2], stroke_request({"H1": 7, "H2": 17}), CONFIG, ledger
        )
        h1_score = next(c for c in result.ranked_candidates if c.hospital_id == "H1")
        self.assertEqual(h1_score.serial_queue_minutes, 20)
        self.assertEqual(h1_score.prep_minutes, 30)
        ct_status = next(s for s in h1_score.requirement_statuses if s.key == "ct_scanner")
        self.assertEqual(ct_status.state, "VERIFIED")

    def test_newer_hospital_snapshot_prevents_double_counting_old_commitment(self):
        h1 = cardiac_hospital("H1", icu_beds=1, icu_age=1)
        commitment_time = NOW - timedelta(minutes=5)
        # ICU observation is newer than the commitment, so snapshot is assumed to include it.
        h1.resource_observations["icu_beds"] = ResourceObservation(
            1, "TIER_2", "PORTAL", NOW - timedelta(minutes=2)
        )
        ledger = InboundLedger([
            InboundCommitment(
                event_id="EV-OLD",
                incident_id="RR-OLD",
                hospital_id="H1",
                created_at=commitment_time,
                status="ACCEPTED",
                consumable_demands={"icu_beds": 1},
            )
        ])
        request = MatchRequest(
            incident_id="RR-NEW",
            pathway_id="CARDIAC_ARREST",
            now=NOW,
            eta_from_origin_minutes={"H1": 5},
            inter_hospital_eta_minutes={},
            intake_flags={"critical_care_required": True},
        )
        result = evaluate_match([h1], request, CONFIG, ledger)
        self.assertEqual(result.plan_a.hospital_id, "H1")

    def test_herding_ledger_excludes_last_icu_bed_for_second_ambulance(self):
        h1 = cardiac_hospital("H1", icu_beds=1, icu_age=2)
        h2 = cardiac_hospital("H2", icu_beds=2, icu_age=2)
        ledger = InboundLedger([
            InboundCommitment(
                event_id="EV-ACK-1",
                incident_id="RR-FIRST",
                hospital_id="H1",
                created_at=NOW - timedelta(minutes=1),
                status="ACKNOWLEDGED",
                consumable_demands={"icu_beds": 1},
            )
        ])
        request = MatchRequest(
            incident_id="RR-SECOND",
            pathway_id="CARDIAC_ARREST",
            now=NOW,
            eta_from_origin_minutes={"H1": 5, "H2": 8},
            inter_hospital_eta_minutes={("H1", "H2"): 4},
            intake_flags={"critical_care_required": True},
        )
        result = evaluate_match([h1, h2], request, CONFIG, ledger)
        self.assertEqual(result.plan_a.hospital_id, "H2")
        self.assertIn("H1", result.excluded)

    def test_preparing_state_reduces_remaining_prep_over_time(self):
        h1 = stroke_hospital("H1", prep=10)
        state = PreAlertState(
            status="PREPARING",
            preparation_started_at=NOW - timedelta(minutes=4),
            initial_remaining_minutes=10,
        )
        result = evaluate_match(
            [h1],
            stroke_request({"H1": 5}, pre_alerts={"H1": state}),
            CONFIG,
        )
        self.assertEqual(result.plan_a.prep_minutes, 6)

    def test_ready_state_sets_prep_to_zero(self):
        h1 = stroke_hospital("H1", prep=10)
        state = PreAlertState(status="READY")
        result = evaluate_match(
            [h1],
            stroke_request({"H1": 5}, pre_alerts={"H1": state}),
            CONFIG,
        )
        self.assertEqual(result.plan_a.prep_minutes, 0)

    def test_diverted_plan_a_promotes_previous_plan_b_and_rebuilds_plan_c(self):
        h1 = stroke_hospital("H1", ct_value=1, ct_age=2)
        h2 = stroke_hospital("H2", ct_value=1, ct_age=2)
        h3 = stroke_hospital("H3", ct_value=1, ct_age=2)
        first = evaluate_match(
            [h1, h2, h3],
            stroke_request({"H1": 5, "H2": 8, "H3": 12}),
            CONFIG,
        )
        self.assertEqual(first.plan_a.hospital_id, "H1")
        self.assertEqual(first.plan_b.hospital_id, "H2")
        # Re-evaluate after H1 reports diversion. The old Plan B is promoted.
        h1.resource_observations["diversion_active"] = obs(True, 1)
        second = evaluate_match(
            [h1, h2, h3],
            stroke_request({"H1": 5, "H2": 8, "H3": 12}),
            CONFIG,
        )
        self.assertEqual(second.plan_a.hospital_id, "H2")
        self.assertEqual(second.plan_b.hospital_id, "H3")
        self.assertIn("H1", second.excluded)

    def test_beta_binomial_history_is_used_after_minimum_sample(self):
        h1 = stroke_hospital("H1", ct_age=2)
        h2 = stroke_hospital("H2", ct_age=2)
        histories = {
            ("H1", "STROKE"): HandoverHistory("H1", "STROKE", 2, 18),
            ("H2", "STROKE"): HandoverHistory("H2", "STROKE", 18, 2),
        }
        result = evaluate_match(
            [h1, h2],
            stroke_request(
                {"H1": 5, "H2": 5},
                inter={("H1", "H2"): 4, ("H2", "H1"): 4},
                histories=histories,
            ),
            CONFIG,
        )
        self.assertGreater(
            next(c for c in result.ranked_candidates if c.hospital_id == "H1").readiness_risk,
            next(c for c in result.ranked_candidates if c.hospital_id == "H2").readiness_risk,
        )

    def test_unknown_or_typoed_live_resource_fails_config_validation(self):
        resources_doc = yaml.safe_load((ROOT / "configs/resources.yaml").read_text())
        pathways_doc = yaml.safe_load((ROOT / "configs/pathways.yaml").read_text())
        pathways_doc["pathways"]["STROKE"]["required_live"].append("ct_scannner_typo")
        with tempfile.TemporaryDirectory() as tmp:
            rp = Path(tmp) / "resources.yaml"
            pp = Path(tmp) / "pathways.yaml"
            rp.write_text(yaml.safe_dump(resources_doc))
            pp.write_text(yaml.safe_dump(pathways_doc))
            with self.assertRaisesRegex(ValueError, "undefined live resource"):
                load_config(rp, pp)

    def test_conditional_flag_defaults_off_and_unknown_flag_is_rejected(self):
        pathway = CONFIG.pathways["STEMI"]
        self.assertFalse(pathway.enabled_flags(None)["primary_pci_selected"])
        with self.assertRaisesRegex(ValueError, "Unknown intake flag"):
            pathway.enabled_flags({"unknown_flag": True})

    def test_conditional_live_and_static_requirements_activate_together(self):
        hospital = Hospital(
            hospital_id="H-STEMI",
            display_name="H-STEMI",
            static_capabilities={
                "emergency_resuscitation": True,
                "acute_cardiac_pathway": True,
                "pci_service": False,
            },
            resource_observations={
                "cardiac_team_available": obs(True),
                "cath_lab_operational": obs(True),
                "interventional_cardiologist_available": obs(True),
                "diversion_active": obs(False),
            },
        )
        request = MatchRequest(
            incident_id="RR-STEMI",
            pathway_id="STEMI",
            now=NOW,
            eta_from_origin_minutes={"H-STEMI": 8},
            inter_hospital_eta_minutes={},
            intake_flags={"primary_pci_selected": True},
        )
        result = evaluate_match([hospital], request, CONFIG)
        self.assertIsNone(result.plan_a)
        self.assertIn("pci_service", " ".join(result.excluded["H-STEMI"]))

    def test_accepted_ack_does_not_reduce_prep_until_preparing(self):
        h1 = stroke_hospital("H1", prep=10)
        accepted = PreAlertState(status="ACCEPTED", updated_at=NOW)
        preparing = PreAlertState(
            status="PREPARING",
            preparation_started_at=NOW - timedelta(minutes=3),
            initial_remaining_minutes=10,
        )
        accepted_result = evaluate_match(
            [h1], stroke_request({"H1": 5}, pre_alerts={"H1": accepted}), CONFIG
        )
        preparing_result = evaluate_match(
            [h1], stroke_request({"H1": 5}, pre_alerts={"H1": preparing}), CONFIG
        )
        self.assertEqual(accepted_result.plan_a.prep_minutes, 10)
        self.assertEqual(preparing_result.plan_a.prep_minutes, 7)

    def test_declined_hospital_is_removed_for_current_incident(self):
        h1 = stroke_hospital("H1")
        h2 = stroke_hospital("H2")
        result = evaluate_match(
            [h1, h2],
            stroke_request({"H1": 5, "H2": 8}, pre_alerts={"H1": PreAlertState(status="DECLINED")}),
            CONFIG,
        )
        self.assertEqual(result.plan_a.hospital_id, "H2")
        self.assertIn("H1", result.excluded)

    def test_timeout_makes_acknowledgement_uncertain(self):
        h1 = stroke_hospital("H1")
        h2 = stroke_hospital("H2")
        result = evaluate_match(
            [h1, h2],
            stroke_request(
                {"H1": 5, "H2": 12},
                pre_alerts={"H1": PreAlertState(status="TIMED_OUT")},
            ),
            CONFIG,
        )
        self.assertEqual(result.plan_a.hospital_id, "H2")
        h1_result = next(c for c in result.ranked_candidates if c.hospital_id == "H1")
        self.assertTrue(h1_result.plan_a_restricted)

    def test_static_registry_only_missing_feed_uses_unverified_risk(self):
        h1 = Hospital(
            hospital_id="H1",
            display_name="H1",
            static_capabilities={
                "emergency_resuscitation": True,
                "ct_24x7": True,
                "acute_stroke_service": True,
            },
            resource_observations={},
            static_registry_tier="TIER_3",
        )
        result = evaluate_match([h1], stroke_request({"H1": 9}), CONFIG)
        self.assertIsNotNone(result.plan_a)
        self.assertTrue(result.plan_a.stale_essential)
        self.assertGreater(result.plan_a.readiness_risk, 0.5)

    def test_duplicate_ledger_event_is_idempotent(self):
        item = InboundCommitment(
            event_id="EV-DUP",
            incident_id="RR-1",
            hospital_id="H1",
            created_at=NOW,
            status="ACCEPTED",
            consumable_demands={"icu_beds": 1},
        )
        ledger = InboundLedger()
        self.assertTrue(ledger.add(item))
        self.assertFalse(ledger.add(item))
        self.assertEqual(len(ledger.snapshot()), 1)


if __name__ == "__main__":
    unittest.main()
