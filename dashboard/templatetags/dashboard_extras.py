from django import template

register = template.Library()


@register.filter
def format_metric(value, fmt='number'):
    """Formats a KPI number the same way the charts do: $482.9K, 12,480, etc."""
    if value is None:
        return '—'
    try:
        value = float(value)
    except (TypeError, ValueError):
        return value

    prefix = '$' if fmt == 'currency' else ''
    abs_v = abs(value)

    if abs_v >= 1_000_000_000:
        return f'{prefix}{value / 1_000_000_000:.1f}B'
    if abs_v >= 1_000_000:
        return f'{prefix}{value / 1_000_000:.1f}M'
    if abs_v >= 100_000:
        return f'{prefix}{value / 1_000:.1f}K'
    if fmt == 'currency':
        return f'{prefix}{value:,.2f}'
    return f'{prefix}{int(value):,}'


@register.filter
def dict_get(d, key):
    if not d:
        return None
    return d.get(key)
