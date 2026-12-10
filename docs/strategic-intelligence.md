# Strategic Intelligence — initial implementation

```mermaid
flowchart TD
 A[Redbubble catalog] --> B{Verified design and destination?}
 B -->|No| C[Catalog review]
 B -->|Yes| D[SEO and market evidence]
 D --> E{Fresh metrics?}
 E -->|Yes| F[Evidence-based keyword proposal]
 E -->|No| G[Exploratory proposal]
 F --> H[Human review]
 G --> H
 H --> I[Future publishing and measurement]
```

Run: python strategy_engine.py

Initial markets: BR and US. Organic channels Instagram Reels and Pinterest are hypotheses, not proven winners. Seven-day measurement window is provisional. Search priority is not a sales forecast. No publication or spending is enabled. Current implementation consumes Redbubble records only; Uma Penca adapter and unified catalog remain pending. Unverified records are blocked. Real market evidence is not yet populated.
