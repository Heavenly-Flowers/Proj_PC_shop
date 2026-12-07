from decimal import Decimal

from .models import Product


def get_cart(session):
    cart = session.get('cart', {})
    items = []
    for product in Product.objects.filter(pk__in=cart):
        quantity = cart[str(product.pk)]
        items.append({'product': product, 'quantity': quantity, 'total': product.price * quantity})
    total = sum((item['total'] for item in items), Decimal('0.00'))
    return items, total
