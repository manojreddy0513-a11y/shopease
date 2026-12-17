import io
import shutil
import tempfile
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from orders.models import Order
from products.models import Category, Product

TEMP_MEDIA_ROOT = tempfile.mkdtemp()


def make_test_image():
    buf = io.BytesIO()
    Image.new('RGB', (100, 100), (37, 99, 235)).save(buf, format='PNG')
    return SimpleUploadedFile('test_prod.png', buf.getvalue(), content_type='image/png')


@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class DashboardWorkflowTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)
    def setUp(self):
        self.staff = User.objects.create_user(
            'adminuser', 'admin@example.com', 'Admin!12345', is_staff=True
        )
        self.customer = User.objects.create_user(
            'regular', 'regular@example.com', 'User!12345', is_staff=False
        )
        self.category = Category.objects.create(name='Accessories')
        self.product = Product.objects.create(
            category=self.category,
            name='USB Hub',
            sku='HUB-1',
            description='7-port USB-C hub',
            price=Decimal('39.99'),
            stock=4,
        )

    def test_non_staff_blocked_from_dashboard(self):
        # Anonymous redirects to login
        anon_resp = self.client.get(reverse('dashboard:home'))
        self.assertEqual(anon_resp.status_code, 302)

        # Customer receives 403 Forbidden
        self.client.force_login(self.customer)
        for url_name in ('dashboard:home', 'dashboard:products', 'dashboard:orders', 'dashboard:customers'):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 403)

    def test_admin_crud_products_categories_inventory_and_orders(self):
        self.client.force_login(self.staff)

        # Overview loads real stats
        dash_resp = self.client.get(reverse('dashboard:home'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, 'Store Analytics')

        # Create product with image upload
        create_resp = self.client.post(
            reverse('dashboard:product_create'),
            {
                'category': self.category.pk,
                'name': 'Laptop Stand',
                'sku': 'STAND-1',
                'short_description': 'Aluminum stand',
                'description': 'Adjustable ergonomic laptop stand',
                'price': '49.99',
                'stock': 15,
                'image': make_test_image(),
                'is_active': True,
            },
        )
        self.assertRedirects(create_resp, reverse('dashboard:products'))
        new_prod = Product.objects.get(sku='STAND-1')
        self.assertTrue(bool(new_prod.image))

        # Update inventory directly
        inv_resp = self.client.post(
            reverse('dashboard:inventory_update', args=[self.product.pk]),
            {'stock': 25},
        )
        self.assertRedirects(inv_resp, reverse('dashboard:inventory'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 25)

        # Protected category cannot be deleted while products exist
        del_cat_resp = self.client.post(reverse('dashboard:category_delete', args=[self.category.pk]))
        self.assertRedirects(del_cat_resp, reverse('dashboard:categories'))
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())

        # Create & update order status
        order = Order.objects.create(
            user=self.customer,
            full_name='Regular User',
            email='regular@example.com',
            phone='5551112222',
            street_address='10 Elm St',
            city='Boston',
            state='MA',
            postal_code='02108',
            country='United States',
            subtotal=Decimal('39.99'),
            shipping_charge=Decimal('9.99'),
            total_amount=Decimal('49.98'),
        )
        ord_resp = self.client.post(
            reverse('dashboard:order_detail', args=[order.pk]),
            {'status': Order.STATUS_SHIPPED, 'payment_status': Order.PAYMENT_STATUS_PAID},
        )
        self.assertRedirects(ord_resp, reverse('dashboard:order_detail', args=[order.pk]))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.STATUS_SHIPPED)

        # Toggle customer active state
        tog_resp = self.client.post(reverse('dashboard:customer_toggle_active', args=[self.customer.pk]))
        self.assertRedirects(tog_resp, reverse('dashboard:customers'))
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)
