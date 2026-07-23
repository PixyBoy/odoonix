#!/bin/sh
set -eu

: "${ODOO_DB_HOST:=odoo-db}"
: "${ODOO_DB_PORT:=5432}"
: "${ODOO_DB_NAME:=odoo}"
: "${ODOO_DB_USER:=odoo}"
: "${ODOO_DB_PASSWORD:=odoo}"
: "${ODOO_ADMIN_PASSWORD:=admin}"

ODOO_RUNTIME_CONFIG="/tmp/odoo.conf"

cat >"$ODOO_RUNTIME_CONFIG" <<EOF
[options]
admin_passwd = $ODOO_ADMIN_PASSWORD
db_host = $ODOO_DB_HOST
db_port = $ODOO_DB_PORT
db_user = $ODOO_DB_USER
db_password = $ODOO_DB_PASSWORD
db_name = $ODOO_DB_NAME
addons_path = /usr/lib/python3/dist-packages/odoo/addons,/mnt/extra-addons
data_dir = /var/lib/odoo
http_interface = 0.0.0.0
http_port = 8069
proxy_mode = False
list_db = True
dbfilter = .*
logfile =
without_demo = all
EOF

exec /usr/bin/odoo -c "$ODOO_RUNTIME_CONFIG"
