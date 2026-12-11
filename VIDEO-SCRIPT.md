# Demo video script — NightShift Continuity Agent (Archil Holiday Hack)

Target 90s, hard cap 3:00. English VO + English on-screen text.
All numbers below are real, verified locally 2026-12-11:
`sample_data` = 3 manifests, 3 errors, 6 warnings, **25/100**;
`sample_data_fixed` = 2 episodes, 0/0, **100/100**.
Do not claim anything the terminal does not show (no fake VM ids, no
"VM terminated" banner — the two different `vm-boot-id:` lines are the
evidence for two separate microVMs).

## Pre-record checklist

- [ ] `ARCHIL_API_KEY` in env (from console.archil.com, never on screen),
      `ARCHIL_REGION=aws-us-east-1`, `pip install archil` done
- [ ] One full dry run of both commands below; check credit balance before/after
- [ ] Terminal 1080p, large font, dark theme; key/Console tabs closed
- [ ] Repo pushed public (needs kle go-ahead) — end card shows the real URL
- [ ] Reset state between takes: re-running command 1 re-uploads the messy
      folder and sync-deletes the fixed state, so takes are repeatable

## Commands (run exactly these, in order)

```bash
# 1. Messy production folder -> Archil disk -> audit in fresh microVM #1,
#    second fresh microVM reads the report back + re-audits,
#    object-API read-back with no VM. Expect 25/100.
python3 -m nightshift_agent archil sample_data

# 2. Fixed folder -> same disk (stale duplicate manifest is sync-deleted)
#    -> fresh microVMs again. Expect 100/100.
python3 -m nightshift_agent archil sample_data_fixed
```

## Shot list

| # | Time | Screen | VO (English) | On-screen |
|---|------|--------|--------------|-----------|
| 1 | 0:00–0:10 | `sample_data/episodes/` listing: ep01, ep02, ep02-duplicate | "I ship a short-drama series alone. The episodes are easy — proving every episode is actually ready to publish is not." | NightShift Continuity Agent · Archil Holiday Hackathon |
| 2 | 0:10–0:22 | Run command 1; pause on "uploaded … to Archil disk" | "The production record lives on a persistent Archil disk. The audit runs somewhere else: a fresh serverless microVM, disk mounted at /mnt/archil." | disk.exec → fresh microVM · /mnt/archil |
| 3 | 0:22–0:42 | Audit output scrolling; highlight duplicate EP2, missing voice file, 12s warning card, subtitle overlap | "It catches the duplicate episode two, the missing voiceover file, a warning card that runs twelve seconds instead of three, overlapping subtitles, and platforms never published to." | DUPLICATE EP2 / MISSING VO / WARNING 12s (rule 3s) / SUBTITLE OVERLAP |
| 4 | 0:42–0:48 | Score line held: 25/100 | "Twenty-five out of a hundred. Not ready." | 25 / 100 |
| 5 | 0:48–1:02 | Second microVM section: different `vm-boot-id:`, report read back, re-audit; then object-API read-back | "A second, brand-new microVM — different boot id, same disk — reads the first report back and re-audits. Then I read it again over the object API, with no VM at all." | new VM · same disk · report still there |
| 6 | 1:02–1:16 | Run command 2 (fixed folder); stale-object deletion line; 100/100 | "Fix the folder, sync it to the same disk — the stale duplicate is deleted — and a fresh worker scores it one hundred." | 25 → 100 |
| 7 | 1:16–1:30 | End card: project name, one-liner, repo URL | "Workers are disposable. The disk remembers. NightShift Continuity Agent, built on Archil disks and serverless exec." | Workers are disposable. The disk remembers. + repo URL |

## If the real run is unavailable at record time

Do not fake it. Record the mock path instead and say so on screen:
`python3 -m nightshift_agent demo` (25/100) and
`python3 -m nightshift_agent audit sample_data_fixed` (100/100),
labelled "mock disk — same auditor code; Archil path in README".
A labelled mock beats a staged "real" run with the judges.

## Appendix: X post draft (kle posts himself from @suncoke2026)

> I ship a short-drama series alone, so I built an agent that audits the
> production folder on a persistent @archildata disk, in disposable
> serverless microVMs. 25/100 → 100/100.
> Repo: <PUBLIC_REPO_URL> Demo: <YOUTUBE_URL>
> #ArchilHolidayHack

Deadline: X post live by 2026-12-14 23:59 PT = 2026-12-15 15:59 CST.
Placeholders must be replaced with the real public repo + YouTube URLs;
nothing is posted until kle posts it.
