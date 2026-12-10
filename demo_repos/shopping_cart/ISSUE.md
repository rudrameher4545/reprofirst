# Coupon applied twice

Cart: one item ₹1000 (not on sale). Apply 10% coupon (`cart.apply_coupon(10)`).
Expected total: `900.0`. Actual: `810.0`.

Customers are getting a double discount at checkout.
