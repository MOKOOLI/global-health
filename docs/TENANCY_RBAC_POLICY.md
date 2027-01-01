# Organization RBAC and API-key scope policy foundation

**Status: policy primitives and tests only. No tenant persistence, authentication integration, or production isolation is implemented.**

## Role ceilings

| Capability | Owner | Admin | Analyst | Viewer |
|---|---:|---:|---:|---:|
| Read organization/workspace/data/reports | Yes | Yes | Limited | Read only |
| Update organization | Yes | Yes | No | No |
| Invite/manage members | Yes | Yes | No | No |
| Create/revoke API keys | Yes | Yes | No | No |
| Create/update workspace | Yes | Yes | Yes | No |
| Create/update reports | Yes | Yes | Yes | No |
| Delete organization/workspace/reports | Yes | Workspace/reports only | No | No |
| Create exports | Yes | Yes | Yes | No |

The matrix is a proposed least-privilege policy baseline, not a customer-facing contract. Role permissions are ceilings; an API key can only narrow the member's permissions.

## Policy evaluation order

The pure `app.tenancy.authorize` policy checks:
1. An authenticated principal exists.
2. The membership is active and has a recognized role.
3. The required scope is well-formed.
4. The server-loaded resource organization matches the principal's organization.
5. The role grants the requested operation.
6. If the request uses an API key, that key's scopes also grant the operation.

Every failure is deny-by-default and returns a stable reason code. The caller must resolve the resource's organization from trusted server-side data; never authorize against a tenant ID supplied only by the client.

## API-key scope rules

Scopes use `resource:action`, for example `reports:read`, `reports:create`, or `keys:revoke`.
Resource wildcards (`reports:*`) are recognized by the policy evaluator but are not issued by
`allowed_key_scopes` yet. Global wildcards are rejected. Scope issuance cannot exceed the role's
permission ceiling. An empty scope set denies all scoped actions; `None` represents a human
session without API-key restrictions.

## Important limitations

- No organization or membership tables have been added.
- Existing API keys still have only the existing owner and tier fields; no key scopes are persisted.
- Existing HTTP routes do not call this policy module yet.
- No tenant-owned data resources or tenant isolation guarantees are claimed.
- No database migration, production write, Neon connection, or hosted dependency is included.

## Required gates before integration

1. Define organization, membership, invitation, key-identity, and audit-event data models.
2. Design migrations and backfill existing operator-issued keys to a reviewed organization owner.
3. Resolve organization identity from authenticated membership/key records only.
4. Add route-by-route policy enforcement and exhaustive cross-tenant negative tests.
5. Add key scope persistence, rotation, revocation and cache invalidation tests.
6. Run disposable SQLite and CI PostgreSQL tests; perform security review before enabling any tenant-facing route.
7. Keep current single-tenant/open API behavior stable until the new authorization path is explicitly enabled and tested.
