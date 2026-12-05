from django import template

register = template.Library()


@register.filter
def mmss(value):
    try:
        total = int(float(value))
    except (TypeError, ValueError):
        return '-'
    if total < 0:
        return '-'
    return f'{total // 60:02d}:{total % 60:02d}'
