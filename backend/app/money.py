def inr(amount: float) -> str:
    """Rupees with Indian digit grouping, such as ₹1,05,000."""
    digits = f"{abs(amount):.0f}"
    head, tail = digits[:-3], digits[-3:]
    pairs = []
    while head:
        pairs.insert(0, head[-2:])
        head = head[:-2]
    return ("−" if amount < 0 else "") + "₹" + ",".join([*pairs, tail])
