# Customers create their own website

A customer signs up, confirms their email, gets your approval if you want that, enters an activation code from their
abenext.com account and has a website of their own a few seconds later. **It's off until you set it up**, and it works
only on the one site you choose for it (the "sign-up site").

**What has been tested** (24 Dec 2026, in the development workspace): the whole journey over nginx with HTTPS and
gunicorn, a real licensing server, and emails to a stand-in mail server. **Not tested:** a public server, a real
wildcard certificate, a real mail account, supervisor.

## How it works

- Making a site takes about half a minute and the database's root password. So you make a few empty **spare sites**
  in advance. A sign-up only gives one of them the customer's address. The root password is never stored.
- Every customer has a Frappe site, database and files of their own. They are Studio Administrator there, not System
  Manager.
- Trials, prices and payment stay on abenext.com. The code is made for exactly the customer's address.

## 1. Before you start

- A bench for client websites ([`hosting-guide.md`](hosting-guide.md), steps 1 to 3). Not the bench of abenext.com or
  of clients' ERP sites.
- A domain for the addresses, for example `sites.example.com`, with a DNS record for `*.sites.example.com` that points
  to this server.
- A certificate for `*.sites.example.com`. It needs a DNS check, so ask your DNS provider how certbot can renew it by
  itself; a certificate made by hand must be renewed by hand every three months.
- An outgoing mail account for the whole bench, in `sites/common_site_config.json` (`mail_server`, `mail_port`,
  `use_tls`, `mail_login`, `mail_password`, `auto_email_id`). Customers' sites use it too, for forgotten passwords and
  enquiries.
- A Studio plan on abenext.com, with a trial if you offer one.
- A privacy policy on your website.

## 2. The sign-up site

```bash
cd ~/studio-bench
bench new-site start.sites.example.com --install-app abenext_studio
bench --site start.sites.example.com set-config studio_signup_desk 1 --parse
bench --site start.sites.example.com set-config host_name https://start.sites.example.com
bench --site start.sites.example.com set-config ssl_certificate /etc/letsencrypt/live/sites.example.com/fullchain.pem
bench --site start.sites.example.com set-config ssl_certificate_key /etc/letsencrypt/live/sites.example.com/privkey.pem
bench --site start.sites.example.com enable-scheduler
```

## 3. nginx

Copy [`self-service.nginx.conf`](self-service.nginx.conf) to `/etc/nginx/conf.d/studio-self-service.conf` and replace
the names listed at its top. Then:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

`sudo nginx -t` must succeed **before** the reload. New customers need no further change to nginx.

## 4. Spare sites

```bash
bench --site start.sites.example.com execute abenext_studio.signup.prepare --kwargs "{'count': 5}"
```

It asks for the database's root password. If none are left when a customer arrives, they're told to come back, their
code isn't used, and you get an email.

## 5. Open it

In Desk on the sign-up site, open **Studio Sign-up Settings**. It lists what's still missing. The page for customers is
`https://start.sites.example.com/studio-signup`. Requests are in **Studio Sign-up**, with **Approve** and **Decline**.

Go through it once yourself before you link to it.

## 6. Afterwards

- **See all websites:** open Studio on the sign-up site, then **Customers**. You need the roles System Manager and a Studio
  one (Administrator has both). It shows licences that end, websites nobody uses, domains that wait
  for you and sites that aren't updated, and you can approve requests there. Studio looks at every site once a day, and
  when you press **Look again**. It needs the bench's background workers.
- **See how it stands in the terminal:** `bench --site start.sites.example.com execute abenext_studio.signup.status`
- **After updating Studio's code**, update every site, spare ones included. This is for a bench where every site has
  Studio:

```bash
for f in sites/*/site_config.json; do bench --site "$(basename "$(dirname "$f")")" execute abenext_studio.upgrade.run; done
```

- **Backups** must include the new customers' sites: `bench --site all backup --with-files`, copied off the server.
- **A customer's own domain:** [`own-domain.md`](own-domain.md).
- **Close it:** untick **Accept new customers**. Existing websites aren't affected.
- Studio never deletes a customer's site. Requests that were never confirmed are deleted after 7 days, declined and
  unused ones after 30.
