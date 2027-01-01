# PostgreSQL audit-store privilege hardening

The application-level hash chain detects accidental or unauthorized row changes when verified, but it is not a substitute for database permissions. A database superuser or table owner can still alter the evidence.

## Required role separation

Use a dedicated migration/owner role for schema changes and a separate runtime role for the API. The runtime role must not own either audit table, be a superuser, or inherit membership in the owner role.

Apply grants as the migration/owner role after migration `0002_audit_store`:

```sql
REVOKE ALL PRIVILEGES ON TABLE audit_log_event FROM PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE audit_chain_head FROM PUBLIC;

-- Replace global_health_runtime with the dedicated least-privilege API role.
GRANT SELECT, INSERT ON TABLE audit_log_event TO global_health_runtime;
GRANT SELECT, INSERT, UPDATE ON TABLE audit_chain_head TO global_health_runtime;
REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER
  ON TABLE audit_log_event FROM global_health_runtime;
REVOKE DELETE, TRUNCATE, REFERENCES, TRIGGER
  ON TABLE audit_chain_head FROM global_health_runtime;
```

`audit_chain_head` must remain updateable by the runtime role because each append advances its sequence and hash. `audit_log_event` is insert-only for the runtime role. Do not grant the runtime role ownership, schema CREATE, or membership in the migration role.

## Verify effective privileges

Run as an administrative operator after applying the grants:

```sql
SELECT
  has_table_privilege('global_health_runtime', 'audit_log_event', 'SELECT') AS event_select,
  has_table_privilege('global_health_runtime', 'audit_log_event', 'INSERT') AS event_insert,
  has_table_privilege('global_health_runtime', 'audit_log_event', 'UPDATE') AS event_update,
  has_table_privilege('global_health_runtime', 'audit_log_event', 'DELETE') AS event_delete,
  has_table_privilege('global_health_runtime', 'audit_chain_head', 'UPDATE') AS head_update,
  has_table_privilege('global_health_runtime', 'audit_chain_head', 'DELETE') AS head_delete;
```

Expected: event SELECT/INSERT and head UPDATE are true; event UPDATE/DELETE and head DELETE are false. Also inspect role memberships and table ownership; `has_table_privilege` alone does not prove the role cannot inherit broader privileges or act as an owner.

## Operational safeguards

- Keep database credentials out of source control and CI logs.
- Apply grants only after confirming the exact production role/table names with the database operator. This documentation does not execute SQL or change any hosted database.
- Keep backups and test restores independent of the live database.
- Verify the persisted chain after restore and before reopening write traffic.
- Use an independently controlled backup/replica or external checkpoint if tamper evidence against a database administrator is required. A hash chain stored only in the same database cannot provide that guarantee.
