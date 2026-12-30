"""Private files kept in PostgreSQL, in 1 MB pieces.

Used on CodeAIBC Studio, where the app container is read-only and is removed when idle,
so nothing written to its disk survives. Pieces keep memory low when a big PDF is read."""
import io

from django.core.files.base import File
from django.core.files.storage import Storage
from django.db import transaction
from django.utils.deconstruct import deconstructible

CHUNK = 1024 * 1024


@deconstructible
class DatabaseStorage(Storage):
    def _save(self, name, content):
        from .models import StoredChunk, StoredFile

        content.seek(0)
        with transaction.atomic():
            stored = StoredFile.objects.create(name=name, size=0)
            size, n = 0, 0
            while piece := content.read(CHUNK):
                StoredChunk.objects.create(file=stored, n=n, data=piece)
                size, n = size + len(piece), n + 1
            StoredFile.objects.filter(pk=stored.pk).update(size=size)
        return name

    def _open(self, name, mode="rb"):
        from .models import StoredFile

        try:
            stored = StoredFile.objects.get(name=name)
        except StoredFile.DoesNotExist:
            raise FileNotFoundError(name) from None
        return File(io.BufferedReader(_Reader(stored.pk, stored.size), CHUNK), name=name)

    def exists(self, name):
        from .models import StoredFile

        return StoredFile.objects.filter(name=name).exists()

    def delete(self, name):
        from .models import StoredFile

        StoredFile.objects.filter(name=name).delete()

    def size(self, name):
        from .models import StoredFile

        return StoredFile.objects.get(name=name).size

    def url(self, name):
        raise ValueError("Private files have no public URL.")


class _Reader(io.RawIOBase):
    """Reads one stored file piece by piece, keeping only the current piece in memory."""

    def __init__(self, file_id, size):
        self.file_id, self.length, self.pos, self.cached = file_id, size, 0, (-1, b"")

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=io.SEEK_SET):
        self.pos = max(0, {io.SEEK_SET: 0, io.SEEK_CUR: self.pos, io.SEEK_END: self.length}[whence] + offset)
        return self.pos

    def readinto(self, buffer):
        if self.pos >= self.length:
            return 0
        n, start = divmod(self.pos, CHUNK)
        if self.cached[0] != n:
            from .models import StoredChunk

            self.cached = (n, bytes(StoredChunk.objects.values_list("data", flat=True).get(file_id=self.file_id, n=n)))
        piece = self.cached[1][start:start + len(buffer)]
        buffer[:len(piece)] = piece
        self.pos += len(piece)
        return len(piece)
