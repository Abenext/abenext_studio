# Connect a customer's own domain

The customer asks for the domain in Studio and sets the DNS records it shows. When the DNS is right, you run **one
command**. It makes the certificate, tells nginx, and makes the domain the website's main address.

**What has been tested** (24 Dec 2026, in the development workspace): the whole way with real nginx, bench and certbot
and a stand-in for Let's Encrypt, including renewing, adding `www` later and disconnecting. The other address of the
site answered every time while a domain was being connected. **Not tested:** Let's Encrypt itself, a public server.

## Once per server

- The bench serves its sites through nginx (`bench setup production`) and chooses them by name
  (`bench config dns_multitenant on`).
- `certbot` is installed, and the bench's user may use `sudo`.
- To get an email when a domain is ready, and for Let's Encrypt's warnings, add your address to
  `sites/common_site_config.json`:

```json
"studio_host_email": "you@example.com"
```

- Studio finds the server's address through the site's name. If a proxy hides it, enter it in **Studio → Settings →
  Server addresses** on that site.

## What the customer does

**Publish & domains → Connect your domain**: enter the domain, copy the records to the domain provider. Studio looks
every hour and shows what's still missing. A proxy (Cloudflare's orange cloud) must be off until it's connected.

## What you do

See who is waiting, on all sites of the bench:

```bash
bench --site <any site with Studio> execute abenext_studio.domain.requests
```

**Check that the domain really belongs to that customer.** Then:

```bash
bench --site <any site with Studio> execute abenext_studio.domain.connect --kwargs "{'domain': 'example.com'}"
```

- It may ask for your sudo password.
- By running it you accept Let's Encrypt's terms for this server.
- nginx is only reloaded after `nginx -t` succeeds. If a step fails, the site and nginx are put back as they were, and
  the last lines say what was wrong.
- `www.example.com` is included if it points here too. If it's set up later, run the same command again.
- It writes the bench's nginx file again (`bench setup nginx`). If you added the caching rule from
  [`hosting-guide.md`](hosting-guide.md), step 5, add it back.

The customer then publishes once more, so search engines learn the new address. The first address keeps working.

## Renewing

certbot renews certificates by itself and reloads nginx, if its timer runs. Check once per server:

```bash
systemctl list-timers | grep certbot
sudo certbot renew --dry-run
```

## Undo

```bash
bench --site <any site with Studio> execute abenext_studio.domain.disconnect --kwargs "{'domain': 'example.com'}"
```
