from decimal import ROUND_DOWN, Decimal, InvalidOperation


def round_down(value: Decimal, step: Decimal) -> Decimal:
    if not value.is_finite() or not step.is_finite() or step <= Decimal("0"):
        raise ValueError("Value and step must be finite positive decimals")
    try:
        return (value / step).to_integral_value(rounding=ROUND_DOWN) * step
    except (InvalidOperation, ZeroDivisionError) as error:
        raise ValueError("Decimal rounding failed") from error


def normalize_volume(
    volume: Decimal, lot_size: Decimal, min_volume: Decimal, max_volume: Decimal | None = None
) -> Decimal:
    normalized = round_down(volume, lot_size)
    if normalized < min_volume:
        raise ValueError("Normalized volume is below minimum volume")
    if max_volume is not None and normalized > max_volume:
        raise ValueError("Normalized volume exceeds maximum volume")
    return normalized


def normalize_price(price: Decimal, tick_size: Decimal) -> Decimal:
    return round_down(price, tick_size)
