from django.contrib import admin
from django.utils import timezone

from apps.moderation.models import AuditEvent
from .models import (
    Authority,
    Department,
    InstitutionJurisdiction,
    AuthorityRepresentative,
    AuthorityCase,
    AuthorityResponse,
    AuthorityProgress,
    AuthorityDocument,
)


@admin.register(Authority)
class AuthorityAdmin(admin.ModelAdmin):
    list_display = ("name", "jurisdiction", "verification_status", "verified_at")
    list_filter = ("verification_status",)
    search_fields = ("name", "jurisdiction")
    readonly_fields = ("verified_by", "verified_at", "created_at")

    def save_model(self, request, obj, form, change):
        previous_status = None
        if change:
            previous_status = Authority.objects.filter(pk=obj.pk).values_list("verification_status", flat=True).first()
        if obj.verification_status == Authority.VerificationStatus.VERIFIED and not obj.verified_by_id:
            obj.verified_by = request.user
            obj.verified_at = timezone.now()
        super().save_model(request, obj, form, change)
        if previous_status != obj.verification_status:
            AuditEvent.objects.create(
                actor=request.user,
                action="authority.verification_changed",
                target_type="Authority",
                target_id=str(obj.pk),
                details={"from": previous_status, "to": obj.verification_status},
            )


@admin.register(AuthorityRepresentative)
class AuthorityRepresentativeAdmin(admin.ModelAdmin):
    list_display = ("authority", "user", "title", "is_active", "verified_at")
    list_filter = ("authority", "is_active")
    search_fields = ("authority__name", "user__email", "user__display_name")
    readonly_fields = ("verified_by", "verified_at")

    def save_model(self, request, obj, form, change):
        was_verified = False
        if change:
            was_verified = AuthorityRepresentative.objects.filter(pk=obj.pk, is_active=True, verified_at__isnull=False).exists()
        if obj.is_active and not obj.verified_by_id:
            obj.verified_by = request.user
            obj.verified_at = timezone.now()
        super().save_model(request, obj, form, change)
        if was_verified != obj.is_verified:
            AuditEvent.objects.create(
                actor=request.user,
                action="authority.representative_verification_changed",
                target_type="AuthorityRepresentative",
                target_id=str(obj.pk),
                details={"authority": obj.authority.name, "verified": obj.is_verified},
            )


@admin.register(AuthorityResponse)
class AuthorityResponseAdmin(admin.ModelAdmin):
    list_display = ("authority", "challenge", "response_type", "representative", "created_at")
    list_filter = ("response_type", "authority")
    search_fields = ("authority__name", "challenge__title", "content")
    readonly_fields = tuple(field.name for field in AuthorityResponse._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "authority", "is_active")
    list_filter = ("authority", "is_active")


@admin.register(InstitutionJurisdiction)
class InstitutionJurisdictionAdmin(admin.ModelAdmin):
    list_display = ("authority", "locality", "created_at")


@admin.register(AuthorityCase)
class AuthorityCaseAdmin(admin.ModelAdmin):
    list_display = ("public_reference", "authority", "department", "locality", "status", "priority", "created_at")
    list_filter = ("status", "priority", "authority")
    readonly_fields = ("public_reference", "created_at", "updated_at")


admin.site.register(AuthorityProgress)
admin.site.register(AuthorityDocument)
