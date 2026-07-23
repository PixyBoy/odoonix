#!/bin/sh
set -eu

REQUIRED_MODULES="base contacts sale_management"
REQUIRED_MODULES_CSV="base,contacts,sale_management"
ODOO_RUNTIME_CONFIG="/tmp/odoo-init.conf"

: "${ODOO_DB_HOST:=odoo-db}"
: "${ODOO_DB_PORT:=5432}"
: "${ODOO_DB_NAME:=odoo}"
: "${ODOO_DB_USER:=odoo}"
: "${ODOO_DB_PASSWORD:=odoo}"
: "${ODOO_ADMIN_PASSWORD:=admin}"

export PGPASSWORD="$ODOO_DB_PASSWORD"

log() {
    printf '%s\n' "$*"
}

write_runtime_config() {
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
}

psql_cmd() {
    psql \
        -h "$ODOO_DB_HOST" \
        -p "$ODOO_DB_PORT" \
        -U "$ODOO_DB_USER" \
        -d "$ODOO_DB_NAME" \
        -v ON_ERROR_STOP=1 \
        -At \
        "$@"
}

run_odoo_init() {
    modules="$1"
    log "Initializing Odoo modules: $modules"
    odoo \
        -c "$ODOO_RUNTIME_CONFIG" \
        -d "$ODOO_DB_NAME" \
        -i "$modules" \
        --without-demo=all \
        --stop-after-init \
        --no-http
}

write_runtime_config

log "Waiting for PostgreSQL at $ODOO_DB_HOST:$ODOO_DB_PORT/$ODOO_DB_NAME"
until pg_isready \
    -h "$ODOO_DB_HOST" \
    -p "$ODOO_DB_PORT" \
    -U "$ODOO_DB_USER" \
    -d "$ODOO_DB_NAME" >/dev/null 2>&1; do
    log "PostgreSQL is not ready yet"
    sleep 1
done

log "PostgreSQL is ready"

module_table_exists="$(psql_cmd -c "SELECT to_regclass('public.ir_module_module') IS NOT NULL;")"

if [ "$module_table_exists" != "t" ]; then
    run_odoo_init "$REQUIRED_MODULES_CSV"
else
    missing_modules=""
    for module in $REQUIRED_MODULES; do
        state="$(psql_cmd -c "SELECT COALESCE((SELECT state FROM ir_module_module WHERE name = '$module'), 'missing');")"
        if [ "$state" != "installed" ]; then
            if [ -z "$missing_modules" ]; then
                missing_modules="$module"
            else
                missing_modules="$missing_modules,$module"
            fi
        fi
    done

    if [ -n "$missing_modules" ]; then
        run_odoo_init "$missing_modules"
    else
        log "Required Odoo modules are already installed"
    fi
fi

for module in $REQUIRED_MODULES; do
    state="$(psql_cmd -c "SELECT COALESCE((SELECT state FROM ir_module_module WHERE name = '$module'), 'missing');")"
    if [ "$state" != "installed" ]; then
        log "Module $module is not installed; current state: $state"
        exit 1
    fi
done

log "Odoo initialization completed"
