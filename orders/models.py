import uuid
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from products.models import Product


class Order(models.Model):
    """Customer purchase order with shipping snapshot, payment mode, and status tracking."""

    STATUS_PENDING = 'PENDING'
    STATUS_CONFIRMED = 'CONFIRMED'
    STATUS_SHIPPED = 'SHIPPED'
    STATUS_DELIVERED = 'DELIVERED'
    STATUS_CANCELLED = 'CANCELLED'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_SHIPPED, 'Shipped'),
        (STATUS_DELIVERED, 'Delivered'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    PAYMENT_COD = 'COD'
    PAYMENT_TEST_ONLINE = 'TEST_ONLINE'

    PAYMENT_METHOD_CHOICES = [
        (PAYMENT_COD, 'Cash on Delivery'),
        (PAYMENT_TEST_ONLINE, 'Online Payment (Test Mode)'),
    ]

    PAYMENT_STATUS_PENDING = 'PENDING'
    PAYMENT_STATUS_PAID = 'PAID'
    PAYMENT_STATUS_FAILED = 'FAILED'
    PAYMENT_STATUS_REFUNDED = 'REFUNDED'

    PAYMENT_STATUS_CHOICES = [
        (PAYMENT_STATUS_PENDING, 'Pending'),
        (PAYMENT_STATUS_PAID, 'Paid'),
        (PAYMENT_STATUS_FAILED, 'Failed'),
        (PAYMENT_STATUS_REFUNDED, 'Refunded'),
    ]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='orders')
    order_number = models.CharField(max_length=32, unique=True, editable=False)

    # Shipping address snapshot
    full_name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    street_address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100, default='United States')

    # Payment & Status (Never store card details!)
    payment_method = models.CharField(
        max_length=20, choices=PAYMENT_METHOD_CHOICES, default=PAYMENT_COD
    )
    payment_status = models.CharField(
        max_length=20, choices=PAYMENT_STATUS_CHOICES, default=PAYMENT_STATUS_PENDING
    )
    transaction_ref = models.CharField(max_length=64, blank=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    notes = models.TextField(blank=True)

    # Totals snapshot
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    shipping_charge = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0.00')
    )
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['order_number']),
            models.Index(fields=['status', 'created_at']),
        ]

    def save(self, *args, **kwargs):
        if not self.order_number:
            date_part = timezone.now().strftime('%Y%m%d')
            rand_part = uuid.uuid4().hex[:6].upper()
            self.order_number = f'SE-{date_part}-{rand_part}'
        super().save(*args, **kwargs)

    @property
    def can_cancel(self) -> bool:
        return self.status in (self.STATUS_PENDING, self.STATUS_CONFIRMED)

    @property
    def status_badge_class(self) -> str:
        mapping = {
            self.STATUS_PENDING: 'warning text-dark',
            self.STATUS_CONFIRMED: 'info text-dark',
            self.STATUS_SHIPPED: 'primary',
            self.STATUS_DELIVERED: 'success',
            self.STATUS_CANCELLED: 'danger',
        }
        return mapping.get(self.status, 'secondary')

    @property
    def status_step_index(self) -> int:
        steps = {
            self.STATUS_PENDING: 1,
            self.STATUS_CONFIRMED: 2,
            self.STATUS_SHIPPED: 3,
            self.STATUS_DELIVERED: 4,
            self.STATUS_CANCELLED: 0,
        }
        return steps.get(self.status, 1)

    def __str__(self):
        return f'{self.order_number} ({self.user.username})'


class OrderItem(models.Model):
    """Snapshot of a purchased product line inside an order."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(
        Product, on_delete=models.SET_NULL, null=True, related_name='order_items'
    )
    product_name = models.CharField(max_length=200)
    product_sku = models.CharField(max_length=50, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    @property
    def line_total(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(Decimal('0.01'))

    def __str__(self):
        return f'{self.quantity} x {self.product_name} ({self.order.order_number})'
