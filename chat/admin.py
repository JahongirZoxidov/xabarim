from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Report, Room

admin.site.site_header = "Xabarim • Boshqaruv"
admin.site.register(User, UserAdmin)


@admin.register(Report)
class Reports(admin.ModelAdmin):
    list_display = ("sender", "target", "reason", "stamp", "resolved")
    list_filter = ("resolved",)
    list_editable = ("resolved",)
    readonly_fields = ("sender", "target", "reason", "stamp")


@admin.register(Room)
class Rooms(admin.ModelAdmin):
    list_display = ("id", "title", "owner")
    readonly_fields = ("owner", "pair")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
