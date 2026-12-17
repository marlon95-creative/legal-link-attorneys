from crm.models import Lead
from documents.files import remove_file


def purge_matter(m):
    """Delete a matter and everything hanging off it, including stored document files."""
    for d in m.documents.all():
        for v in d.versions or []:
            remove_file(v.get('stored'))
    Lead.objects.filter(matter_id=m.id).update(matter_id=None)
    m.delete()
