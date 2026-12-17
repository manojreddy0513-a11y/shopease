from decimal import Decimal
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from products.models import Category, Product, Review, Wishlist


class ProductsWorkflowTests(TestCase):
    def setUp(self):
        self.cat_elec = Category.objects.create(name='Electronics')
        self.cat_home = Category.objects.create(name='Home')
        self.p1 = Product.objects.create(
            category=self.cat_elec,
            name='Studio Headphones',
            sku='SKU-01',
            description='Noise cancelling headphones',
            price=Decimal('150.00'),
            discount_price=Decimal('120.00'),
            stock=10,
            is_featured=True,
            is_trending=True,
            is_special_offer=True,
            sales_count=50,
        )
        self.p2 = Product.objects.create(
            category=self.cat_home,
            name='Desk Lamp',
            sku='SKU-02',
            description='LED desk lamp',
            price=Decimal('45.00'),
            stock=0,
            is_best_selling=True,
            sales_count=80,
        )
        self.user = User.objects.create_user('shopper', 'shopper@example.com', 'Pass!12345')

    def test_discount_price_must_be_lower_than_price(self):
        bad = Product(
            category=self.cat_elec,
            name='Invalid Price Item',
            sku='SKU-BAD',
            description='Test',
            price=Decimal('50.00'),
            discount_price=Decimal('60.00'),
            stock=5,
        )
        with self.assertRaises(ValidationError):
            bad.full_clean()

    def test_homepage_and_catalog_filters_and_sorting(self):
        home_resp = self.client.get(reverse('products:home'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertContains(home_resp, 'Studio Headphones')

        cat_resp = self.client.get(
            reverse('products:catalog'),
            {'q': 'Headphones', 'category': self.cat_elec.slug, 'min_price': '100', 'max_price': '130'},
        )
        self.assertEqual(cat_resp.status_code, 200)
        self.assertContains(cat_resp, 'Studio Headphones')
        self.assertNotContains(cat_resp, 'Desk Lamp')

        in_stock_resp = self.client.get(reverse('products:catalog'), {'in_stock': '1'})
        self.assertContains(in_stock_resp, 'Studio Headphones')
        self.assertNotContains(in_stock_resp, 'Desk Lamp')

    def test_wishlist_toggle_and_review_submission(self):
        self.client.force_login(self.user)

        # AJAX Wishlist toggle on
        w_resp = self.client.post(
            reverse('products:wishlist_toggle', args=[self.p1.id]),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(w_resp.status_code, 200)
        self.assertTrue(w_resp.json()['in_wishlist'])
        self.assertTrue(Wishlist.objects.filter(user=self.user, product=self.p1).exists())

        # Wishlist page shows product
        self.assertContains(self.client.get(reverse('products:wishlist')), 'Studio Headphones')

        # Submit review
        r_resp = self.client.post(
            reverse('products:submit_review', args=[self.p1.slug]),
            {'rating': 5, 'title': 'Great audio', 'comment': 'Clear sound and comfortable.'},
        )
        self.assertRedirects(r_resp, reverse('products:detail', args=[self.p1.slug]))
        self.assertEqual(Review.objects.filter(product=self.p1, user=self.user).count(), 1)
        self.assertEqual(self.p1.average_rating, 5.0)
