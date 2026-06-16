from django import template
from django.contrib.auth.models import Group

register = template.Library()

@register.filter(name='has_group')
def has_group(user, group_name):
    """Check if user belongs to a group"""
    if not user or not user.is_authenticated:
        return False
    try:
        return user.groups.filter(name=group_name).exists()
    except:
        return False
