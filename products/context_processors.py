"""Global template context processors for ShopEase."""

from django.conf import settings
from django.db.models import Sum

from cart.utils import get_cart
from products.models import Category, Wishlist


def store_globals(request):
    """Provide global store configuration, navigation categories, and cart/wishlist counts."""
    nav_categories = Category.objects.filter(is_active=True)[:8]

    cart = get_cart(request, create=False)
    if cart:
        agg = cart.items.aggregate(total=Sum('quantity'))
        cart_item_count = agg['total'] or 0
    else:
        cart_item_count = 0

    if request.user.is_authenticated:
        wishlist_count = Wishlist.objects.filter(user=request.user).count()
    else:
        wishlist_count = 0

    return {
        'CURRENCY_SYMBOL': settings.CURRENCY_SYMBOL,
        'SHIPPING_FLAT_RATE': settings.SHIPPING_FLAT_RATE,
        'FREE_SHIPPING_THRESHOLD': settings.FREE_SHIPPING_THRESHOLD,
        'nav_categories': nav_categories,
        'cart_item_count': cart_item_count,
        'wishlist_count': wishlist_count,
    }
