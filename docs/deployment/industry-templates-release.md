# Releasing the industry templates

Nothing here has been run on a live system. The owner runs every command, one at a time. Back up first.

## 1. Merge (GitHub)

Merge the pull requests in this order, each only when its checks are green: #26, #27, #28, #29, #30, #31, #32, #33,
#34, #35, then the audit. Use **Create a merge commit**, not squash: each branch contains the one before.

Merging doesn't release anything: the templates stay concepts.

## 2. Release (a separate pull request, after the owner's yes)

In the `manifest.json` of every template being released: `"status": "production"` and `"version": "1.0.0"`. Update
the changelog, wait for CI, merge and tag the version. A few templates can go first. The Help Center
(`abenext_website`, `help_content/studio/`) lists released templates only, so update it at the same time.

Don't deploy between steps 1 and 2: customers would see templates they can't use.

## 3. Deploy

Try it on one test site first. Follow [upgrade.md](upgrade.md) from "Back up" to "Check". For this release:

- No DocType, patch or hook changes.
- Write down the commit you're on. That's the version to go back to.
- Published websites keep their pages as they are. The ticker and heading fixes reach a website when it's next published.

Then check:

1. `/studio` > Templates lists the released templates with pictures.
2. Preview one of them. On the test site, create a website from it, change the heading and publish.
3. Open one customer's published website and its Studio editor.
4. The error log has no new Studio entries.

## 4. Going back

**One template is faulty:** set its status back to `concept`, merge and deploy. Nobody can choose it any more, and
websites already made from it keep working.

**The whole update is faulty:** check out the commit you wrote down, build and restart, as in "Going back" in
[upgrade.md](upgrade.md). There were no database changes, so **don't restore the database** for this release: that would
delete enquiries received since. Websites made from a new template in the meantime stay online; check that their editor
still opens.
