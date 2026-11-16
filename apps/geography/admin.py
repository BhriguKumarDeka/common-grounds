from django.contrib import admin
from .models import Locality

@admin.register(Locality)
class LocalityAdmin(admin.ModelAdmin):
    list_display = ("name", "locality_type", "parent", "is_active")
    list_filter = ("locality_type", "is_active")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
