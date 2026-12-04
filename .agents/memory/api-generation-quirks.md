---
name: API generation quirks
description: Generator behavior that can break unchanged screens after a contract edit
---

Treat a failed API generation run as potentially destructive to the existing
generated client, not as a no-op.

**Why:** The installed Orval tool cleans generated output before validating
external references. Reference rejection therefore removed previously working
client files even though no new contract was generated. Its split Zod output can
also assign the same export name to an operation's path schema and query type.

**How to apply:** Keep external contract references narrowly allowlisted. After a
contract-generation failure, resolve the source contract/export ambiguity and
successfully regenerate/typecheck the full client before treating unrelated
frontend pages as healthy. Never repair generated files manually.
