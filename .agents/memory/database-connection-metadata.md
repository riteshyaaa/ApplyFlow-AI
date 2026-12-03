---
name: Database connection metadata
description: A metadata/runtime disagreement observed while establishing the foundation database.
---

Do not treat a credential-classification label alone as proof that the database is unavailable.

**Why:** During foundation setup, credential existence was reported present and runtime migrations, schema-aware readiness and managed SQL inspection all succeeded, while the classification callback returned `not-connected`.

**How to apply:** When metadata contradicts actual behavior, verify connectivity through the application's readiness check and a bounded read-only schema query. Report the discrepancy without reading, printing or replacing database credentials. Do not infer a production target from this lesson; production/environment identification still requires its own checks.
