# Catalog Intelligence v0.2.0

```mermaid
flowchart TD
 A[Uma Penca XML] --> B[Validated parser]
 B --> C[SQLite snapshot and change history]
 B --> D[Existing campaign planner]
 D --> E[Local review queue]
```

Configure UMAPENCA_FEED_URL as an environment variable or repository Actions secret. Never commit the URL or generated state. Run locally with Python 3.11+: python -m shadowink.catalog --state state. Run tests with python -m unittest discover -s tests.

The adapter expects Meta RSS XML with Google namespace fields and BRL prices. Empty or malformed feeds fail before snapshot replacement. The initial implementation uses variant IDs, not grouped product campaigns. Campaigns remain deterministic drafts, with no publishing or spending. Live feed compatibility is not yet verified. Scheduled CI should avoid uploading catalog snapshots to a public repository; persistent private storage is required for cross-run change tracking.
