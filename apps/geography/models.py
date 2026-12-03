from django.db import models
from django.utils.text import slugify

class Locality(models.Model):
    class LocalityType(models.TextChoices):
        COUNTRY = "country", "Country"
        STATE = "state", "State"
        DISTRICT = "district", "District"
        CITY = "city", "City / Town"
        WARD = "ward", "Ward / Administrative Zone"
        NEIGHBOURHOOD = "neighbourhood", "Locality / Neighbourhood"

    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=180, db_index=True)
    locality_type = models.CharField(
        max_length=20,
        choices=LocalityType.choices,
        default=LocalityType.NEIGHBOURHOOD,
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
    )
    description = models.TextField(blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Locality"
        verbose_name_plural = "Localities"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["locality_type", "is_active"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def full_hierarchy_path(self):
        """Returns the full breadcrumb path (e.g. India > Delhi > South Delhi > Hauz Khas)"""
        if self.parent:
            return f"{self.parent.full_hierarchy_path()} > {self.name}"
        return self.name

    def __str__(self):
        return f"{self.name} ({self.get_locality_type_display()})"
