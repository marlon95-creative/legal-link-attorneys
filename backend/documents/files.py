"""Upload validation and storage. Files live outside any web root under random names and are only
served through an authenticated, attachment-only endpoint."""
import os
import re
import uuid

from django.conf import settings

from common.errors import ApiError

SIGNATURES = {
    'pdf': [b'%PDF'], 'png': [b'\x89PNG\r\n\x1a\n'], 'jpg': [b'\xff\xd8\xff'], 'jpeg': [b'\xff\xd8\xff'],
    'docx': [b'PK\x03\x04'], 'doc': [b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'],
}


def safe_filename(name):
    base = os.path.basename(str(name or '').replace('\\', '/'))
    base = re.sub(r'[\x00-\x1f\x7f<>:"|?*]', '', base).strip('. ')
    return (base or 'document')[:150]


def validate_upload(f, cfg):
    if f is None:
        raise ApiError('Choose a file to upload.', 422, 'VALIDATION_FAILED', {'file': 'Choose a file to upload.'})
    name = safe_filename(f.name)
    ext = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
    allowed = [x.lower() for x in cfg['allowedTypes']]
    if ext not in allowed:
        raise ApiError(f'File type .{ext or "?"} is not accepted. Allowed: {", ".join(allowed)}.', 415, 'UNSUPPORTED_MEDIA_TYPE')
    if not f.size:
        raise ApiError('File is empty.', 422, 'VALIDATION_FAILED', {'file': 'File is empty.'})
    if f.size > cfg['maxFileMB'] * 1048576:
        raise ApiError(f'File is larger than {cfg["maxFileMB"]} MB.', 413, 'PAYLOAD_TOO_LARGE')
    head = f.read(4096)
    f.seek(0)
    if ext in SIGNATURES:
        if not any(head.startswith(s) for s in SIGNATURES[ext]):
            raise ApiError('The file content does not match its type.', 415, 'UNSUPPORTED_MEDIA_TYPE')
    elif ext == 'txt' and b'\x00' in head:
        raise ApiError('The file content does not match its type.', 415, 'UNSUPPORTED_MEDIA_TYPE')
    return name, ext


def store_file(f):
    settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    stored = uuid.uuid4().hex
    path = settings.STORAGE_DIR / stored
    with open(path, 'wb') as out:
        for chunk in f.chunks():
            out.write(chunk)
    os.chmod(path, 0o600)
    return stored


def file_path(stored):
    if not re.fullmatch(r'[0-9a-f]{32}', stored or ''):
        raise ApiError('Not found.', 404, 'NOT_FOUND')
    return settings.STORAGE_DIR / stored


def remove_file(stored):
    try:
        file_path(stored).unlink(missing_ok=True)
    except ApiError:
        pass
