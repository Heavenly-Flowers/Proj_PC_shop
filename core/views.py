from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .cart import get_cart
from .forms import CartForm, OrderForm
from .models import Category, Order, OrderItem, Product


def home(request):
    return render(request, 'core/home.html', {'categories': Category.objects.all()})


def category_detail(request, pk):
    category = get_object_or_404(Category, pk=pk)
    products = Product.objects.filter(category=category)
    query = request.GET.get('q', '').strip()
    if query:
        products = products.filter(name__icontains=query)
    page = Paginator(products, 12).get_page(request.GET.get('page'))
    return render(request, 'core/category_detail.html', {'category': category, 'page': page, 'query': query})


def product_detail(request, pk):
    product = get_object_or_404(Product.objects.select_related('category'), pk=pk)
    return render(request, 'core/product_detail.html', {'product': product, 'form': CartForm()})


def register(request):
    if request.user.is_authenticated:
        return redirect('core:home')
    form = UserCreationForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect('core:home')
    return render(request, 'registration/register.html', {'form': form})


def cart_detail(request):
    items, total = get_cart(request.session)
    return render(request, 'core/cart.html', {'items': items, 'total': total})


@require_POST
def cart_add(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = CartForm(request.POST)
    if not product.is_available:
        messages.error(request, 'Этот товар сейчас недоступен.')
    elif form.is_valid():
        cart = request.session.get('cart', {})
        quantity = cart.get(str(pk), 0) + form.cleaned_data['quantity']
        if quantity > 99:
            messages.error(request, 'В корзине может быть не более 99 штук одного товара.')
        else:
            cart[str(pk)] = quantity
            request.session['cart'] = cart
            messages.success(request, 'Товар добавлен в корзину.')
    else:
        messages.error(request, 'Количество должно быть целым числом от 1 до 99.')
    return redirect('core:cart')


@require_POST
def cart_update(request, pk):
    form = CartForm(request.POST)
    cart = request.session.get('cart', {})
    if str(pk) in cart and form.is_valid():
        cart[str(pk)] = form.cleaned_data['quantity']
        request.session['cart'] = cart
    else:
        messages.error(request, 'Укажите количество от 1 до 99 для товара в корзине.')
    return redirect('core:cart')


@require_POST
def cart_remove(request, pk):
    cart = request.session.get('cart', {})
    cart.pop(str(pk), None)
    request.session['cart'] = cart
    return redirect('core:cart')


@login_required
@transaction.atomic
def checkout(request):
    items, total = get_cart(request.session)
    cart = request.session.get('cart', {})
    if len(items) != len(cart):
        request.session['cart'] = {str(item['product'].pk): item['quantity'] for item in items}
        messages.error(request, 'Некоторые товары удалены из каталога. Проверьте корзину.')
        return redirect('core:cart')
    if not items:
        messages.error(request, 'Добавьте товары в корзину перед оформлением заказа.')
        return redirect('core:cart')
    if any(not item['product'].is_available for item in items):
        messages.error(request, 'Уберите из корзины товары, которых нет в наличии.')
        return redirect('core:cart')
    form = OrderForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        order = form.save(commit=False)
        order.user = request.user
        order.save()
        for item in items:
            product = item['product']
            OrderItem.objects.create(order=order, product=product, name=product.name, price=product.price, quantity=item['quantity'])
        request.session['cart'] = {}
        messages.success(request, 'Заказ оформлен.')
        return redirect('core:order_detail', pk=order.pk)
    return render(request, 'core/checkout.html', {'form': form, 'items': items, 'total': total})


@login_required
def order_list(request):
    orders = Order.objects.filter(user=request.user).prefetch_related('items')
    return render(request, 'core/order_list.html', {'orders': orders})


@login_required
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related('items'), pk=pk)
    if order.user_id != request.user.pk:
        raise PermissionDenied
    return render(request, 'core/order_detail.html', {'order': order})
