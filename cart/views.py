from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from products.models import Product
from .models import CartItem
from .utils import get_cart


def cart_detail(request):
    """Display the active shopping cart with subtotal, shipping, and total."""
    cart = get_cart(request, create=False)
    items = cart.items.select_related('product', 'product__category').all() if cart else []
    return render(
        request,
        'cart/cart_detail.html',
        {
            'cart': cart,
            'cart_items': items,
        },
    )


@require_POST
def cart_add(request, product_id):
    """Add a product to the cart with stock validation."""
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 1
    if quantity < 1:
        quantity = 1

    if product.stock <= 0:
        msg = f'"{product.name}" is currently out of stock.'
        if is_ajax:
            return JsonResponse({'status': 'error', 'message': msg}, status=400)
        messages.error(request, msg)
        return redirect(request.META.get('HTTP_REFERER') or product.get_absolute_url())

    cart = get_cart(request, create=True)
    item, created = CartItem.objects.get_or_create(
        cart=cart, product=product, defaults={'quantity': 0}
    )
    new_qty = item.quantity + quantity
    if new_qty > product.stock:
        item.quantity = product.stock
        item.save()
        msg = f'Maximum available stock ({product.stock}) reached for "{product.name}".'
        level = 'warning'
    else:
        item.quantity = new_qty
        item.save()
        msg = f'Added "{product.name}" to your cart.'
        level = 'success'

    if is_ajax:
        return JsonResponse(
            {
                'status': 'ok',
                'message': msg,
                'cart_item_count': cart.total_items,
            }
        )

    getattr(messages, level)(request, msg)
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or ''
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect('cart:detail')


@require_POST
def cart_update(request, item_id):
    """Increase, decrease, or set quantity for a cart item."""
    cart = get_cart(request, create=False)
    if not cart:
        return redirect('cart:detail')

    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    action = request.POST.get('action', '').strip()

    if action == 'increase':
        new_qty = item.quantity + 1
    elif action == 'decrease':
        new_qty = item.quantity - 1
    else:
        try:
            new_qty = int(request.POST.get('quantity', item.quantity))
        except (TypeError, ValueError):
            new_qty = item.quantity

    if new_qty <= 0:
        name = item.product.name
        item.delete()
        messages.info(request, f'Removed "{name}" from your cart.')
    elif new_qty > item.product.stock:
        item.quantity = item.product.stock
        item.save()
        messages.warning(
            request,
            f'Only {item.product.stock} unit(s) of "{item.product.name}" are available.',
        )
    else:
        item.quantity = new_qty
        item.save()
        messages.success(request, 'Cart quantity updated.')

    return redirect('cart:detail')


@require_POST
def cart_remove(request, item_id):
    """Remove an item from the active cart."""
    cart = get_cart(request, create=False)
    if cart:
        item = get_object_or_404(CartItem, pk=item_id, cart=cart)
        name = item.product.name
        item.delete()
        messages.info(request, f'Removed "{name}" from your cart.')
    return redirect('cart:detail')


@require_POST
def cart_clear(request):
    """Remove all items from the active cart."""
    cart = get_cart(request, create=False)
    if cart:
        cart.items.all().delete()
        messages.info(request, 'Your cart has been cleared.')
    return redirect('cart:detail')
