from django.contrib import admin

from .models import Category, Order, OrderItem, Product

admin.site.site_header = 'ПкЗаЦенуОЗУ'
admin.site.site_title = 'ПкЗаЦенуОЗУ'
admin.site.register(Category)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'price', 'is_available']
    list_filter = ['category', 'is_available']
    search_fields = ['name']


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    fields = ['name', 'price', 'quantity']
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'name', 'status', 'created_at']
    list_filter = ['status']
    readonly_fields = ['user', 'name', 'phone', 'address', 'created_at', 'total']
    inlines = [OrderItemInline]

    def has_add_permission(self, request):
        return False
