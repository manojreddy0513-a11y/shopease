from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from orders.models import Order
from products.models import Category, Product


class OrdersWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('cust', 'cust@example.com', 'Pass!12345')
        self.other = User.objects.create_user('other', 'other@example.com', 'Pass!12345')
        self.cat = Category.objects.create(name='Tech')
        self.product = Product.objects.create(
            category=self.cat,
            name='Mechanical Keyboard',
            sku='KB-1',
            description='Tactile keyboard',
            price=Decimal('100.00'),
            stock=5,
        )

    def _checkout_payload(self, payment_method=Order.PAYMENT_COD):
        return {
            'full_name': 'Cust User',
            'email': 'cust@example.com',
            'phone': '+1 555 234 5678',
            'street_address': '100 Market St',
            'city': 'San Jose',
            'state': 'CA',
            'postal_code': '95113',
            'country': 'United States',
            'payment_method': payment_method,
        }

    def test_cod_checkout_deducts_stock_and_cancel_restores_stock(self):
        self.client.force_login(self.user)
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 2})

        resp = self.client.post(reverse('orders:checkout'), self._checkout_payload(Order.PAYMENT_COD))
        order = Order.objects.get(user=self.user)
        self.assertRedirects(resp, reverse('orders:confirmation', args=[order.order_number]))
        self.assertEqual(order.total_amount, Decimal('200.00'))

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(self.product.sales_count, 2)

        # Other user cannot view or cancel
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse('orders:detail', args=[order.order_number])).status_code, 404)
        self.assertEqual(self.client.post(reverse('orders:cancel', args=[order.order_number])).status_code, 404)

        # Owner cancels order -> stock restored
        self.client.force_login(self.user)
        c_resp = self.client.post(reverse('orders:cancel', args=[order.order_number]))
        self.assertRedirects(c_resp, reverse('orders:detail', args=[order.order_number]))
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.STATUS_CANCELLED)
        self.assertEqual(self.product.stock, 5)
        self.assertEqual(self.product.sales_count, 0)

    def test_test_mode_online_payment_flow(self):
        self.client.force_login(self.user)
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 1})

        resp = self.client.post(
            reverse('orders:checkout'),
            self._checkout_payload(Order.PAYMENT_TEST_ONLINE),
        )
        self.assertRedirects(resp, reverse('orders:test_payment'))

        # Simulate payment failure first -> no order created, stock intact
        fail_resp = self.client.post(reverse('orders:test_payment'), {'outcome': 'fail'})
        self.assertRedirects(fail_resp, reverse('orders:checkout'))
        self.assertEqual(Order.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

        # Simulate payment success
        ok_resp = self.client.post(reverse('orders:test_payment'), {'outcome': 'success'})
        order = Order.objects.get(user=self.user)
        self.assertRedirects(ok_resp, reverse('orders:confirmation', args=[order.order_number]))
        self.assertEqual(order.payment_status, Order.PAYMENT_STATUS_PAID)
        self.assertEqual(order.status, Order.STATUS_CONFIRMED)
        self.assertTrue(order.transaction_ref.startswith('TEST-TXN-'))

    def test_shipped_order_cannot_be_cancelled_by_customer(self):
        self.client.force_login(self.user)
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 1})
        self.client.post(reverse('orders:checkout'), self._checkout_payload(Order.PAYMENT_COD))
        order = Order.objects.get(user=self.user)
        order.status = Order.STATUS_SHIPPED
        order.save()

        self.client.post(reverse('orders:cancel', args=[order.order_number]))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.STATUS_SHIPPED)
