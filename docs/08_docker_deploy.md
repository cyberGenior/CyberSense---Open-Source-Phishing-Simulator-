# Docker deployment — one-command CyberSense

This deploys CyberSense as two containers on a single host (laptop, VM, or
on-prem Linux box):

| Container | Role | Image |
|---|---|---|
| `cybersense` | Flask app + tracking endpoint + APScheduler worker | built locally from `Dockerfile` |
| `cloudflared` | Public HTTPS tunnel to the app | `cloudflare/cloudflared:latest` |
| `smtp-catcher` *(optional)* | Catches outbound mail in dev | reuses the local image |

The whole stack is described in [docker-compose.yml](../docker-compose.yml).

---

## 1. Prerequisites

- Docker Desktop (Windows / macOS) or Docker Engine + Compose plugin (Linux)
- ~600 MB free for images, ~50 MB for the data volume

Verify:

```powershell
docker --version
docker compose version
```

---

## 2. Quick-tunnel mode (no signup — best for first run)

This is the fastest way to confirm the whole stack works. URL is random and
rotates if cloudflared restarts.

### 2.1 First-time setup

```powershell
cd c:\Users\jmm\Downloads\CyberSense
Copy-Item .env.example .env
# Edit .env — set SECRET_KEY and ADMIN_PASSWORD at minimum.
```

### 2.2 Bring it up

```powershell
docker compose up -d --build
```

Watch the tunnel pick a URL:

```powershell
docker compose logs cloudflared --follow
```

You'll see a line like:

```
Your quick Tunnel has been created! Visit it at (it may take some time to be reachable):
https://meaningful-words-foo.trycloudflare.com
```

### 2.3 Wire the public URL back into `.env`

Edit `.env`:

```
PHISH_HOST=meaningful-words-foo.trycloudflare.com
PHISH_PORT=443
PHISH_SCHEME=https
```

Reload cybersense so new lure links use the tunnel URL:

```powershell
docker compose restart cybersense
```

### 2.4 Verify

```powershell
# Local admin (basic auth):
Start-Process "https://meaningful-words-foo.trycloudflare.com/admin/"

# Health:
docker compose ps
docker compose logs cybersense --tail 30
```

---

## 3. Named-tunnel mode (production — stable URL)

For real campaigns you want the URL to be stable. This needs ~30 minutes one
time, then the URL never changes.

### 3.1 Sign in to Cloudflare and add your look-alike domain

1. Create a free Cloudflare account.
2. Add `your-org-portal.example.com` (or whichever look-alike domain {your organisation} owns).
3. Update the domain's nameservers at your registrar to the two Cloudflare gives you.
4. Wait for the zone to be **Active** in Cloudflare.

### 3.2 Create a named tunnel via Cloudflare Zero Trust

1. Cloudflare dashboard → **Zero Trust** → **Networks** → **Tunnels** → **Create a tunnel**
2. Tunnel type: **Cloudflared**
3. Name: `cybersense`
4. Choose Docker as the connector type. Cloudflare gives you a **token** — copy it.
5. On the next page, set up **Public Hostname**:
   - Subdomain: `portal`
   - Domain: `your-org-portal.example.com`
   - Type: `HTTP`
   - URL: `cybersense:5000`

### 3.3 Put the token into `.env`

```
CLOUDFLARE_TUNNEL_TOKEN=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

PHISH_HOST=portal.your-org-portal.example.com
PHISH_PORT=443
PHISH_SCHEME=https
```

### 3.4 Switch `docker-compose.yml` to named-tunnel mode

In `docker-compose.yml`, in the `cloudflared` service, comment out Mode A
and uncomment Mode B:

```yaml
# command: tunnel --no-autoupdate --url http://cybersense:5000    # Mode A
command: tunnel --no-autoupdate run --token ${CLOUDFLARE_TUNNEL_TOKEN}  # Mode B
```

### 3.5 Bring up

```powershell
docker compose up -d --build
docker compose logs -f
```

Visit `https://portal.your-org-portal.example.com/admin/` — same admin UI, stable URL
on a domain {your organisation} owns. Lure links in emails look completely legitimate.

---

## 4. Day-to-day operations

| Action | Command |
|---|---|
| Start | `docker compose up -d` |
| Stop (keeps data) | `docker compose down` |
| Stop + wipe data (deletes DB!) | `docker compose down -v` |
| Logs | `docker compose logs -f cybersense` |
| Update image after code change | `docker compose up -d --build` |
| Backup the DB | `docker run --rm -v cybersense_data:/data -v ${PWD}:/backup alpine tar czf /backup/cybersense-$(date +%F).tar.gz -C /data .` |
| Engage kill-switch | set `KILLSWITCH=1` in `.env`, then `docker compose restart cybersense` |
| Run db migrations manually | `docker compose exec cybersense flask db-migrate` |
| Re-seed templates | `docker compose exec cybersense python seed.py` |
| Open a shell in the container | `docker compose exec cybersense /bin/bash` |

---

## 5. Dev mode — local mail catcher (no real mail leaves the box)

```powershell
docker compose --profile dev up -d --build
```

Brings up an extra `smtp-catcher` container listening on `cybersense_smtp_catcher:2525`
inside the `cybersense_net` network. In the admin UI, create a Sending Profile
with:

| Field | Value |
|---|---|
| SMTP host | `smtp-catcher` |
| SMTP port | `2525` |
| STARTTLS | off |
| Username / password | blank |

Caught mail accumulates in `/app/instance/caught_mail/` inside the catcher
container — same `cybersense_data` volume. Inspect with:

```powershell
docker compose exec smtp-catcher ls -la /app/instance/caught_mail/
docker compose exec smtp-catcher cat /app/instance/caught_mail/<filename>.eml
```

---

## 6. What's mounted, what's not

| Path inside container | What's there | Persists? |
|---|---|---|
| `/app/cybersense/` | App code | No — baked into the image |
| `/app/instance/cybersense.sqlite` | DB (results, audit log, audit log) | **Yes** — volume `cybersense_data` |
| `/app/instance/caught_mail/` | `.eml` files from the dev catcher | Yes — same volume |
| `/app/instance/KILLSWITCH` | Kill-switch sentinel file | Yes — same volume |

The data volume is named `cybersense_data` — explicit name so backups and
restores are predictable. **`docker compose down -v` deletes it.** Use plain
`docker compose down` (no `-v`) to preserve.

---

## 7. Security posture inside the image

| Hardening | How |
|---|---|
| Non-root runtime | UID 10001, no shell account (`/sbin/nologin`) |
| Read-only-ish app dir | Only `/app/instance` is writable; everything else owned by root |
| Slim base image | `python:3.12-slim` — minimal attack surface |
| No build tooling at runtime | Multi-stage build leaves `build-essential` behind in stage 1 |
| Signals handled correctly | `tini` as PID 1 → graceful shutdown, no zombie processes |
| Healthcheck | curl against `/admin/` every 30s — Docker restarts on failure |

---

## 8. Common problems

| Symptom | Cause | Fix |
|---|---|---|
| `set SECRET_KEY in .env` on `up` | `.env` missing required secrets | Edit `.env` from `.env.example`; ensure `SECRET_KEY` and `ADMIN_PASSWORD` non-empty |
| 502 from tunnel URL | `cybersense` not healthy yet | `docker compose logs cybersense` — usually a DB migration hiccup; let healthcheck stabilise |
| Lure email links still point at `127.0.0.1` | `.env` `PHISH_HOST` not updated after tunnel came up | Edit `.env`, then `docker compose restart cybersense` |
| Tunnel URL changed after restart | Using quick-tunnel mode | Use named-tunnel (§3) for stable URLs |
| Admin login keeps failing | `ADMIN_PASSWORD` mismatch between `.env` and what you're typing | `docker compose restart cybersense` after `.env` edit; basic auth caches in browser — try a private window |
