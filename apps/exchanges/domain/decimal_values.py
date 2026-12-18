from decimal import Decimal


def finite_decimal(value: object) -> Decimal:
    if not isinstance(value, Decimal):
        raise ValueError("Financial values must be Decimal")
    if not value.is_finite():
        raise ValueError("Financial values must be finite")
    return value
