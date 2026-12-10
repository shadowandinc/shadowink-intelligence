# ShadowInk Command Center v0.1

Run python command_center.py --db shadowink.db and open http://127.0.0.1:8765 locally. Python standard library only. The dashboard renders real orchestrator data and the editorial queue; /api/report returns JSON. Refresh to reload. Keep the SQLite database outside version control.

Read-only interface: no catalog editing, approvals, scheduling, uploads or external publishing. Localhost only, no authentication or production deployment support. Do not expose through a public tunnel. Counts represent records, not necessarily sales or unique products. Due publications are approved items whose scheduled time has passed. No automatic data collection. 
