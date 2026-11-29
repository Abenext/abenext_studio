# Deployment guide

> Status: **development only.** Abenext Studio is not deployed to staging or production. Nothing in this
> guide may be run against abenext.com, the shared bench or any client site without your explicit approval
> (D16, authorisation §8).

## Environments

| Environment | Purpose | Status |
|---|---|---|
| Development | Isolated Frappe v15 bench (`docs/development/setup.md`) | ✅ Running |
| Staging | Clean dedicated bench mirroring production versions; Elevate migration rehearsal | ⬜ Needs a server — will be proposed with cost before provisioning |
| Production | Dedicated clean bench for abenext.com (D10) | ⬜ After 1.7 and your approval |

## Release process (D16)

1. Tag a release on `main` (`vX.Y.Z`), update `CHANGELOG.md`.
2. On the target bench: `bench get-app` / `bench update --apps abenext_studio` (pull the tag).
3. `bench --site <site> migrate` — standard Frappe migrations and patches. (Studio benches use normal
   migrations; the `reload_doc` approach used on the shared bench is not used for Studio.)
4. `bench build --app abenext_studio`, then `bench restart`.
5. Run the smoke checks: `/studio` loads for a Studio user, guests are redirected, the boot API refuses guests.

## Backups and rollback

Take a site backup with files before every release (`bench --site <site> backup --with-files`). Roll back by
restoring the backup and checking out the previous tag.

## Published websites (from Milestone 1.4)

- **Where publications live:** private artifacts in `sites/<site>/private/studio/publications/<website>/<n>/`
  (never served directly) and public content-addressed files in `sites/<site>/public/files/studio/a/`. Both are
  included in `bench backup --with-files`; restoring a backup restores every retained publication.
- **nginx caching:** files under `/files/studio/a/` never change (their name is their SHA-256). Add, inside the site's
  server block:

  ```nginx
  location ^~ /files/studio/a/ {
      try_files $uri =404;
      add_header Cache-Control "public, max-age=31536000, immutable";
  }
  ```

  Published pages themselves are sent with `Cache-Control: no-cache` and an ETag, so a rollback shows immediately.
- **What the site serves:** a new website serves only its published pages, never `/`, until a Studio Administrator
  chooses "Studio pages and home page" on the Publish screen. Existing sites are never taken over by installing or
  publishing.
- **Scheduler:** the daily job `abenext_studio.engine.retention.daily` removes old publications (keeps the live one,
  pinned ones, the last 20 and the last 90 days) and unreferenced public files. The site scheduler must be enabled.
- **Rolling back the app** (restoring an older app version) doesn't change any publication: they are pre-rendered.
  Rolling back the *live website* is done from the Publish screen and needs no deployment.
