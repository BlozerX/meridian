# Security model

## Enforced controls

- Argon2id hashes, JWT HS256 tokens with audience and two-hour expiry; server looks up current role on each authenticated request. Secrets are generated into ignored local configuration. Browser tokens stay in memory, not local storage.
- Regional principals are filtered on every structured snapshot. PostgreSQL also applies RLS using a SELECT-only reader role, `NOSUPERUSER` and `NOBYPASSRLS`. Unset scope denies rows. SQL snapshot execution does not use writer credentials.
- Operations roles cannot query sales/returns fact tables. Regional managers are confined to their own region. Finance and operations documents use department restrictions; executive/admin have broader document access. Shared dimensions such as product catalogs are intentionally global.
- Document ACLs are applied before vector/keyword ranking. Old versions are excluded. Direct previews also enforce scope. Only administrators may upload documents or ingest events.
- Investigation IDs, histories, streams and follow-up parents require exact user ownership. Unknown or unauthorized IDs return 404.
- A single SELECT, allowlisted functions/tables, no multiple statements or application tables, query-only SQLite snapshots, query deadlines, output caps and parameterized server-side database reads.
- Document text is never passed as privileged instructions. Reports quote it as untrusted evidence. No arbitrary generated Python, shell commands or business-system mutations are available to an agent.
- Audit records for login, investigations, query execution/rejection, document indexing and ingestion. Structured logs omit credentials and raw provider responses. User-facing tool failures are generic.
- In-memory per-IP rate limiting, request validation, document byte/text/page caps and two active investigations per user.

## Deployment boundaries

Compose exposes web/API only on loopback and leaves PostgreSQL unexposed to the host. Containers run application code as non-root. A privileged bootstrap/writer database account is still present in the API environment for application records and ingestion. Although untrusted SQL does not use it, production should split migration, ingestion, application and retrieval privileges, and replace the bootstrap superuser with narrowly granted owners. Document ACLs are application enforced, not PostgreSQL RLS policies.

Local demo accounts share the configured demo password. This is suitable only for a demonstration. There is no SSO, MFA, password recovery, token revocation list, key rotation service, per-tenant isolation, secure cookie session, TLS terminator, distributed rate limiter, request-body streaming firewall, malware scanner, OCR sandbox, immutable audit export or formal security review. Do not expose this configuration directly to the public internet.

JWT expiry is enforced at request admission; a stream admitted before expiry may finish. Rate limiting is per process and assumes the client address is trustworthy. Synchronous tools can continue briefly after cancellation. Unknown upload parser failures are caught but parsers still run in the API process. PDF processing should move to a resource-limited worker before accepting arbitrary public uploads.

RLS custom settings are set by trusted server code; a party with the raw reader credentials could set its own scope. They must never be distributed to clients. Application-layer principal checks remain essential. RLS is defense in depth, not independent end-user authentication.

## Tests and known limits

Backend tests cover destructive SQL rejection, application-table denial, attempts to override region predicates, document ACLs/versioning, API authentication, admin boundaries, investigation ownership, source injection handling, contract arithmetic and empty evidence. The live Compose smoke test checks raw-reader RLS without scope, scoped reads, reset behavior and denied DELETE. Browser tests demonstrate a restricted-region prompt and admin-page denial.

These tests are not a penetration test. Citation-reference validation does not establish that a malicious source is factually true. The report preserves source provenance and avoids autonomous business actions; human review is still necessary.

Report vulnerabilities privately to the repository maintainer rather than posting credentials or exploit payloads in a public issue. No dedicated security contact has been configured yet.
