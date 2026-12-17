from decimal import Decimal
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Q
from django.templatetags.static import static
from django.urls import reverse
from django.utils.text import slugify


def generate_unique_slug(instance, value, slug_field='slug'):
    """Generate a unique slug for a model instance."""
    base_slug = slugify(value) or 'item'
    slug = base_slug
    model_class = instance.__class__
    counter = 1
    while model_class.objects.filter(**{slug_field: slug}).exclude(pk=instance.pk).exists():
        slug = f'{base_slug}-{counter}'
        counter += 1
    return slug


class Category(models.Model):
    """Product category for organizing the catalog."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    icon = models.CharField(
        max_length=60,
        default='fa-solid fa-tag',
        help_text='Font Awesome class e.g. fa-solid fa-laptop',
    )
    image = models.ImageField(upload_to='categories/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(self, self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return f"{reverse('products:catalog')}?category={self.slug}"

    def __str__(self):
        return self.name


class Product(models.Model):
    """Storefront product item with pricing, stock, and merchandising flags."""

    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name='products'
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    sku = models.CharField(max_length=50, unique=True)
    short_description = models.CharField(max_length=255, blank=True)
    description = models.TextField()
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    discount_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    stock = models.PositiveIntegerField(default=0)
    image = models.ImageField(upload_to='products/', blank=True, null=True)
    is_featured = models.BooleanField(default=False)
    is_trending = models.BooleanField(default=False)
    is_best_selling = models.BooleanField(default=False)
    is_special_offer = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    sales_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_active', 'is_featured']),
            models.Index(fields=['is_active', 'is_trending']),
            models.Index(fields=['is_active', 'sales_count']),
        ]

    def clean(self):
        super().clean()
        if self.discount_price is not None and self.price is not None:
            if self.discount_price >= self.price:
                raise ValidationError(
                    {'discount_price': 'Discount price must be strictly lower than regular price.'}
                )

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(self, self.name)
        super().save(*args, **kwargs)

    @property
    def effective_price(self) -> Decimal:
        if self.discount_price is not None and self.discount_price < self.price:
            return self.discount_price
        return self.price

    @property
    def has_discount(self) -> bool:
        return self.discount_price is not None and self.discount_price < self.price

    @property
    def discount_percentage(self) -> int:
        if not self.has_discount or not self.price:
            return 0
        return int(round(((self.price - self.discount_price) / self.price) * 100))

    @property
    def in_stock(self) -> bool:
        return self.stock > 0

    @property
    def is_low_stock(self) -> bool:
        return 0 < self.stock <= 5

    @property
    def average_rating(self) -> float:
        agg = self.reviews.aggregate(avg=Avg('rating'))
        return round(float(agg['avg'] or 0.0), 1)

    @property
    def review_count(self) -> int:
        return self.reviews.count()

    @property
    def image_url(self) -> str:
        """Return product image URL if file exists on disk, otherwise clean placeholder."""
        if self.image and self.image.name:
            try:
                if self.image.storage.exists(self.image.name):
                    return self.image.url
            except Exception:
                pass
        return static('images/placeholder-product.svg')

    def get_absolute_url(self):
        return reverse('products:detail', kwargs={'slug': self.slug})

    def __str__(self):
        return self.name


class Wishlist(models.Model):
    """Saved favorite products per customer."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='wishlisted_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['user', 'product'], name='unique_user_wishlist_product')
        ]

    def __str__(self):
        return f'{self.user.username} -> {self.product.name}'


class Review(models.Model):
    """Customer ratings (1-5) and written reviews for products."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    title = models.CharField(max_length=120)
    comment = models.TextField(max_length=1500)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['product', 'user'], name='unique_user_product_review'),
            models.CheckConstraint(condition=Q(rating__gte=1) & Q(rating__lte=5), name='review_rating_range_1_5'),
        ]

    def __str__(self):
        return f'{self.product.name} ({self.rating}★ by {self.user.username})'
