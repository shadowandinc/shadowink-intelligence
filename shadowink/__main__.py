import argparse
import json
from decimal import Decimal
from pathlib import Path
from .core import Product, plan, serialize

def main():
    parser = argparse.ArgumentParser(description="Generate local campaign drafts")
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    raw = json.loads(args.catalog.read_text(encoding="utf-8"))
    products = [Product(id=p["id"], title=p["title"], url=p["url"],
                        price=Decimal(str(p["price"])), available=p["available"]) for p in raw]
    print(json.dumps(serialize(plan(products, args.limit)), ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
