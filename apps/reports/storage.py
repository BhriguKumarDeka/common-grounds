from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateReportStorage(FileSystemStorage):
    """Store report uploads outside the web server's public MEDIA_ROOT."""

    def __init__(self):
        super().__init__(
            location=settings.PRIVATE_MEDIA_ROOT,
            base_url="/reports/private-file/",
        )


private_report_storage = PrivateReportStorage()
