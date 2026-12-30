# Deployment guide

> No production server runs Abenext Studio yet; the owner decides where and when. Nothing here may be run against
> abenext.com, a shared bench or a client's site without the owner's approval. The owner runs production commands.

| To… | Read |
|---|---|
| Update a site that already has Studio | [`upgrade.md`](upgrade.md) |
| Set up a separate bench for client websites | [`hosting-guide.md`](hosting-guide.md) |
| Connect a customer's own domain | [`own-domain.md`](own-domain.md) |
| Take a client's website live | [`client-launch-checklist.md`](client-launch-checklist.md) |
| Let software houses create websites for their clients | [`accounts.md`](accounts.md) |
| Keep spare sites, domains and updates going without commands | [`server-helper.md`](server-helper.md) |

## Making a release

1. All server, shell and browser checks pass (`docs/development/testing.md`), also on a brand-new site.
2. Rehearse the update on a test site made with the **oldest version still in use** (`upgrade.md`).
3. Move the "Unreleased" notes in `CHANGELOG.md` under the new version, and change `__version__`.
4. Merge to `main` and tag it `vX.Y.Z`. Benches run a tag, never a working branch.
5. Update the owner's own bench first, use it for a few days, then client benches.

## How published websites are stored

- **Pages** are finished files in `sites/<site>/private/files/studio/publications/<website>/<n>/`. They're never served
  directly: Studio checks each file's checksum before sending it.
- **Styles, scripts and pictures** are in `sites/<site>/public/files/studio/a/`. Their name is their checksum, so a
  file never changes.
- `bench backup --with-files` holds both. Restoring one brings back every kept publication (tested on a second site).
  **Backups made before the update of 22 Dec 2026 don't contain publications or picture sizes** (R67): update first,
  then make a new backup.
- A daily job removes old publications. It keeps the live one, pinned ones, the last 20 and the last 90 days.
- Updating or downgrading the app never changes a published page. To go back to an earlier *website*, use Restore on
  the Publish screen; no deployment is needed.
