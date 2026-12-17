from django.contrib import admin

from .models import (
    Contract,
    ContractSequence,
    ContractVersion,
    DocumentLine,
    DocumentSequence,
    Invoice,
    Quote,
    SignatureEvent,
    SignatureRequest,
)

admin.site.register(Contract)
admin.site.register(ContractVersion)
admin.site.register(ContractSequence)
admin.site.register(Invoice)
admin.site.register(Quote)
admin.site.register(DocumentLine)
admin.site.register(DocumentSequence)


class ReadOnlyAdmin(admin.ModelAdmin):
    """Proof of signature: looked at, never edited or deleted by hand."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(SignatureRequest, ReadOnlyAdmin)
admin.site.register(SignatureEvent, ReadOnlyAdmin)
