# Development setup

A clean, isolated Frappe v15 bench for Abenext Studio. Never use the shared production bench (D16).

## Versions used

| Component | Version |
|---|---|
| OS | Ubuntu 24.04 |
| Python | 3.11 (installed with `uv python install 3.11`) |
| Node | 22, Yarn 1.22 |
| MariaDB | 10.11 |
| Redis | 7 |
| bench CLI | 5.31 |
| Frappe | version-15 branch (15.128.0 at 1.1) |

## 1. System packages

```bash
sudo apt-get update
sudo apt-get install -y git mariadb-server mariadb-client libmariadb-dev pkg-config redis-server \
  xvfb libfontconfig wkhtmltopdf
pip install --user uv   # or: curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.11
uv tool install --python 3.11 frappe-bench
```

MariaDB character set (`/etc/mysql/mariadb.conf.d/99-frappe.cnf`):

```ini
[mysqld]
character-set-client-handshake = FALSE
character-set-server = utf8mb4
collation-server = utf8mb4_unicode_ci
[mysql]
default-character-set = utf8mb4
```

Set a root password for MariaDB (`ALTER USER 'root'@'localhost' IDENTIFIED VIA mysql_native_password USING PASSWORD('...')`).
Use a non-root Linux user (here `frappe`) for the bench.

## 2. Bench and site

```bash
mkdir -p /opt/studio && cd /opt/studio
bench init --frappe-branch version-15 --python "$(uv python find 3.11)" studio-bench
cd studio-bench
bench new-site studio.localhost --admin-password <admin-password> --mariadb-root-password <root-password>
bench --site studio.localhost set-config developer_mode 1
bench --site studio.localhost set-config allow_tests true
bench use studio.localhost
```

If `yarn install` fails with `403` from `codeload.github.com` (restricted networks only), vendor the dependency:

```bash
git clone https://github.com/frappe/air-datepicker.git /opt/studio/vendor/air-datepicker
cd /opt/studio/vendor/air-datepicker && git checkout ed37b94d95c68d8544357e330be0c89d044a3eea
cd /opt/studio/studio-bench/apps/frappe
sed -i 's#"air-datepicker": "github:frappe/air-datepicker"#"air-datepicker": "file:/opt/studio/vendor/air-datepicker"#' package.json
# remove the air-datepicker block from yarn.lock, then:
yarn install --check-files && git update-index --assume-unchanged package.json yarn.lock
```

## 3. The app

```bash
cd /opt/studio/studio-bench
bench get-app <repo-url-or-path> --branch main     # or clone into apps/ and: uv pip install -e apps/abenext_studio --python env/bin/python
bench --site studio.localhost install-app abenext_studio
bench build --app abenext_studio                    # builds the /studio shell (frontend/ -> public/studio)
bench start                                          # or: bench serve --port 8000 plus redis
```

Open http://studio.localhost:8000/studio (log in as Administrator). If you add the app to `sites/apps.txt` by
hand, run `bench --site all clear-cache` before `install-app` (known issue K3).

### Shell development with hot reload

```bash
cd apps/abenext_studio/frontend
yarn dev        # http://localhost:8080/studio/ with API calls proxied to :8000
```

The production entry is always `/studio` served by Frappe; `yarn dev` is for UI work only.

## 4. Test users (development sites only)

```bash
python3 apps/abenext_studio/e2e/seed_users.py   # STUDIO_BASE / STUDIO_HOST / STUDIO_ADMIN_PASSWORD env vars
```

Creates a Content Editor, a Website Designer + Publisher and a user with no Studio role (password in the script;
development use only).

## 5. Pushing the delivered git bundle to GitHub

```bash
git clone abenext_studio.bundle abenext_studio && cd abenext_studio
git remote set-url origin git@github.com:Abenext/abenext_studio.git
git push -u origin main
```
