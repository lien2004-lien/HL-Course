from decimal import Decimal, InvalidOperation
from django import template

register = template.Library()


@register.filter(name="vnd")
def format_vnd(value):
    try:
        return f"{int(Decimal(str(value))):,}".replace(",", ".")
    except (InvalidOperation, ValueError, TypeError):
        return "0"