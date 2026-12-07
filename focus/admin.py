from django.contrib import admin

from .models import Category, FocusSession


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "user")
    list_select_related = ("user",)
    search_fields = ("name", "user__username")


@admin.register(FocusSession)
class FocusSessionAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "category", "planned_minutes", "status", "created_at")
    list_select_related = ("user", "category")
    list_filter = ("status",)
    search_fields = ("title", "user__username")
