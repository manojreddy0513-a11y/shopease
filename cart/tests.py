from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from cart.models import Cart
from products.models import Category, Product


class CartWorkflowTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name='Gadgets')
        self.product = Product.objects.create(
            category=self.cat,
            name='Smart Speaker',
            sku='SS-01',
            description='Voice assistant speaker',
            price=Decimal('60.00'),
            stock=3,
        )
        self.out_of_stock = Product.objects.create(
            category=self.cat,
            name='Sold Out Item',
            sku='SO-01',
            description='Unavailable',
            price=Decimal('25.00'),
            stock=0,
        )

    def test_cart_add_update_stock_cap_and_shipping_math(self):
        # Cannot add out of stock via AJAX
        bad_resp = self.client.post(
            reverse('cart:add', args=[self.out_of_stock.id]),
            {'quantity': 1},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(bad_resp.status_code, 400)

        # Add 1 unit (below free shipping threshold 99 -> shipping 9.99)
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 1})
        cart = Cart.objects.first()
        self.assertEqual(cart.subtotal, Decimal('60.00'))
        self.assertEqual(cart.shipping_charge, Decimal('9.99'))
        self.assertEqual(cart.total_price, Decimal('69.99'))

        # Increase to 2 units (subtotal 120 >= 99 -> free shipping)
        item = cart.items.first()
        self.client.post(reverse('cart:update', args=[item.id]), {'action': 'increase'})
        cart.refresh_from_db()
        self.assertEqual(cart.subtotal, Decimal('120.00'))
        self.assertEqual(cart.shipping_charge, Decimal('0.00'))

        # Attempt to exceed stock (3) is capped at 3
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 5})
        item.refresh_from_db()
        self.assertEqual(item.quantity, 3)

        # Remove item
        self.client.post(reverse('cart:remove', args=[item.id]))
        self.assertEqual(cart.items.count(), 0)

    def test_guest_cart_merges_on_login(self):
        user = User.objects.create_user('buyer', 'buyer@example.com', 'Pass!12345')
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 2})
        self.client.post(reverse('accounts:login'), {'username': 'buyer', 'password': 'Pass!12345'})
        user_cart = Cart.objects.get(user=user)
        self.assertEqual(user_cart.total_items, 2)
