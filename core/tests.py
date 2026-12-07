from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import Category, Order, OrderItem, Product


class ShopTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='buyer', password='TestPassword-582!')
        cls.other = User.objects.create_user(username='other', password='TestPassword-582!')
        cls.admin = User.objects.create_superuser(username='admin', password='TestPassword-582!')
        cls.category = Category.objects.create(name='Процессоры')
        cls.product = Product.objects.create(category=cls.category, name='Ryzen 5', description='6 ядер', price='10000.00')

    def add_to_cart(self, quantity=2):
        return self.client.post(reverse('core:cart_add', args=[self.product.pk]), {'quantity': quantity})

    def place_order(self):
        self.client.force_login(self.user)
        self.add_to_cart()
        return self.client.post(reverse('core:checkout'), {'name': 'Покупатель', 'phone': '+7 (999) 123-45-67', 'address': 'Учебная улица, 1'})

    def test_catalog_search_and_category(self):
        url = reverse('core:category_detail', args=[self.category.pk])
        home = self.client.get('/')
        self.assertContains(home, url)
        self.assertNotContains(home, 'Ryzen 5')
        other_category = Category.objects.create(name='Видеокарты')
        Product.objects.create(category=other_category, name='Test GPU', description='GPU', price='20000.00')
        response = self.client.get(url)
        self.assertContains(response, 'Ryzen 5')
        self.assertNotContains(response, 'Test GPU')
        self.assertContains(self.client.get(url, {'q': 'ryzen'}), 'Ryzen 5')
        self.assertNotContains(self.client.get(url, {'q': 'missing'}), 'Ryzen 5')
        self.assertEqual(self.client.get(reverse('core:category_detail', args=[99999])).status_code, 404)
        self.assertContains(self.client.get(reverse('core:product_detail', args=[self.product.pk])), '6 ядер')

    def test_registration_and_login(self):
        response = self.client.post(reverse('core:register'), {'username': 'newbuyer', 'password1': 'NewPassword-582!', 'password2': 'NewPassword-582!'})
        self.assertRedirects(response, '/')
        self.assertTrue(User.objects.filter(username='newbuyer').exists())
        self.client.post(reverse('logout'))
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertRedirects(self.client.post(reverse('login'), {'username': 'newbuyer', 'password': 'NewPassword-582!'}), '/')

    def test_invalid_registration(self):
        response = self.client.post(reverse('core:register'), {'username': 'buyer', 'password1': '123', 'password2': '456'})
        self.assertTrue(response.context['form'].errors)
        self.assertEqual(User.objects.count(), 3)

    def test_cart_add_update_remove(self):
        self.add_to_cart()
        self.assertEqual(self.client.session['cart'][str(self.product.pk)], 2)
        response = self.client.get(reverse('core:cart'))
        self.assertEqual(response.context['total'], Decimal('20000.00'))
        self.client.post(reverse('core:cart_update', args=[self.product.pk]), {'quantity': 3})
        self.assertEqual(self.client.session['cart'][str(self.product.pk)], 3)
        self.client.post(reverse('core:cart_remove', args=[self.product.pk]))
        self.assertEqual(self.client.session['cart'], {})

    def test_invalid_quantity(self):
        for quantity in [0, -1, 100, 'abc', '1.5']:
            with self.subTest(quantity=quantity):
                self.add_to_cart(quantity)
                self.assertEqual(self.client.session.get('cart', {}), {})
        self.add_to_cart(99)
        self.add_to_cart(1)
        self.assertEqual(self.client.session['cart'][str(self.product.pk)], 99)

    def test_cart_changes_require_post_and_csrf(self):
        url = reverse('core:cart_add', args=[self.product.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(Client(enforce_csrf_checks=True).post(url, {'quantity': 1}).status_code, 403)

    def test_unavailable_product_cannot_be_added(self):
        self.product.is_available = False
        self.product.save()
        self.add_to_cart()
        self.assertEqual(self.client.session.get('cart', {}), {})

    def test_checkout_requires_login(self):
        response = self.client.get(reverse('core:checkout'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_empty_checkout(self):
        self.client.force_login(self.user)
        self.assertRedirects(self.client.post(reverse('core:checkout')), reverse('core:cart'))
        self.assertFalse(Order.objects.exists())

    def test_invalid_checkout(self):
        self.client.force_login(self.user)
        self.add_to_cart()
        response = self.client.post(reverse('core:checkout'), {'name': ' ', 'phone': 'abc', 'address': ''})
        self.assertTrue(response.context['form'].errors)
        self.assertFalse(Order.objects.exists())
        self.assertTrue(self.client.session['cart'])

    def test_checkout_saves_order_and_clears_cart(self):
        response = self.place_order()
        order = Order.objects.get()
        self.assertRedirects(response, reverse('core:order_detail', args=[order.pk]))
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.total, Decimal('20000.00'))
        self.assertEqual(order.items.get().quantity, 2)
        self.assertEqual(self.client.session['cart'], {})
        self.client.post(reverse('core:checkout'))
        self.assertEqual(Order.objects.count(), 1)

    def test_order_keeps_old_price_and_deleted_product_name(self):
        self.place_order()
        self.product.price = Decimal('12000.00')
        self.product.save()
        self.assertEqual(Order.objects.get().total, Decimal('20000.00'))
        self.product.delete()
        item = OrderItem.objects.get()
        self.assertIsNone(item.product)
        self.assertEqual(item.name, 'Ryzen 5')
        self.assertEqual(item.total, Decimal('20000.00'))

    @override_settings(DEBUG=False)
    def test_other_users_cannot_read_order(self):
        self.place_order()
        order = Order.objects.get()
        self.client.force_login(self.other)
        response = self.client.get(reverse('core:order_detail', args=[order.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, '403.html')
        response = self.client.get(reverse('core:order_list'))
        self.assertEqual(list(response.context['orders']), [])

    def test_unavailable_product_blocks_checkout(self):
        self.client.force_login(self.user)
        self.add_to_cart()
        self.product.is_available = False
        self.product.save()
        self.assertRedirects(self.client.post(reverse('core:checkout')), reverse('core:cart'))
        self.assertFalse(Order.objects.exists())

    def test_deleted_product_blocks_checkout(self):
        self.client.force_login(self.user)
        self.add_to_cart()
        self.product.delete()
        self.assertRedirects(self.client.post(reverse('core:checkout')), reverse('core:cart'))
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.client.session['cart'], {})

    def test_order_is_atomic(self):
        with patch('core.views.OrderItem.objects.create', side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                self.place_order()
        self.assertFalse(Order.objects.exists())
        self.assertTrue(self.client.session['cart'])

    def test_price_validation_and_category_protection(self):
        self.product.price = Decimal('-1.00')
        with self.assertRaises(ValidationError):
            self.product.full_clean()
        with self.assertRaises(ProtectedError):
            self.category.delete()

    def test_admin_product_crud(self):
        self.client.force_login(self.admin)
        data = {'name': 'Test CPU', 'category': self.category.pk, 'description': 'Test', 'price': '100.00', 'is_available': 'on'}
        self.assertEqual(self.client.post(reverse('admin:core_product_add'), data).status_code, 302)
        product = Product.objects.get(name='Test CPU')
        data['price'] = '200.00'
        self.assertEqual(self.client.post(reverse('admin:core_product_change', args=[product.pk]), data).status_code, 302)
        product.refresh_from_db()
        self.assertEqual(product.price, Decimal('200.00'))
        self.client.post(reverse('admin:core_product_delete', args=[product.pk]), {'post': 'yes'})
        self.assertFalse(Product.objects.filter(pk=product.pk).exists())

    def test_regular_user_cannot_manage_products(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('admin:core_product_add'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response.url)

    @override_settings(DEBUG=False)
    def test_error_pages(self):
        response = self.client.get('/missing-page/')
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')
        client = Client(raise_request_exception=False)
        with patch('core.views.Category.objects.all', side_effect=RuntimeError('test')):
            response = client.get('/')
        self.assertEqual(response.status_code, 500)
        self.assertTemplateUsed(response, '500.html')
