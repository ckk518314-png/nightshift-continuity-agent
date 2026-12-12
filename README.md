# NightShift Continuity Agent

An agent that does the unglamorous real work of shipping a short-drama series:
it audits the whole production folder — episode manifests, assets, covers,
subtitle timing, warning-card length, per-platform publish state — and
writes a publish-readiness report with a score and a fix list.

Built for the **Archil Holiday Hackathon** (Dec 3–14, 2026).

**Verified on real Archil (2026-12-11):** uploaded 6 files to a persistent
disk, audited in two separate serverless microVMs via `disk.exec`, read the
report back over the object API — messy folder scored **25/100**.
Full output in `REAL-RUN-20261211.log` (two distinct vm-boot-ids).
Demo video: https://youtu.be/XO3S1JMn8PU.
Public source: https://github.com/ckk518314-png/nightshift-continuity-agent

## How it uses Archil

The production folder lives on a **persistent Archil disk**. The audit itself
runs through **serverless execution** (`disk.exec`): a fresh Firecracker
microVM boots with the disk mounted at `/mnt/archil`, runs the auditor next
to the data, and writes `reports/latest-audit.md` back to the disk. A second,
separate microVM (different boot id, printed in the output) reads that report
back and re-audits; a final object-API read pulls it off the disk with no VM
running — proving the state survived ephemeral compute. Uploads are allowlisted
by file type and size; hidden paths, symlinks, and secret-name matches anywhere
in a path are refused. Stale managed objects are sync-deleted, so a removed
duplicate manifest cannot linger on the disk. That is exactly the agent pattern
Archil is built for: disposable workers, durable shared filesystem.

- Upload: Python SDK `disk.put_object` (object API, no mount needed)
- Compute: `disk.exec` serverless tool calls (default 2 vCPU / 4 GiB)
- Persistence: report + manifests stay on the disk between calls and agents

## Run it

Mock mode — no key, no cost, local directory stands in for the disk:

```bash
python3 -m nightshift_agent demo
python3 -m nightshift_agent audit sample_data_fixed
python3 -m unittest discover -s tests -v
```

`demo` audits the intentionally messy sample and writes Markdown + JSON reports
to the ignored `reports/` directory. The `audit` command takes any production
folder; `sample_data_fixed` is the clean example.

Real Archil disk (key from the Archil console, never commit it):

```bash
pip install archil
export ARCHIL_API_KEY=...        # from console.archil.com
export ARCHIL_REGION=aws-us-east-1
python3 -m nightshift_agent archil sample_data
```

## What the audit catches

- duplicate episode numbers across manifests
- referenced asset / cover files missing from the disk
- episodes with no separate cover
- warning card not exactly 3 seconds (house rule)
- subtitle overlaps and >4s silences
- platforms (YouTube / Douyin / Xiaohongshu / Bilibili) not published or scheduled

Output: readiness score /100 plus an itemised fix list, as Markdown + JSON.

## Layout

```
nightshift_agent/
  audit.py           pure-stdlib auditor (runs locally and in the microVM)
  archil_adapter.py  real Archil disk upload + disk.exec + read-back
  __main__.py        CLI: demo | audit <dir> | archil <dir>
sample_data/         demo folder with planted defects (scores 25/100)
sample_data_fixed/   the same folder fixed (scores 100/100)
VIDEO-SCRIPT.md      90s demo script with exact commands
tests/               unittest for the auditor
```
