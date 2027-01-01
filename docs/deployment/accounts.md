# Accounts for several websites (software houses)

A software house signs up once, enters its activation code once, and creates websites for its clients in the Studio console. It never runs a command. Plans decide how many websites (Single, 5, Unlimited) and how much storage each one has. Decisions: R104.

**What has been tested** (30 Dec 2026, in the development workspace):
- The whole journey with a real licensing server and real sites.
- Sign-up and activation; creating two websites in a few seconds each; the plan's limit refusing a third.
- Removing one, which made it view-only on the licensing server; the place used again.
- Opening Studio on a website with a one-time link (a second use was refused).
- The plan's storage on the website; the client's domain asked for.

**Not tested:** a public server, real email, the abenext.com portal link.

## 1. On abenext.com (the licensing server)

Needs `abenext_server` with "one licence covers several websites" (pull request `studio-websites`).

1. **Plans.** In **Abenext Product Plan**, for product Abenext Studio, one plan per package:
   - **Websites per licence**: 1, 5, or 0 for unlimited;
   - **Storage per website (MB)**;
   - price and trial as for other plans.
2. **Unlimited plans.** On a single licence, **Websites allowed (override)** sets a fair-use cap, or raises the plan's number for that customer.
3. **Licences.** Create them as now: by checkout, or by hand in Desk with **Create Activation Code**. Leave the code's site empty; the account binds it to its own address.
4. **Portal link.** In **Abenext Portal Settings**, set **Studio console address**, for example `https://start.sites.example.com/studio-account`. Studio licences in the portal then show "x of y websites" and a link to the console. The websites' own licences aren't listed one by one.

## 2. On the sign-up desk

In **Studio Sign-up Settings**, tick **Customers get an account for several websites**. Leave **An activation code is needed** ticked.

- Sign-ups then create an account, not a website.
- Existing websites and requests aren't affected.
- Untick it to go back to one website per sign-up.

With the server helper ([`server-helper.md`](server-helper.md)), spare sites and clients' domains need nothing from you.

## One login from abenext.com (R109)

Set the same secret on both sites, typed on the server (never pasted in chat):

```bash
SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))")
cd ~/studio-bench && bench --site start.sites.abenext.com set-config studio_handoff_secret "$SECRET"
cd ~/abenext-bench && bench --site abenext.com set-config studio_handoff_secret "$SECRET"
unset SECRET
```

Then **Open Studio console** in the customer's Abenext account signs them straight in. Without the secret, the portal falls back to the old link and activation code.

## What the software house sees

1. **Sign up** at `/studio-signup`: business, an account name, name and email, then the link in the email.
2. **Open the account:** enter the activation code once, then set a password.
3. **The console, `/studio-account`:**
   - **plan:** websites used of allowed, storage per website, licence state;
   - **each website:** **Open Studio** (signs them in there, no second password), **View website** and **Remove**;
   - **New website:** the client's name, an address under your domain, and the client's own domain if they have one.

   A website works at its address straight away. A client without a domain keeps that address.
4. **Inside Studio on each website,** they're Studio Administrator. They can invite their client as an editor (Access & roles).

## Rules worth knowing

- **One website is one Frappe site**, with its own data, backups and licence. The account's licence only decides how many there may be.
- **Remove frees the place.** Studio on that website becomes view-only. The site stays for 30 days (its address stays taken), then the server helper deletes it (R107).
- **When the account stops paying (R107):** during abenext.com's grace period (set **Grace days** on the Abenext Studio product to 30) everything works. The day after, if the licence expired, every website shows a paused page; 30 days later (**Keep days** in Studio Sign-up Settings) the server helper deletes the websites and their data and closes the account. The owner gets emails before each step. Renewing before deletion brings everything back by itself. A licence that Abenext paused, suspended or withdrew only makes the websites view-only (R44); it never starts this clock.
- **Deleting a test website or account.** On the Customers screen, **Delete website** or **Delete account** (type the address to confirm). The server helper deletes it within a minute, even when the pause-then-delete rule is off. The customer gets no email. Nothing is kept.
- **Hold.** On the Customers screen, **Accounts that stopped paying** lists these accounts with their dates. **Hold** stops pausing and deleting while you talk to the customer; releasing it starts the 30 days again. To switch the whole rule off, untick **Pause, then delete…** in Studio Sign-up Settings.
- **Suspending an account** (**Status** on its record in Desk) stops the console from creating, opening or removing websites. The websites themselves stay as they are.
