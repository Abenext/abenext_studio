# A separate bench for client websites

Client websites run on their own bench, away from abenext.com, the licensing server and clients' ERP sites. One
client is one site on this bench.

**What has been tested:** the bench, site and Studio steps; the generated nginx configuration with gunicorn; the
caching rule; redirects, sitemap and robots.txt behind nginx; backup and restore. **Not tested yet:** supervisor on a
real server and the certificate commands. Do the first set-up with a test domain.

## 1. Before you start

- Ubuntu 22.04 or 24.04 with MariaDB 10.6 or later, Redis, Node 18 or later, Python 3.10 or 3.11, nginx and supervisor.
- If other benches run on the server, create this one **next to them, in the same parent folder**. `bench init` looks
  there and picks free ports by itself.
- Access to the private repository `Abenext/abenext_studio`: a read-only token or deploy key.

## 2. The bench

```bash
cd ~
bench init --frappe-branch version-15 studio-bench
cd studio-bench
bench get-app --branch <version> https://github.com/Abenext/abenext_studio.git
bench config dns_multitenant on
grep -E 'port|redis' sites/common_site_config.json     # compare with the other benches: no port twice
```

## 3. nginx and supervisor

```bash
bench setup supervisor
bench setup nginx
sudo ln -s ~/studio-bench/config/supervisor.conf /etc/supervisor/conf.d/studio-bench.conf
sudo ln -s ~/studio-bench/config/nginx.conf /etc/nginx/conf.d/studio-bench.conf
sudo nginx -t
```

- `sudo nginx -t` must succeed **before** any reload: a mistake here would affect every site on the server.
- `unknown log format "main"` means this nginx has no such format. Run
  `bench setup nginx --log_format combined` and test again.
- nginx must be able to read the bench folder. If styles give 403, run `chmod o+x ~`.

```bash
sudo supervisorctl reread && sudo supervisorctl update
sudo systemctl reload nginx
```

## 4. A client's site

Name the site after its domain.

```bash
bench new-site <domain> --install-app abenext_studio
bench --site <domain> enable-scheduler
bench setup add-domain www.<domain> --site <domain>
bench setup nginx && sudo nginx -t && sudo systemctl reload nginx
sudo -H bench setup lets-encrypt <domain>
sudo -H bench setup lets-encrypt <domain> --custom-domain www.<domain>
```

Point the domain at the server first. **Check domain** on Studio's Publish screen shows the DNS records to add.

## 5. Long caching for published files (recommended)

Add this inside the site's `server` block, above `location /assets`:

```nginx
location ^~ /files/studio/a/ {
    try_files /<domain>/public$uri =404;
    add_header Cache-Control "public, max-age=31536000, immutable";
    add_header X-Content-Type-Options nosniff;
}
```

- The path must contain the site's folder, exactly as above. With `try_files $uri` every style and script gives 404.
- `bench setup nginx` writes the file again without this rule. Add it back each time, then run `sudo nginx -t`.
- Websites work without the rule; returning visitors only load a little more.

## 6. Backups

```bash
bench --site <domain> backup --with-files
```

Schedule it daily for every site and copy the files **off the server**. The `site_config_backup.json` contains the
site's encryption key: without it, stored passwords can't be read after a restore. Try one restore on a test site
before the first client goes live.

## 7. Limits to know

- One website per site.
- `/about` and `/contact`: Studio may use both (R74). Frappe's own pages show there until a Studio page with that
  address is published. If another installed app serves one of them, that app keeps it and Studio offers a
  different address.
- Publishing runs inside the web request. nginx and gunicorn stop requests after 120 seconds.
