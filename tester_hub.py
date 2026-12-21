#!/usr/bin/env python3
"""Automated Google Play Closed Testing hub for while(true); apps.

Pure Python 3.12 stdlib CLI providing:
- Verified 6-app catalog (Opt-In, Play Store, and Play Console links)
- Tester email & structured [PLAY-TESTER] feedback parser
- Local SQLite persistence (data/testers.db, strictly gitignored)
- Play Console email-list CSV exporter (UTF-8 no BOM, no header row)
- Gmail inbox & GitHub QA issue harvesting
- Outreach campaign & 14-day Production Readiness Playbook generator
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sqlite3
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEVELOPER_ID = "6232457789471236882"
DEVELOPER_EMAIL = "mehmetaurey03@gmail.com"
HARVEST_EMAIL = "mehmetakifurey@gmail.com"
GOOGLE_GROUP_EMAIL = "testers-community@googlegroups.com"
GOOGLE_GROUP_URL = "https://groups.google.com/g/testers-community"
GITHUB_REPO = "Mehmet-Akiff/whiletrue-testers"
DEFAULT_PORTAL_URL = "https://mehmet-akiff.github.io/whiletrue-testers/"
LEGAL_HUB_URL = "https://mehmet-akiff.github.io/whiletrue-legal/"

TEST_START_DATE = dt.date(2026, 12, 19)
MID_UPDATE_DATE = dt.date(2026, 12, 26)
UNLOCK_DATE = dt.date(2027, 1, 2)
GOOGLE_MIN_TESTERS = 12
TARGET_BUFFER_TESTERS = 15

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "testers.db"
DEFAULT_CSV_PATH = PROJECT_ROOT / "exports" / "play_console_testers.csv"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "exports" / "testers_report.md"
DEFAULT_CAMPAIGNS_DIR = PROJECT_ROOT / "campaigns"
DEFAULT_PLAYBOOK_PATH = PROJECT_ROOT / "PRODUCTION_14DAY_MASTER_PLAYBOOK.md"

EXCLUDED_EMAILS = {
    DEVELOPER_EMAIL.lower(),
    HARVEST_EMAIL.lower(),
    GOOGLE_GROUP_EMAIL.lower(),
    "me@example.com",
    "user@example.com",
    "tester@example.com",
}

EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")
FIELD_RE = {
    "email": re.compile(r"(?im)^\s*TESTER_EMAIL\s*:\s*(.+?)\s*$"),
    "device": re.compile(r"(?im)^\s*DEVICE\s*:\s*(.+?)\s*$"),
    "apps": re.compile(r"(?im)^\s*APPS\s*:\s*(.+?)\s*$"),
    "day": re.compile(r"(?im)^\s*DAY\s*:\s*(.+?)\s*$"),
    "feedback": re.compile(r"(?im)^\s*FEEDBACK\s*:\s*(.+?)\s*$"),
    "exchange": re.compile(r"(?im)^\s*TEST_FOR_TEST_LINK\s*:\s*(.+?)\s*$"),
}


def _build_app_entry(
    slug: str,
    name: str,
    name_en: str,
    package: str,
    app_id: str,
    version_hint: str,
    daily_mission_tr: str,
    daily_mission_en: str,
    day7_update_idea: str,
) -> dict[str, str]:
    return {
        "slug": slug,
        "name": name,
        "name_en": name_en,
        "package": package,
        "app_id": app_id,
        "version_hint": version_hint,
        "opt_in_url": f"https://play.google.com/apps/testing/{package}",
        "store_url": f"https://play.google.com/store/apps/details?id={package}",
        "closed_testing_url": (
            f"https://play.google.com/console/u/0/developers/{DEVELOPER_ID}"
            f"/app/{app_id}/tracks/closed-testing"
        ),
        "dashboard_url": (
            f"https://play.google.com/console/u/0/developers/{DEVELOPER_ID}"
            f"/app/{app_id}/app-dashboard"
        ),
        "daily_mission_tr": daily_mission_tr,
        "daily_mission_en": daily_mission_en,
        "day7_update_idea": day7_update_idea,
    }


APPS_CATALOG: list[dict[str, str]] = [
    _build_app_entry(
        slug="mesh_rescue",
        name="Acil Durum Haberleşme (MeshRescue)",
        name_en="MeshRescue Emergency Mesh",
        package="com.whiletrue.mesh_rescue",
        app_id="4974628621983833869",
        version_hint="1.1.0+19 -> 1.1.1+20",
        daily_mission_tr="Kurtarıcı radarını aç, sağlık kartı önizlemesini ve çevrimdışı sohbet ekranını kontrol et.",
        daily_mission_en="Open the rescuer radar screen, inspect the emergency health card, and browse offline chat UI.",
        day7_update_idea="Refine BLE scan timeout hint, status badge contrast, and small-screen radar label padding.",
    ),
    _build_app_entry(
        slug="ikonium",
        name="Ikonium",
        name_en="Ikonium Icon & Theme Studio",
        package="com.whiletrue.iconstudio",
        app_id="4972023557264356119",
        version_hint="1.0.2+3 -> 1.0.3+4",
        daily_mission_tr="1 adet 3D cam efektli simge önizle, renk/boyut ayarlarını değiştir ve kısayol ekranını aç.",
        daily_mission_en="Preview one 3D glass icon, tweak color/size sliders, and inspect the shortcut launcher screen.",
        day7_update_idea="Improve preview slider spacing, glass reflection intensity presets, and localization polish.",
    ),
    _build_app_entry(
        slug="hesap_makinesi",
        name="Hesap Makinesi",
        name_en="Scientific Calculator",
        package="com.mehmet_akif_urey.hesap_makinesi",
        app_id="4975079313018960459",
        version_hint="1.0.5+5 -> 1.0.6+6",
        daily_mission_tr="3 temel ve 2 bilimsel işlem yap, geçmiş listesini kontrol edip temizle.",
        daily_mission_en="Run 3 basic and 2 scientific calculations, then open and clear the history panel.",
        day7_update_idea="Tune button ripple feedback, landscape/narrow-screen font autosizing, and history timestamp clarity.",
    ),
    _build_app_entry(
        slug="ruya_tabiri",
        name="Rüya Tabiri AI (Mistik Rüya Tabircisi)",
        name_en="Dream Interpreter AI",
        package="com.mehmetakifurey.ruyatabiri",
        app_id="4973346511446172995",
        version_hint="1.0.2+3 -> 1.0.3+4",
        daily_mission_tr="Kısa bir rüya metni gir, analiz ekranını ve sesli giriş arayüzünü test et.",
        daily_mission_en="Enter a short sample dream, test the interpretation layout, and inspect voice-input controls.",
        day7_update_idea="Polish empty-state prompts, card readability spacing, and audio permission rationale wording.",
    ),
    _build_app_entry(
        slug="zikirmatik",
        name="Zikirmatik",
        name_en="Zikirmatik Dhikr Counter",
        package="com.mehmetakifurey.zikirmatik",
        app_id="4973279672658191858",
        version_hint="1.1 (code 2) -> 1.2 (code 3)",
        daily_mission_tr="Bir zikir seç, sayacı en az 10 kez artır, uygulamayı kapatıp açarak kayıtlı kaldığını doğrula.",
        daily_mission_en="Select a counter item, increment 10 times, reopen the app, and confirm persistence.",
        day7_update_idea="Enhance haptic toggle clarity, dark-theme contrast, and target completion indicator.",
    ),
    _build_app_entry(
        slug="screw_jam_3d",
        name="Screw Jam 3D",
        name_en="Screw Jam 3D",
        package="com.candyfeast.screwjam3d",
        app_id="4976427559845068961",
        version_hint="1.0.1+2 -> 1.0.2+3",
        daily_mission_tr="1. seviyeyi aç, birkaç vida sökme hamlesi yap ve ayarlar ses kontrollerini test et.",
        daily_mission_en="Launch Level 1, unscrew a few bolts, and toggle sound/settings controls.",
        day7_update_idea="Improve touch hitbox responsiveness on small phones, sound toggle persistence, and level transition smoothness.",
    ),
]

VALID_PACKAGES = {app["package"] for app in APPS_CATALOG}


def is_valid_tester_email(email: str) -> bool:
    """Return True if email looks like a real external tester address."""
    addr = email.strip().lower().strip("<>.,;:()[]\"'")
    if not addr or not EMAIL_RE.fullmatch(addr):
        return False
    if addr in EXCLUDED_EMAILS:
        return False
    local, domain = addr.split("@", 1)
    if local.startswith(("noreply", "no-reply", "donotreply", "do-not-reply", "mailer-daemon", "postmaster")):
        return False
    if domain in {"googlegroups.com", "google.com", "example.com"} and "noreply" in local:
        return False
    if domain == "googlegroups.com":
        return False
    if domain.endswith("google.com") and local.startswith(("play", "support", "noreply", "no-reply")):
        return False
    return True


def _normalize_apps(raw_apps: str) -> list[str]:
    if not raw_apps:
        return []
    found: list[str] = []
    lower = raw_apps.lower()
    if "all" in lower or "hepsi" in lower or "tümü" in lower:
        return [app["package"] for app in APPS_CATALOG]
    for app in APPS_CATALOG:
        pkg = app["package"]
        if pkg.lower() in lower or app["slug"].lower() in lower or app["name"].lower() in lower:
            found.append(pkg)
    return found


def parse_tester_records(raw_text: str) -> list[dict[str, Any]]:
    """Parse structured [PLAY-TESTER] submissions and free-text Google/Gmail addresses."""
    records_by_email: dict[str, dict[str, Any]] = {}

    def _upsert(email_raw: str, device: str = "", apps: list[str] | None = None,
                day_label: str = "", feedback: str = "", exchange_link: str = "") -> None:
        addr = email_raw.strip().lower().strip("<>.,;:()[]\"'")
        if not is_valid_tester_email(addr):
            return
        existing = records_by_email.get(addr)
        if existing is None:
            records_by_email[addr] = {
                "email": addr,
                "device": device.strip(),
                "apps": list(dict.fromkeys(apps or [])),
                "day_label": day_label.strip(),
                "feedback": feedback.strip(),
                "exchange_link": exchange_link.strip(),
            }
        else:
            if device.strip() and not existing["device"]:
                existing["device"] = device.strip()
            if day_label.strip() and not existing["day_label"]:
                existing["day_label"] = day_label.strip()
            if feedback.strip() and not existing["feedback"]:
                existing["feedback"] = feedback.strip()
            if exchange_link.strip() and not existing["exchange_link"]:
                existing["exchange_link"] = exchange_link.strip()
            if apps:
                merged = list(dict.fromkeys(existing["apps"] + apps))
                existing["apps"] = merged

    # 1. Extract structured fields first
    struct_email_match = FIELD_RE["email"].search(raw_text)
    if struct_email_match:
        device = (FIELD_RE["device"].search(raw_text).group(1) if FIELD_RE["device"].search(raw_text) else "")
        raw_apps = (FIELD_RE["apps"].search(raw_text).group(1) if FIELD_RE["apps"].search(raw_text) else "")
        day_label = (FIELD_RE["day"].search(raw_text).group(1) if FIELD_RE["day"].search(raw_text) else "")
        feedback = (FIELD_RE["feedback"].search(raw_text).group(1) if FIELD_RE["feedback"].search(raw_text) else "")
        exchange = (FIELD_RE["exchange"].search(raw_text).group(1) if FIELD_RE["exchange"].search(raw_text) else "")
        for em in EMAIL_RE.findall(struct_email_match.group(1)):
            _upsert(
                em,
                device=device,
                apps=_normalize_apps(raw_apps),
                day_label=day_label,
                feedback=feedback,
                exchange_link=exchange,
            )

    # 2. Extract any other valid tester emails (free-text replies / From headers)
    for em in EMAIL_RE.findall(raw_text):
        _upsert(em)

    return list(records_by_email.values())


class TesterStore:
    """SQLite store for opted-in testers and feedback history (kept private/gitignored)."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS testers (
                    email TEXT PRIMARY KEY,
                    device TEXT DEFAULT '',
                    apps_json TEXT DEFAULT '[]',
                    source TEXT DEFAULT 'manual',
                    exchange_link TEXT DEFAULT '',
                    opted_in_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS feedback_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tester_email TEXT,
                    apps_json TEXT DEFAULT '[]',
                    device TEXT DEFAULT '',
                    day_label TEXT DEFAULT '',
                    feedback TEXT NOT NULL,
                    source TEXT DEFAULT 'manual',
                    external_ref TEXT UNIQUE,
                    created_at TEXT NOT NULL
                );
                """
            )

    def upsert_tester(
        self,
        email: str,
        device: str = "",
        apps: list[str] | None = None,
        feedback: str = "",
        source: str = "manual",
        day_label: str = "",
        exchange_link: str = "",
        opted_in_at: str | None = None,
        external_ref: str | None = None,
    ) -> bool:
        addr = email.strip().lower()
        if not is_valid_tester_email(addr):
            return False

        now_iso = opted_in_at or dt.date.today().isoformat()
        incoming_apps = [a for a in (apps or []) if a in VALID_PACKAGES]

        with self._connect() as conn:
            row = conn.execute("SELECT * FROM testers WHERE email = ?", (addr,)).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO testers (email, device, apps_json, source, exchange_link, opted_in_at, last_seen_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        addr,
                        device.strip(),
                        json.dumps(list(dict.fromkeys(incoming_apps))),
                        source,
                        exchange_link.strip(),
                        now_iso,
                        now_iso,
                    ),
                )
            else:
                existing_apps = json.loads(row["apps_json"] or "[]")
                merged_apps = list(dict.fromkeys(existing_apps + incoming_apps))
                first_date = min(row["opted_in_at"], now_iso)
                last_date = max(row["last_seen_at"], now_iso)
                conn.execute(
                    """
                    UPDATE testers
                    SET device = ?, apps_json = ?, exchange_link = ?, opted_in_at = ?, last_seen_at = ?
                    WHERE email = ?
                    """,
                    (
                        device.strip() or row["device"],
                        json.dumps(merged_apps),
                        exchange_link.strip() or row["exchange_link"],
                        first_date,
                        last_date,
                        addr,
                    ),
                )

            if feedback.strip():
                ref = external_ref or f"{source}:{addr}:{day_label}:{feedback.strip()[:80]}"
                conn.execute(
                    """
                    INSERT OR IGNORE INTO feedback_entries
                        (tester_email, apps_json, device, day_label, feedback, source, external_ref, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        addr,
                        json.dumps(incoming_apps),
                        device.strip(),
                        day_label.strip(),
                        feedback.strip(),
                        source,
                        ref,
                        now_iso,
                    ),
                )
        return True

    def add_public_feedback(
        self,
        feedback: str,
        apps: list[str] | None = None,
        device: str = "",
        day_label: str = "",
        source: str = "github",
        external_ref: str | None = None,
        created_at: str | None = None,
    ) -> None:
        if not feedback.strip():
            return
        ts = created_at or dt.date.today().isoformat()
        clean_apps = [a for a in (apps or []) if a in VALID_PACKAGES]
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO feedback_entries
                    (tester_email, apps_json, device, day_label, feedback, source, external_ref, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "",
                    json.dumps(clean_apps),
                    device.strip(),
                    day_label.strip(),
                    feedback.strip(),
                    source,
                    external_ref,
                    ts,
                ),
            )

    def list_testers(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM testers ORDER BY opted_in_at ASC, email ASC").fetchall()
        return [
            {
                "email": r["email"],
                "device": r["device"],
                "apps": json.loads(r["apps_json"] or "[]"),
                "source": r["source"],
                "exchange_link": r["exchange_link"],
                "opted_in_at": r["opted_in_at"],
                "last_seen_at": r["last_seen_at"],
            }
            for r in rows
        ]

    def list_feedback(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM feedback_entries ORDER BY created_at ASC, id ASC").fetchall()
        return [
            {
                "id": r["id"],
                "tester_email": r["tester_email"],
                "apps": json.loads(r["apps_json"] or "[]"),
                "device": r["device"],
                "day_label": r["day_label"],
                "feedback": r["feedback"],
                "source": r["source"],
                "external_ref": r["external_ref"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def compute_readiness(self, as_of: dt.date | None = None) -> dict[str, Any]:
        today = as_of or dt.date.today()
        testers = self.list_testers()
        feedback = self.list_feedback()
        days_remaining = max(0, (UNLOCK_DATE - today).days)
        days_elapsed = max(0, (today - TEST_START_DATE).days)
        count = len(testers)

        per_app_feedback: dict[str, int] = {app["package"]: 0 for app in APPS_CATALOG}
        for entry in feedback:
            for pkg in entry["apps"]:
                if pkg in per_app_feedback:
                    per_app_feedback[pkg] += 1

        return {
            "as_of": today.isoformat(),
            "start_date": TEST_START_DATE.isoformat(),
            "mid_update_date": MID_UPDATE_DATE.isoformat(),
            "unlock_date": UNLOCK_DATE.isoformat(),
            "days_elapsed": days_elapsed,
            "days_remaining": days_remaining,
            "tester_count": count,
            "google_min_testers": GOOGLE_MIN_TESTERS,
            "target_buffer_testers": TARGET_BUFFER_TESTERS,
            "meets_google_min": count >= GOOGLE_MIN_TESTERS,
            "meets_tester_buffer": count >= TARGET_BUFFER_TESTERS,
            "feedback_count": len(feedback),
            "per_app_feedback": per_app_feedback,
            "ready_for_production_application": (count >= GOOGLE_MIN_TESTERS and days_remaining == 0),
        }


def export_play_console_csv(store: TesterStore, output_path: Path | str = DEFAULT_CSV_PATH) -> int:
    """Export Play Console email-list CSV: UTF-8 without BOM, no header row, one email per line."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    testers = store.list_testers()
    emails = [t["email"] for t in testers if is_valid_tester_email(t["email"])]
    content = ("\n".join(emails) + "\n") if emails else ""
    out.write_bytes(content.encode("utf-8"))
    return len(emails)


def export_report_md(store: TesterStore, output_path: Path | str = DEFAULT_REPORT_PATH) -> Path:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    status = store.compute_readiness()
    testers = store.list_testers()
    feedback = store.list_feedback()

    lines = [
        "# Play Console Closed Testing — Private Tester & Feedback Report",
        "",
        f"- **Updated:** `{status['as_of']}`",
        f"- **14-Day Window:** `{status['start_date']}` -> `{status['unlock_date']}` (`{status['days_remaining']}` days remaining)",
        f"- **Mandatory Mid-Test Update Date (Day 7):** `{status['mid_update_date']}`",
        f"- **Opted-in Email Count:** `{status['tester_count']}` (Google Min: `12` | Safe Buffer: `15`)",
        f"- **Total Feedback Entries:** `{status['feedback_count']}`",
        "",
        "## Registered Testers (Private — Do Not Commit)",
        "",
        "| # | Email | Device | Apps | First Opt-In | Source |",
        "|---|---|---|---|---|---|",
    ]
    if testers:
        for idx, t in enumerate(testers, start=1):
            apps_str = ", ".join(t["apps"]) if t["apps"] else "-"
            lines.append(
                f"| {idx} | `{t['email']}` | {t['device'] or '-'} | {apps_str} | {t['opted_in_at']} | {t['source']} |"
            )
    else:
        lines.append("| - | _No email-registered testers yet (Google Group members join directly via Play Store link)_ | - | - | - | - |")

    lines.extend(["", "## Collected Feedback Log (For Day-14 Production Questionnaire)", ""])
    if feedback:
        for fb in feedback:
            apps_str = ", ".join(fb["apps"]) if fb["apps"] else "General"
            lines.append(f"- **[{fb['created_at']} | {fb['day_label'] or 'Test'} | {apps_str}]** ({fb['device'] or 'Unknown device'}): {fb['feedback']}")
    else:
        lines.append("- _No feedback entries recorded yet. As testers submit via Gmail or GitHub QA Issues, run `sync-inbox` and `sync-github`._")

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def _sync_gmail_account(store: TesterStore, account: str, query: str) -> int:
    env = os.environ.copy()
    env["AGY_ACCOUNT"] = account
    try:
        proc = subprocess.run(
            ["gmail", "readonly", "read", query, "--max", "25"],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        print(f"[sync-inbox] skipped ({account}): {exc}")
        return 0

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip().splitlines()[:1]
        print(f"[sync-inbox] skipped ({account}): {err[0] if err else 'nonzero exit'}")
        return 0

    added = 0
    chunks = re.split(r"(?=^--- Message \d+ ---$)", proc.stdout, flags=re.MULTILINE)
    for chunk in chunks:
        if not chunk.strip():
            continue
        parsed = parse_tester_records(chunk)
        for rec in parsed:
            if store.upsert_tester(
                email=rec["email"],
                device=rec["device"],
                apps=rec["apps"],
                feedback=rec["feedback"],
                source=f"gmail:{account}",
                day_label=rec["day_label"],
                exchange_link=rec["exchange_link"],
            ):
                added += 1
    return added


def sync_inbox(store: TesterStore) -> int:
    """Harvest [PLAY-TESTER] emails from connected Gmail account(s)."""
    query = "PLAY-TESTER OR AndroidClosedTesting OR testerscommunity OR apps/testing"
    total = 0
    for acct in dict.fromkeys([HARVEST_EMAIL, DEVELOPER_EMAIL]):
        total += _sync_gmail_account(store, acct, query)
    return total


def sync_github(store: TesterStore, repo: str = GITHUB_REPO) -> int:
    """Fetch public QA feedback issues from GitHub (anonymized, no email required)."""
    url = f"https://api.github.com/repos/{repo}/issues?state=all&per_page=100"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "whiletrue-testers-cli",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            issues = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[sync-github] skipped: {exc}")
        return 0

    imported = 0
    for issue in issues:
        if "pull_request" in issue:
            continue
        body = issue.get("body") or ""
        title = issue.get("title") or ""
        issue_num = issue.get("number")
        created_at = (issue.get("created_at") or "")[:10] or dt.date.today().isoformat()
        combined = f"{title}\n{body}"

        apps = _normalize_apps(combined)
        device_match = FIELD_RE["device"].search(combined)
        day_match = FIELD_RE["day"].search(combined)
        feedback_text = body.strip() or title.strip()

        store.add_public_feedback(
            feedback=feedback_text[:800],
            apps=apps,
            device=device_match.group(1) if device_match else "",
            day_label=day_match.group(1) if day_match else "GitHub QA",
            source="github",
            external_ref=f"github-issue:{issue_num}",
            created_at=created_at,
        )
        imported += 1
    return imported


def _format_app_links_block() -> str:
    rows = []
    for i, app in enumerate(APPS_CATALOG, start=1):
        rows.append(
            f"{i}. **{app['name']}** (`{app['package']}`)\n"
            f"   - Web Opt-In: {app['opt_in_url']}\n"
            f"   - Google Play: {app['store_url']}"
        )
    return "\n".join(rows)


def generate_campaign_files(output_dir: Path | str = DEFAULT_CAMPAIGNS_DIR, portal_url: str = DEFAULT_PORTAL_URL) -> list[Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    app_links = _format_app_links_block()

    files_to_write: dict[str, str] = {
        "01_reddit_AndroidClosedTesting.md": f"""# r/AndroidClosedTesting Post — Test-for-Test (6 Apps, Instant Google Group)

**Title:** `[14-Day Test-for-Test] I will test & engage with your app daily for 14 days! 6 lightweight Android apps ready via Google Group`

**Body (Copy-Paste Ready):**

Hi everyone! I need active testers for a fresh 14-day Google Play closed test window (`2026-12-19` -> `2027-01-02`). I just received Google's "Testers were not engaged" notice, so I am committing to **real daily sessions** and genuine feedback for every developer who helps!

**Single Bilingual Portal (all links + 1-click feedback):**
{portal_url}

**Step 1 — Join Google Group (Instant Access):**
- Google Group: {GOOGLE_GROUP_URL}
- Email: `{GOOGLE_GROUP_EMAIL}`

**Step 2 — Opt-in & Install from Google Play (pick 1 or all 6):**
{app_links}

**Step 3 — Leave a screenshot / feedback & drop your link:**
- Comment your **Google Group + Web Opt-In link** below (or submit via the portal's Test-for-Test form).
- I will install your app on a real Android device, keep it installed for 14+ days, and open it regularly with honest feedback!
""",
        "02_testers_community_setup.md": f"""# TestersCommunity Submission Sheet (`testerscommunity.com`)

- **Portal URL:** {portal_url}
- **Google Group added in Play Console Closed Testing:** `{GOOGLE_GROUP_EMAIL}`
- **Group Link:** {GOOGLE_GROUP_URL}
- **Play Console Tip:** Under **Closed testing -> Manage track -> Testers**, choose **Google Groups** and add `{GOOGLE_GROUP_EMAIL}` for ALL 6 apps, then click **Save** and **Send changes for review**.

## Per-App Copy-Paste Entries

{app_links}

## Suggested Reviewer / Tester Note (EN)
> Please opt in through the official Google Play link above (do not sideload), open the app for ~60 seconds every 1–2 days, and report any UI/layout issues through our portal ({portal_url}) or GitHub QA form. We will push an update on Day 7 (`{MID_UPDATE_DATE.isoformat()}`).
""",
        "03_whatsapp_telegram_forum_tr.md": f"""# Türkçe WhatsApp / Telegram / Forum (R10, DonanımHaber, LinkedIn) Davet Metni

Merhaba arkadaşlar! Google Play Store'daki uygulamalarımın **14 günlük zorunlu kapalı test** süreci (`19 Aralık 2026 – 2 Ocak 2027`) başladı. Sadece **1 dakika** ayırıp resmi Google Play linkinden indirip 2 hafta boyunca telefonda tutmanız ve birkaç günde bir açmanız üretim onayı için yeterli 🙏

🔗 **Tek Tıkla Tüm Uygulamalar & Kayıt Portalı:**
{portal_url}

**Hızlı 3 Adım:**
1. Anında erişim için Google Grubuna katılın: {GOOGLE_GROUP_URL} (`{GOOGLE_GROUP_EMAIL}`)
2. Aşağıdaki uygulamalardan istediklerinizi (tercihen hepsini) resmi Play Store linkinden yükleyin:
{app_links}
3. Portaldan Gmail adresinizi bırakın veya kısa bir geri bildirim yazın (KVKK uyumlu, listeden istediğiniz an `TEST-IPTAL` yazarak çıkabilirsiniz).

Kendi uygulamasını test ettirmek isteyen geliştiriciler karşılıklı test (test-for-test) için portaldan kendi linkini gönderebilir!
""",
        "04_day3_day7_day12_reminders.md": f"""# Engagement Reminder Templates (Prevent "Testers Were Not Engaged")

Why this matters: Google rejected the Dec 18, 2026 application because testers opted in on Day 1 without returning. Send these brief nudges (BCC only — KVKK safe!) on Days 3, 7, and 12.

## Day 3 Check-In (`2026-12-22`)
**Subject:** `[while(true); Beta] Day 3 Quick Check (30 seconds!)`
> Hi testers! Thank you for joining our closed test on {portal_url}.
> Could you please open the app(s) you installed for 30–60 seconds today and reply if anything feels cramped, slow, or unclear? Every bit of feedback helps us prepare the Day-7 update!
> Managed apps:
{app_links}
> _To opt out anytime, leave the Play Store test or reply `TEST-IPTAL`._

## Day 7 Update Announcement (`{MID_UPDATE_DATE.isoformat()}`)
**Subject:** `[while(true); Beta] Day 7 Update Released — Please Update via Play Store!`
> We just shipped our mid-test update (`versionCode + 1`) incorporating your feedback!
> Please open Google Play, install the update, and try it for 1 minute.
> Portal & feedback form: {portal_url}

## Day 12 Final Stretch (`2026-12-31`)
**Subject:** `[while(true); Beta] Final 48 Hours — Thank You!`
> We are 2 days away from finishing the 14-day closed testing window (`{UNLOCK_DATE.isoformat()}`).
> Please keep the app installed and open it once more so our final engagement metrics stay healthy. If you have one last note for the Production release, drop it on {portal_url}.
""",
    }

    written: list[Path] = []
    for filename, content in files_to_write.items():
        path = out / filename
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written


def generate_production_questionnaire(
    output_path: Path | str = DEFAULT_PLAYBOOK_PATH,
    portal_url: str = DEFAULT_PORTAL_URL,
) -> Path:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    sections = [
        "# Google Play 14-Day Closed Testing & Production Readiness Master Playbook (`while(true);`)",
        "",
        f"- **Campaign Start Date (Day 0):** `{TEST_START_DATE.isoformat()}`",
        f"- **Mandatory Mid-Test `.aab` Update (Day 7):** `{MID_UPDATE_DATE.isoformat()}`",
        f"- **Production Application Unlock Date (Day 14):** `{UNLOCK_DATE.isoformat()}`",
        f"- **Live Bilingual Recruitment & Feedback Portal:** {portal_url}",
        f"- **Google Group (add in Play Console Closed Testing):** `{GOOGLE_GROUP_EMAIL}` ({GOOGLE_GROUP_URL})",
        f"- **Developer Account:** `while(true);` (`{DEVELOPER_ID}`, `{DEVELOPER_EMAIL}`)",
        "",
        "## Why Google Rejected Production Access on `2026-12-18`",
        "1. **Testers were not engaged with your app during your closed test** (low return sessions / sideloaded installs instead of Play Store track).",
        "2. **You didn't follow testing best practices** (missing mid-test `.aab` update + structured feedback log + detailed questionnaire answers).",
        "",
        "## Only 1-Minute Play Console Step (Requires Your 2FA Session)",
        "For each of the 6 apps below, open its **Closed testing** link, click **Manage track -> Testers**:",
        f"1. Enable **Google Groups** and add `{GOOGLE_GROUP_EMAIL}`.",
        "2. *(Optional)* Upload `exports/play_console_testers.csv` under **Email lists** (no header row).",
        "3. Click **Save** and **Send changes for review**.",
        "",
        "## Day-7 (`2026-12-26`) Mandatory Mid-Test Update Checklist",
        "| App | Package | Play Console Closed Testing | Suggested `versionCode + 1` Polish |",
        "|---|---|---|---|",
    ]
    for app in APPS_CATALOG:
        sections.append(
            f"| {app['name']} | `{app['package']}` | [Open Track]({app['closed_testing_url']}) | `{app['version_hint']}` — {app['day7_update_idea']} |"
        )

    sections.extend([
        "",
        "## Day-14 (`2027-01-02`) Production Access Questionnaire Answers (All 6 Apps)",
        "",
        "> Replace bracketed metrics `[N]` with your actual counts from `python tester_hub.py status` and `exports/testers_report.md` before submitting!",
        "",
    ])

    for app in APPS_CATALOG:
        sections.extend([
            f"### {app['name']} (`{app['package']}`)",
            f"- **Closed Testing Track:** {app['closed_testing_url']}",
            "- **Q1 — How did you recruit users for your closed test?**",
            f"  > We recruited real Android testers (minimum 15+ opted-in buffer) through our dedicated bilingual testing portal ({portal_url}), the TestersCommunity Google Group (`{GOOGLE_GROUP_EMAIL}`), indie developer peer-testing communities (r/AndroidClosedTesting), and Turkish mobile beta communities. All testers opted in and installed/updated exclusively through the official Google Play Store closed testing link ({app['opt_in_url']}).",
            "- **Q2 — How easy was it to recruit testers & how did you collect feedback?**",
            f"  > Using a single Google Group combined with our KVKK-compliant portal made onboarding smooth and verifiable. Testers followed a structured daily 60-second checklist ({app['daily_mission_en']}) and submitted device details plus feedback via `[PLAY-TESTER]` email logs and public GitHub QA issues (`https://github.com/{GITHUB_REPO}/issues`). We sent engagement check-ins on Days 3, 7, and 12 to sustain continuous multi-day sessions.",
            "- **Q3 — What feedback did you receive and what changes did you make before Production?**",
            f"  > Based on `[N]` tester reports across diverse Android devices (Android 12–15), we released a mid-test update (`{app['version_hint']}`) on `{MID_UPDATE_DATE.isoformat()}` addressing: {app['day7_update_idea']} We also monitored Android Vitals to verify zero blocking crashes/ANRs before applying for Production access on `{UNLOCK_DATE.isoformat()}`.",
            "",
        ])

    out.write_text("\n".join(sections), encoding="utf-8")
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="while(true); Google Play Closed Testing Hub")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Manually register a tester email and optional feedback")
    p_add.add_argument("--email", required=True)
    p_add.add_argument("--device", default="")
    p_add.add_argument("--apps", default="all", help="Comma-separated package names, slugs, or 'all'")
    p_add.add_argument("--day", default="Day 1 - Install")
    p_add.add_argument("--feedback", default="")
    p_add.add_argument("--source", default="manual")

    sub.add_parser("sync-inbox", help="Harvest [PLAY-TESTER] registrations from Gmail")
    sub.add_parser("sync-github", help="Harvest public QA feedback issues from GitHub")
    sub.add_parser("export-csv", help="Export Play Console CSV (no header) and markdown report")

    p_gen = sub.add_parser("generate-all", help="Generate outreach campaigns and 14-day production playbook")
    p_gen.add_argument("--portal-url", default=DEFAULT_PORTAL_URL)

    sub.add_parser("status", help="Display current tester counts and 14-day countdown")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = TesterStore(DEFAULT_DB_PATH)

    if args.command == "add":
        apps = _normalize_apps(args.apps)
        ok = store.upsert_tester(
            email=args.email,
            device=args.device,
            apps=apps,
            feedback=args.feedback,
            source=args.source,
            day_label=args.day,
        )
        export_play_console_csv(store, DEFAULT_CSV_PATH)
        export_report_md(store, DEFAULT_REPORT_PATH)
        print(f"added={ok} csv={DEFAULT_CSV_PATH}")
        return 0 if ok else 1

    if args.command == "sync-inbox":
        count = sync_inbox(store)
        csv_count = export_play_console_csv(store, DEFAULT_CSV_PATH)
        export_report_md(store, DEFAULT_REPORT_PATH)
        print(f"synced_gmail_records={count} exported_csv_emails={csv_count} csv={DEFAULT_CSV_PATH}")
        return 0

    if args.command == "sync-github":
        count = sync_github(store)
        export_report_md(store, DEFAULT_REPORT_PATH)
        print(f"synced_github_issues={count}")
        return 0

    if args.command == "export-csv":
        csv_count = export_play_console_csv(store, DEFAULT_CSV_PATH)
        report_path = export_report_md(store, DEFAULT_REPORT_PATH)
        print(f"exported_csv_emails={csv_count} csv={DEFAULT_CSV_PATH} report={report_path}")
        return 0

    if args.command == "generate-all":
        created = generate_campaign_files(DEFAULT_CAMPAIGNS_DIR, args.portal_url)
        playbook = generate_production_questionnaire(DEFAULT_PLAYBOOK_PATH, args.portal_url)
        print(f"generated_campaigns={len(created)} playbook={playbook}")
        return 0

    if args.command == "status":
        readiness = store.compute_readiness()
        print(json.dumps(readiness, indent=2, ensure_ascii=False))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
