# Publishing Intelligence v0.1

Local SQLite editorial queue. Import connect, enqueue, approve, due and record_manual_publication from publishing_engine. Use a persistent local database outside Git; never commit private campaign data. Enqueue a Creative Intelligence draft with a supported channel and timezone-aware schedule. A reviewer must approve before the item appears in due(). After manual publication, record the real URL. No external publishing API is called.

Duplicate prevention covers identical payload, channel and normalized schedule only. Rescheduling or editing creates a distinct identity. UTM parameters identify campaigns but do not guarantee marketplace attribution. Instagram captions may not provide clickable links. The queue does not yet verify video assets, reviewer identity, external post existence or platform-specific URL ownership. Approval is local workflow state, not external authorization. No scheduler or UI is included yet.
