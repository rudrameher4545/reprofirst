from dataclasses import dataclass, field


@dataclass
class Item:
    name: str
    price: float
    on_sale: bool = False  # sale items are already 10% off


@dataclass
class Cart:
    items: list[Item] = field(default_factory=list)
    coupon_pct: float = 0.0

    def add(self, item: Item) -> None:
        self.items.append(item)

    def apply_coupon(self, pct: float) -> None:
        if pct < 0 or pct > 100:
            raise ValueError("Coupon percentage must be between 0 and 100")
        self.coupon_pct = pct

    def total(self) -> float:
        subtotal = 0.0
        for it in self.items:
            price = it.price * 0.9 if it.on_sale else it.price
            if self.coupon_pct:
                price *= 1 - self.coupon_pct / 100
            subtotal += price
        if self.coupon_pct:
            # BUG: coupon is mistakenly applied a second time to the whole subtotal
            subtotal *= 1 - self.coupon_pct / 100
        return round(subtotal, 2)
