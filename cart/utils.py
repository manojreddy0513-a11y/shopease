from django.db import transaction
from .models import Cart, CartItem


def get_cart(request, create: bool = False):
    """Retrieve the active Cart for an authenticated user or guest session."""
    if request.user.is_authenticated:
        if create:
            cart, _ = Cart.objects.get_or_create(user=request.user)
            return cart
        return Cart.objects.filter(user=request.user).first()

    session_key = request.session.session_key
    if not session_key:
        if not create:
            return None
        request.session.create()
        session_key = request.session.session_key

    if create:
        cart, _ = Cart.objects.get_or_create(session_key=session_key, user__isnull=True)
        return cart
    return Cart.objects.filter(session_key=session_key, user__isnull=True).first()


@transaction.atomic
def merge_session_cart(session_key: str, user) -> None:
    """Merge any anonymous session cart items into the authenticated user's cart."""
    if not session_key or not user or not user.is_authenticated:
        return

    guest_cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
    if not guest_cart:
        return

    user_cart, _ = Cart.objects.get_or_create(user=user)
    for guest_item in guest_cart.items.select_related('product').all():
        product = guest_item.product
        if not product.is_active or product.stock <= 0:
            continue
        user_item, created = CartItem.objects.get_or_create(
            cart=user_cart,
            product=product,
            defaults={'quantity': min(guest_item.quantity, product.stock)},
        )
        if not created:
            user_item.quantity = min(user_item.quantity + guest_item.quantity, product.stock)
            user_item.save()

    guest_cart.delete()
