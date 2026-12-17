from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from accounts.models import Address, CustomerProfile
from products.models import Category, Product


class AccountsWorkflowTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Electronics')
        self.product = Product.objects.create(
            category=self.category,
            name='Wireless Mouse',
            sku='WM-100',
            description='Ergonomic mouse',
            price='40.00',
            stock=10,
        )

    def test_register_creates_profile_hashes_password_and_merges_guest_cart(self):
        # Guest adds item to cart first
        self.client.post(reverse('cart:add', args=[self.product.id]), {'quantity': 2})

        resp = self.client.post(
            reverse('accounts:register'),
            {
                'username': 'newshopper',
                'first_name': 'Jane',
                'last_name': 'Doe',
                'email': 'jane@example.com',
                'phone': '5551234567',
                'password1': 'StrongPass!234',
                'password2': 'StrongPass!234',
            },
        )
        self.assertRedirects(resp, reverse('products:home'))
        user = User.objects.get(username='newshopper')
        self.assertNotEqual(user.password, 'StrongPass!234')
        self.assertTrue(user.check_password('StrongPass!234'))
        self.assertTrue(CustomerProfile.objects.filter(user=user, phone='5551234567').exists())
        self.assertEqual(user.cart.total_items, 2)

    def test_address_crud_and_ownership_protection(self):
        user_a = User.objects.create_user('usera', 'a@example.com', 'Pass!12345')
        user_b = User.objects.create_user('userb', 'b@example.com', 'Pass!12345')

        self.client.force_login(user_a)
        resp = self.client.post(
            reverse('accounts:address_create'),
            {
                'label': 'Home',
                'full_name': 'User A',
                'phone': '5550001111',
                'street_address': '123 Main St',
                'city': 'Austin',
                'state': 'TX',
                'postal_code': '78701',
                'country': 'United States',
                'is_default': True,
            },
        )
        self.assertRedirects(resp, reverse('accounts:profile'))
        addr = Address.objects.get(user=user_a)
        self.assertTrue(addr.is_default)

        # User B cannot edit or delete User A's address
        self.client.force_login(user_b)
        self.assertEqual(self.client.get(reverse('accounts:address_edit', args=[addr.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('accounts:address_delete', args=[addr.pk])).status_code, 404)
        self.assertTrue(Address.objects.filter(pk=addr.pk).exists())

    def test_password_reset_sends_email(self):
        User.objects.create_user('resetuser', 'reset@example.com', 'Pass!12345')
        resp = self.client.post(reverse('accounts:password_reset'), {'email': 'reset@example.com'})
        self.assertRedirects(resp, reverse('accounts:password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
