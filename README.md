# whiletrue-testers — Google Play Closed Testing & 14-Day Production Readiness Hub

Public bilingual (TR/EN) closed-testing recruitment portal, structured QA feedback workflow, and local privacy-first email harvester CLI for **while(true);** Android applications on Google Play.

- **Live Tester Portal:** https://mehmet-akiff.github.io/whiletrue-testers/
- **Privacy & Legal Hub (KVKK 6698):** https://mehmet-akiff.github.io/whiletrue-legal/
- **Google Group (Instant Opt-In):** `testers-community@googlegroups.com` — https://groups.google.com/g/testers-community

> **Privacy Note (KVKK 6698):** Personal tester email lists (`data/`, `exports/`, `*.db`, `*.csv`) are strictly excluded via `.gitignore` and never committed to this public repository. Only anonymized QA feedback issues are accepted publicly.

## Workflow Architecture

```mermaid
flowchart LR
    A["Tester Visits Portal (TR/EN)"] --> B["Join Google Group or Submit Gmail"]
    B --> C["Web Opt-In & Play Store Install"]
    C --> D["Daily 60s Task (Real Active Telemetry)"]
    D --> E["Gmail [PLAY-TESTER] / GitHub QA Feedback"]
    E --> F["tester_hub.py (Local SQLite + CSV Export)"]
    F --> G["Day 7 Mid-Test .aab Update (versionCode + 1)"]
    G --> H["Day 14 Production Access Questionnaire & Approval"]
```

## Managed Applications

| App | Package Name | Web Opt-In |
|---|---|---|
| Acil Durum Haberleşme (MeshRescue) | `com.whiletrue.mesh_rescue` | [Opt-In](https://play.google.com/apps/testing/com.whiletrue.mesh_rescue) |
| Ikonium | `com.whiletrue.iconstudio` | [Opt-In](https://play.google.com/apps/testing/com.whiletrue.iconstudio) |
| Hesap Makinesi | `com.mehmet_akif_urey.hesap_makinesi` | [Opt-In](https://play.google.com/apps/testing/com.mehmet_akif_urey.hesap_makinesi) |
| Rüya Tabiri AI (Mistik Rüya Tabircisi) | `com.mehmetakifurey.ruyatabiri` | [Opt-In](https://play.google.com/apps/testing/com.mehmetakifurey.ruyatabiri) |
| Zikirmatik | `com.mehmetakifurey.zikirmatik` | [Opt-In](https://play.google.com/apps/testing/com.mehmetakifurey.zikirmatik) |
| Screw Jam 3D | `com.candyfeast.screwjam3d` | [Opt-In](https://play.google.com/apps/testing/com.candyfeast.screwjam3d) |

## Local CLI Usage (Python 3.12 stdlib only)

```powershell
# Run automated tests
python -m pytest

# Generate campaigns & 14-day production playbook
python tester_hub.py generate-all --portal-url "https://mehmet-akiff.github.io/whiletrue-testers/"

# Harvest tester registrations & feedback from Gmail and GitHub Issues
python tester_hub.py sync-inbox
python tester_hub.py sync-github

# Export Play Console email-list CSV (no header row, UTF-8 without BOM)
python tester_hub.py export-csv

# Show 14-day readiness countdown & metrics
python tester_hub.py status
```
