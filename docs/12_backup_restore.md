# Backup and restore — never lose campaign data again

This is the operator's playbook for backing up CyberSense's database and
recovering from data loss.

**Why this document exists:** on 2026-05-21 a `docker compose down -v` issued
during a deployment wiped the data volume. Every campaign, result, and event
prior to that moment was lost. There was no backup. This document is the
direct response — every operator must follow it.

---

## 1. What gets backed up, what doesn't

A backup captures **only the SQLite database file**:

- `instance/cybersense.sqlite` — all campaigns, results, events, audit log, users, sending profiles, etc.

A backup does NOT capture:

- The seeded template and landing HTML (those are baked into the Docker image)
- The `instance/caught_mail/*.eml` dev-catcher files (regeneratable; you do not need them)
- Container logs (kept in Docker's own journal)
- The Cloudflare tunnel URL (regenerated on every cloudflared restart)

Restoring a backup gets you back **every campaign and result** you had at the moment the backup was taken.

---

## 2. Where backups live

On the **host machine** (not in any Docker volume):

```
c:\Users\jmm\Downloads\CyberSense\backups\
```

This is mounted into the container at `/app/backups`. It survives `docker
compose down -v` — that's the whole point. **Never** point backups at the
`cybersense_data` volume.

You should periodically copy these `*.sqlite` files off the host to an
external location (OneDrive, Google Drive, an external SSD, etc.). The host
machine is itself a single point of failure.

---

## 3. Taking a backup — manually

```powershell
docker compose exec cybersense flask backup-db
```

Output:

```
Wrote /app/backups/cybersense-20260521-1432.sqlite  (412 KB)
```

The file lands in the host folder `c:\Users\jmm\Downloads\CyberSense\backups\`.
The command uses SQLite's online-backup API, so it's safe to run while
campaigns are in flight — no data corruption.

To see what backups you have:

```powershell
docker compose exec cybersense flask list-backups
```

---

## 4. Taking a backup — scheduled (daily, Windows Task Scheduler)

For unattended daily backups on Windows:

```powershell
# Run once, in elevated PowerShell:
$action = New-ScheduledTaskAction `
    -Execute "docker" `
    -Argument "compose -f c:\Users\jmm\Downloads\CyberSense\docker-compose.yml exec -T cybersense flask backup-db" `
    -WorkingDirectory "c:\Users\jmm\Downloads\CyberSense"

$trigger = New-ScheduledTaskTrigger -Daily -At 02:00

Register-ScheduledTask -TaskName "CyberSense daily backup" `
    -Action $action -Trigger $trigger -Description "Snapshots cybersense.sqlite to ./backups/"
```

On Linux/macOS hosts, equivalent via `cron`:

```cron
0 2 * * * cd /opt/cybersense && docker compose exec -T cybersense flask backup-db
```

---

## 5. Restoring a backup — DESTRUCTIVE, follow exactly

**Stop here. Read this section twice before running anything below.**

The restore command **overwrites your live database** with the backup. Any
campaign data created between the backup and now is lost. There is a safety
net: `restore-db` first copies the current live DB to a `.pre-restore-...`
file, so you can always roll back the restore itself.

### Step-by-step

1. List the available backups and pick one:

   ```powershell
   docker compose exec cybersense flask list-backups
   ```

2. Engage the kill switch so no campaigns send during the restore window:

   ```powershell
   docker compose exec cybersense flask killswitch on
   ```

3. Restore. You will be prompted to confirm; type `y`.

   ```powershell
   docker compose exec cybersense flask restore-db /app/backups/cybersense-20260521-1432.sqlite
   ```

   Output:

   ```
   Saved pre-restore snapshot to /app/instance/cybersense.pre-restore-20260521-1500.sqlite
   Restored ... -> ...
   ```

4. Restart the container so any in-memory state aligns with the restored DB:

   ```powershell
   docker compose restart cybersense
   ```

5. Sign in and verify the campaigns you expected are back.

6. Release the kill switch:

   ```powershell
   docker compose exec cybersense flask killswitch off
   ```

### If the restore was a mistake

The `.pre-restore-…sqlite` file inside `instance/` contains the database as
it was immediately before the restore. To roll the restore back:

```powershell
docker compose exec cybersense flask restore-db /app/instance/cybersense.pre-restore-20260521-1500.sqlite
docker compose restart cybersense
```

---

## 6. The single forbidden command

```powershell
docker compose down -v       # ← NEVER. EVER.
```

The `-v` flag deletes named volumes — including `cybersense_data`. That's
where your live SQLite file is. Running this without a fresh backup means
permanent data loss.

The safe variants:

```powershell
docker compose down          # stops + removes containers; volume preserved
docker compose stop          # stops containers; everything preserved
docker compose restart       # rolling restart; safest
```

If you ever genuinely need to wipe the volume (e.g. testing a brand-new
deploy), take a backup first:

```powershell
docker compose exec cybersense flask backup-db
docker compose down -v       # only AFTER the line above ran successfully
```

---

## 7. Verifying a backup actually works

A backup file is worthless unless you've tested that restore from it works.
At least once a quarter:

1. Take a backup: `flask backup-db`
2. Note the campaign count: `flask shell` → `from cybersense.models import Campaign; Campaign.query.count()`
3. Create a throwaway test campaign in the UI
4. Restore the backup
5. Verify the campaign count is back to step (2) — the throwaway campaign is gone

If the count doesn't match, the backup is broken — investigate before you need it.

---

## 8. Retention policy

- Daily backups for 30 days
- Weekly backups (every Monday) for 12 weeks
- Monthly backups (1st of each month) for 12 months

Implement this by manually pruning the `backups/` folder, or schedule a
PowerShell pruner. The size of each backup is small (~1–10 MB at programme
maturity), so storage cost is negligible.

---

## 9. What a successor in your role needs to know

Print section 6 ("the single forbidden command") and stick it on the
monitor. Make it the first thing in the handover conversation. The single
biggest lesson from the 2026-05-21 data loss is: **`-v` deletes everything,
silently, and there is no undo if backups don't exist.**
