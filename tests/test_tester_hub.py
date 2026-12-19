from datetime import date
from pathlib import Path

import pytest

import tester_hub


EXPECTED_APPS = {
    "com.whiletrue.mesh_rescue": "4974628621983833869",
    "com.whiletrue.iconstudio": "4972023557264356119",
    "com.mehmet_akif_urey.hesap_makinesi": "4975079313018960459",
    "com.mehmetakifurey.ruyatabiri": "4973346511446172995",
    "com.mehmetakifurey.zikirmatik": "4973279672658191858",
    "com.candyfeast.screwjam3d": "4976427559845068961",
}


def test_apps_catalog_urls_and_ids():
    assert len(tester_hub.APPS_CATALOG) == 6
    by_pkg = {app["package"]: app for app in tester_hub.APPS_CATALOG}
    assert set(by_pkg.keys()) == set(EXPECTED_APPS.keys())

    for pkg, app_id in EXPECTED_APPS.items():
        app = by_pkg[pkg]
        assert app["app_id"] == app_id
        assert app["opt_in_url"] == f"https://play.google.com/apps/testing/{pkg}"
        assert app["store_url"] == f"https://play.google.com/store/apps/details?id={pkg}"
        assert app["closed_testing_url"] == (
            f"https://play.google.com/console/u/0/developers/6232457789471236882"
            f"/app/{app_id}/tracks/closed-testing"
        )


def test_parse_tester_records_structured_and_free_text_and_exclusions():
    raw_text = """
    Subject: [PLAY-TESTER] Closed Test Registration and Feedback
    From: Ali Veli <Ali.Veli@gmail.com>
    TESTER_EMAIL: Tester.One@Gmail.com
    DEVICE: Pixel 8 / Android 15
    APPS: com.whiletrue.iconstudio, com.whiletrue.mesh_rescue
    DAY: Day 1 - Install
    FEEDBACK: Glass preview looks crisp, minor spacing tweak on small screens.

    ---
    Ignore developer & system addresses:
    From: no-reply-googleplay-developer@google.com
    To: mehmetaurey03@gmail.com, mehmetakifurey@gmail.com
    Group: testers-community@googlegroups.com
    noreply@example.com
    Free text volunteer: beta.user42@googlemail.com
    Duplicate: tester.one@gmail.com
    """
    records = tester_hub.parse_tester_records(raw_text)
    emails = [r["email"] for r in records]

    assert "tester.one@gmail.com" in emails
    assert "ali.veli@gmail.com" in emails
    assert "beta.user42@googlemail.com" in emails
    assert len(emails) == len(set(emails))

    excluded = {
        "mehmetaurey03@gmail.com",
        "mehmetakifurey@gmail.com",
        "testers-community@googlegroups.com",
        "no-reply-googleplay-developer@google.com",
        "noreply@example.com",
    }
    assert excluded.isdisjoint(set(emails))

    structured = next(r for r in records if r["email"] == "tester.one@gmail.com")
    assert structured["device"] == "Pixel 8 / Android 15"
    assert "com.whiletrue.iconstudio" in structured["apps"]
    assert "com.whiletrue.mesh_rescue" in structured["apps"]
    assert "spacing tweak" in structured["feedback"]


def test_tester_store_upsert_preserves_first_opt_in_and_computes_readiness(tmp_path: Path):
    db_path = tmp_path / "testers.db"
    store = tester_hub.TesterStore(db_path)

    store.upsert_tester(
        email="Alpha.Tester@gmail.com",
        device="Samsung S23 / Android 14",
        apps=["com.whiletrue.iconstudio"],
        feedback="Day 1 install complete",
        source="gmail",
        day_label="Day 1 - Install",
        opted_in_at="2026-12-19",
    )
    store.upsert_tester(
        email="alpha.tester@gmail.com",
        device="Samsung S23 / Android 15",
        apps=["com.whiletrue.iconstudio", "com.whiletrue.mesh_rescue"],
        feedback="Updated smoothly on Day 7",
        source="gmail",
        day_label="Day 7 - Update Check",
        opted_in_at="2026-12-26",
    )

    testers = store.list_testers()
    assert len(testers) == 1
    assert testers[0]["email"] == "alpha.tester@gmail.com"
    assert testers[0]["opted_in_at"] == "2026-12-19"
    assert "com.whiletrue.mesh_rescue" in testers[0]["apps"]

    feedback = store.list_feedback()
    assert len(feedback) == 2

    status_day0 = store.compute_readiness(as_of=date(2026, 12, 19))
    assert status_day0["tester_count"] == 1
    assert status_day0["google_min_testers"] == 12
    assert status_day0["target_buffer_testers"] == 15
    assert status_day0["mid_update_date"] == "2026-12-26"
    assert status_day0["unlock_date"] == "2027-01-02"
    assert status_day0["days_remaining"] == 14
    assert status_day0["meets_tester_buffer"] is False

    for i in range(2, 16):
        store.upsert_tester(email=f"tester{i}@gmail.com", source="manual")

    status_day14 = store.compute_readiness(as_of=date(2027, 1, 2))
    assert status_day14["tester_count"] == 15
    assert status_day14["meets_tester_buffer"] is True
    assert status_day14["days_remaining"] == 0
    assert status_day14["ready_for_production_application"] is True


def test_export_play_console_csv_has_no_header_and_no_bom(tmp_path: Path):
    store = tester_hub.TesterStore(tmp_path / "testers.db")
    store.upsert_tester(email="one@gmail.com", source="manual")
    store.upsert_tester(email="two@gmail.com", source="manual")

    csv_path = tmp_path / "play_console_testers.csv"
    count = tester_hub.export_play_console_csv(store, csv_path)
    assert count == 2

    raw = csv_path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    lines = [line for line in raw.decode("utf-8").splitlines() if line.strip()]
    assert lines == ["one@gmail.com", "two@gmail.com"]
    assert all("email" != line.lower() for line in lines)


def test_generate_campaign_files_and_production_questionnaire(tmp_path: Path):
    portal_url = "https://mehmet-akiff.github.io/whiletrue-testers/"
    campaigns_dir = tmp_path / "campaigns"
    created = tester_hub.generate_campaign_files(campaigns_dir, portal_url)

    expected_files = {
        "01_reddit_AndroidClosedTesting.md",
        "02_testers_community_setup.md",
        "03_whatsapp_telegram_forum_tr.md",
        "04_day3_day7_day12_reminders.md",
    }
    assert expected_files == {p.name for p in created}
    for path in created:
        text = path.read_text(encoding="utf-8")
        assert portal_url in text
        for pkg in EXPECTED_APPS:
            assert pkg in text

    playbook_path = tmp_path / "PRODUCTION_14DAY_MASTER_PLAYBOOK.md"
    tester_hub.generate_production_questionnaire(playbook_path, portal_url=portal_url)
    playbook = playbook_path.read_text(encoding="utf-8")
    assert "2026-12-26" in playbook
    assert "2027-01-02" in playbook
    assert "testers-community@googlegroups.com" in playbook
    for pkg in EXPECTED_APPS:
        assert pkg in playbook
