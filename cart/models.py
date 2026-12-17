from decimal import Decimal
from django.conf import settings
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models

from products.models import Product


class Cart(models.Model):
    """Shopping cart supporting both authenticated users and guest sessions."""

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='cart', null=True, blank=True
    )
    session_key = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        if self.user:
            return f'Cart ({self.user.username})'
        return f'Guest Cart ({self.session_key})'

    @property
    def total_items(self) -> int:
        return sum(item.quantity for item in self.items.select_related('product').all())

    @property
    def subtotal(self) -> Decimal:
        total = Decimal('0.00')
        for item in self.items.select_related('product').all():
            total += item.line_total
        return total.quantize(Decimal('0.01'))

    @property
    def shipping_charge(self) -> Decimal:
        subtotal = self.subtotal
        if subtotal <= Decimal('0.00'):
            return Decimal('0.00')
        if subtotal >= settings.FREE_SHIPPING_THRESHOLD:
            return Decimal('0.00')
        return settings.SHIPPING_FLAT_RATE.quantize(Decimal('0.01'))

    @property
    def total_price(self) -> Decimal:
        return (self.subtotal + self.shipping_charge).quantize(Decimal('0.01'))

    @property
    def amount_for_free_shipping(self) -> Decimal:
        diff = settings.FREE_SHIPPING_THRESHOLD - self.subtotal
        return max(Decimal('0.00'), diff.quantize(Decimal('0.01')))


class CartItem(models.Model):
    """Individual line item inside a shopping cart."""

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['added_at']
        constraints = [
            models.UniqueConstraint(fields=['cart', 'product'], name='unique_cart_product')
        ]

    @property
    def unit_price(self) -> Decimal:
        return self.product.effective_price

    @property
    def line_total(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(Decimal('0.01'))

    def __str__(self):
        return f'{self.quantity} x {self.product.name}'
