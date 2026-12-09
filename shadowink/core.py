"""Deterministic campaign planning foundation."""
from dataclasses import dataclass, asdict
from decimal import Decimal
from urllib.parse import urlparse

@dataclass(frozen=True)
class Product:
    id: str
    title: str
    url: str
    price: Decimal
    available: bool
    def __post_init__(self):
        if not self.id.strip() or not self.title.strip():
            raise ValueError("Missing product identity")
        if urlparse(self.url).scheme not in ("http", "https") or not urlparse(self.url).hostname:
            raise ValueError("Invalid product URL")
        if not self.price.is_finite() or self.price < 0:
            raise ValueError("Invalid price")
        if type(self.available) is not bool:
            raise ValueError("Invalid availability")

@dataclass(frozen=True)
class Campaign:
    product_id: str
    channel: str
    objective: str
    hypothesis: str
    script: tuple[str, ...]
    destination: str
    status: str = "pending_review"
    budget_cents: int = 0

def plan(products: list[Product], limit: int = 10) -> list[Campaign]:
    if not 0 <= limit <= 100:
        raise ValueError("Limit must be between 0 and 100")
    if len({p.id for p in products}) != len(products):
        raise ValueError("Duplicate product IDs")
    return [
        Campaign(p.id, "instagram_reels", "qualified_product_visits",
                 "Showing the actual product may increase qualified visits",
                 (f"Apresentar {p.title}", "Mostrar imagens reais e detalhes verificados",
                  "Convidar a conhecer o produto na loja"), p.url)
        for p in sorted((p for p in products if p.available), key=lambda p: p.id)[:limit]
    ]

def serialize(campaigns: list[Campaign]) -> list[dict]:
    return [asdict(c) for c in campaigns]
