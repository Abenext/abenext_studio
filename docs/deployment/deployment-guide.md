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
