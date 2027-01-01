# The server helper

With the helper, nobody types a command after the one-time setup. It keeps spare sites ready, connects customers' own domains with HTTPS, and updates Studio on every website when you press **Update all websites**. Decisions: R105.

**What has been tested** (30 Dec 2026, in the development workspace):
- The helper made spare sites as root, through the bench user, with the database password read from its own file.
- The domain steps and the update ran with nginx, certbot and supervisor simulated: 12 checks, including refused names and folders, and undoing a failed certificate.

**Not tested:** a public server, real nginx or certbot, a systemd timer, an update from GitHub.

## How it is kept safe

- **Websites never run the helper and can't reach it.** They only leave a request in their own database (a domain) or on the sign-up desk (an update).
- **It runs as root, from a systemd timer, every minute.** It runs one job at a time and imports nothing from Frappe.
- **It runs only fixed commands as root:**
  - `nginx -t`;
  - `systemctl reload nginx`;
  - `certbot certonly --webroot …`, with names and a folder it has checked itself;
  - `supervisorctl signal HUP` and `supervisorctl restart` for the bench's own groups.

  Everything else runs as the bench user.
- **The database root password** is in a file that only root can read. It is passed to the spare-site step through a pipe and never stored in a site.
- **nginx is reloaded only after `nginx -t` passes.** If a step fails, the site's settings are put back and nginx is reloaded with what was there before.
- **Every step is logged:** in **Studio Helper Log** on the desk, and on the Customers screen.

## 1. Before you start

- A bench for customers' websites ([`hosting-guide.md`](hosting-guide.md)) with sign-ups set up ([`self-service.md`](self-service.md)).
- `certbot` installed. On Ubuntu: `sudo apt install certbot`.
- The bench user's login shell finds `bench`, `yarn` and `node`. Check with `sudo runuser -l frappe -c 'bench --version && yarn --version'`.

## 2. Files

As root:

```bash
sudo install -m 755 /home/frappe/studio-bench/apps/abenext_studio/abenext_studio/host_helper.py /usr/local/sbin/abenext-studio-helper
sudo mkdir -p /etc/abenext-studio
sudo nano /etc/abenext-studio/helper.json
sudo sh -c 'umask 077 && printf "%s\n" "<the MariaDB root password>" > /etc/abenext-studio/db-root-password'
```

`helper.json`:

```json
{
  "bench": "/home/frappe/studio-bench",
  "desk": "start.sites.example.com",
  "user": "frappe",
  "email": "certificates@example.com",
  "studio_ref": "main",
  "web": "studio-bench-web:",
  "workers": "studio-bench-workers:",
  "password_file": "/etc/abenext-studio/db-root-password"
}
```

- `web` and `workers` are the bench's supervisor groups. `sudo supervisorctl status` lists them.
- `studio_ref` is the branch or release tag that **Update all websites** installs, for example `v0.2.0`.
- `email` is where Let's Encrypt warns about certificates.

## 3. The timer

`/etc/systemd/system/abenext-studio-helper.service`:

```ini
[Unit]
Description=Abenext Studio server helper
After=network-online.target mariadb.service

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/sbin/abenext-studio-helper
TimeoutStartSec=1800
```

`/etc/systemd/system/abenext-studio-helper.timer`:

```ini
[Unit]
Description=Run the Abenext Studio server helper every minute

[Timer]
OnBootSec=2min
OnUnitActiveSec=1min

[Install]
WantedBy=timers.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now abenext-studio-helper.timer
bench --site start.sites.example.com set-config studio_helper 1 --parse
```

The last line tells the Customers screen that the helper is there. It then shows **Update all websites** and the helper's log, instead of commands.

## 4. Check it

```bash
sudo /usr/local/sbin/abenext-studio-helper        # one run by hand; prints each step
sudo journalctl -u abenext-studio-helper -n 50    # what the timer's runs said
```

Spare sites appear as `spare-…` folders within a few minutes. **Spare sites to keep ready** is in Studio Sign-up Settings (5 by default).

## What it does on its own

| When | It does |
|---|---|
| Fewer spare sites than the setting | Makes new ones, up to 5 a run |
| A website's own domain points here (DNS checked again) | Adds it to the site, gets the certificate, makes it the website's address, reloads nginx |
| You press **Update all websites** | Installs `studio_ref`, builds once, updates every site (spares too), then reloads the web workers one by one |
| An unpaid account's websites reach their date, or a removed website its 30 days (R107; checked again on the desk) | Drops the database and its user (root password through a pipe), removes the site folder and its certificates, reloads nginx. At most 5 a run |
| A certificate is due | certbot's own timer renews it; the reload is part of the certificate |

## Turning it off

```bash
sudo systemctl disable --now abenext-studio-helper.timer
bench --site start.sites.example.com set-config studio_helper 0 --parse
```

Websites aren't affected. The Customers screen shows the commands again.
