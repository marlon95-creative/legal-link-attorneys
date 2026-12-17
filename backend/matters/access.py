"""Object-level visibility. Applied on the server to every matter and every record hanging off a matter."""
from django.db.models import Q

from common.errors import ApiError

# Full workspace of a matter: the Super Admin, and the staff on its team (lead, team members, or granted access).
# Every staff member can still read the brief case tracker for every matter (see matters/views.py CaseTrackerView).
SEE_ALL = ('superadmin',)


def visible_matters(user):
    from .models import Matter
    qs = Matter.objects.all()
    if user.role in SEE_ALL:
        return qs
    uid = str(user.id)
    return qs.filter(Q(team__contains=[uid]) | Q(grants__contains=[uid]))


def get_matter(user, pk):
    try:
        return visible_matters(user).get(pk=pk)
    except Exception:
        raise ApiError('Not found.', 404, 'NOT_FOUND')


def check_matter_id(user, matter_id, required=True):
    """For child records: the matter must exist and be visible, otherwise 404 (never 403, to avoid leaking existence)."""
    if not matter_id:
        if required:
            raise ApiError('Choose a matter.', 422, 'VALIDATION_FAILED', {'matterId': 'Choose a matter.'})
        return None
    return get_matter(user, matter_id)


def scope_by_matter(qs, user, field='matter'):
    """Restrict a child queryset to visible matters (records without a matter stay visible to anyone with the base permission)."""
    if user.role in SEE_ALL:
        return qs
    ids = visible_matters(user).values_list('id', flat=True)
    return qs.filter(Q(**{field + '__in': ids}) | Q(**{field + '__isnull': True}))
