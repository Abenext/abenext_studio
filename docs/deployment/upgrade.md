# Updating a site to a new Studio version

`abenext_studio.upgrade.run` replaces `bench migrate` for Studio. It updates Studio's own DocTypes, patches, roles,
collections, scheduled jobs and workspace, and touches no other app. It's safe to run twice. Published pages stay as
they are and stay online.

## 1. Back up

```bash
cd <bench>
bench --site <site> backup --with-files
git -C apps/abenext_studio log -1 --format=%H      # write this down: it's the version to go back to
git -C apps/abenext_studio status --short          # must print nothing
```

If the last command lists files, stop: someone changed the app on this bench.

## 2. Get the new version

```bash
cd <bench>/apps/abenext_studio
git fetch upstream tag <version> && git checkout <version>
cd <bench>
bench build --app abenext_studio
```

`upstream` is the name bench gives the repository; `git remote` shows it.

## 3. Update every site that has Studio, then restart

```bash
bench --site <site> execute abenext_studio.upgrade.run
sudo supervisorctl signal HUP <bench-name>-web:<bench-name>-frappe-web    # production
sudo supervisorctl restart <bench-name>-workers:                           # production
```

On a development bench, press Ctrl+C in the `bench start` window and start it again. All sites on a bench share the
app's code, so update them one straight after the other. Studio's screens may show errors on a site until its own
`upgrade.run` has finished; published pages keep working.

## 4. Check

```bash
bench --site <site> execute abenext_studio.upgrade.readiness
```

The first line must say `OK   Site matches the installed Studio code`. Then open `/studio` and one published page.

**First update to a version with licensing:** a site without a licence becomes view-only (its published pages stay
online). Have an activation code ready and enter it on Studio's Licence page straight after step 3.

## Going back

```bash
cd <bench>/apps/abenext_studio && git checkout <the version written down>
cd <bench> && bench build --app abenext_studio
bench --site <site> restore <database.sql.gz> --with-public-files <files.tar> --with-private-files <private-files.tar>
```

Then restart as in step 3. Restoring also undoes everything saved since the backup, **including new enquiries**, so
export those first.

## Never

- Don't run `bench migrate` or `bench update` on a bench with other apps' sites: they change every app.
- Don't reload or force-sync Studio's workspace on a developer-mode site: Frappe deletes its file from the app
  (known issue K35). `upgrade.run` skips it there.
- Don't run Studio's tests on a site whose website you want to keep.
