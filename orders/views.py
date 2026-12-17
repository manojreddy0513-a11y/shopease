import uuid
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import Address
from cart.utils import get_cart
from products.models import Product
from .forms import CheckoutForm
from .models import Order, OrderItem


class InsufficientStockError(Exception):
    """Raised when one or more cart items exceed available inventory."""


def _place_order_from_cart(user, cart, cleaned_data, payment_status, status, transaction_ref=''):
    """Atomically validate stock, create Order & OrderItems, update inventory, and clear cart."""
    with transaction.atomic():
        cart_items = list(cart.items.select_related('product').all())
        if not cart_items:
            raise InsufficientStockError('Your shopping cart is empty.')

        product_ids = [ci.product_id for ci in cart_items]
        locked_products = {
            p.pk: p
            for p in Product.objects.select_for_update().filter(pk__in=product_ids)
        }

        for ci in cart_items:
            product = locked_products.get(ci.product_id)
            if not product or not product.is_active:
                raise InsufficientStockError(f'"{ci.product.name}" is no longer available.')
            if product.stock < ci.quantity:
                raise InsufficientStockError(
                    f'Insufficient stock for "{product.name}" (requested {ci.quantity}, available {product.stock}).'
                )

        subtotal = cart.subtotal
        shipping = cart.shipping_charge
        total_amount = cart.total_price

        order = Order.objects.create(
            user=user,
            full_name=cleaned_data['full_name'],
            email=cleaned_data['email'],
            phone=cleaned_data['phone'],
            street_address=cleaned_data['street_address'],
            city=cleaned_data['city'],
            state=cleaned_data['state'],
            postal_code=cleaned_data['postal_code'],
            country=cleaned_data['country'],
            payment_method=cleaned_data['payment_method'],
            payment_status=payment_status,
            transaction_ref=transaction_ref,
            status=status,
            notes=cleaned_data.get('notes', ''),
            subtotal=subtotal,
            shipping_charge=shipping,
            total_amount=total_amount,
        )

        for ci in cart_items:
            product = locked_products[ci.product_id]
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                product_sku=product.sku,
                unit_price=product.effective_price,
                quantity=ci.quantity,
            )
            product.stock -= ci.quantity
            product.sales_count += ci.quantity
            product.save(update_fields=['stock', 'sales_count', 'updated_at'])

        if cleaned_data.get('save_address'):
            Address.objects.create(
                user=user,
                label='Checkout',
                full_name=cleaned_data['full_name'],
                phone=cleaned_data['phone'],
                street_address=cleaned_data['street_address'],
                city=cleaned_data['city'],
                state=cleaned_data['state'],
                postal_code=cleaned_data['postal_code'],
                country=cleaned_data['country'],
            )

        cart.items.all().delete()
        return order


@login_required
def checkout_view(request):
    """Display checkout form and process Cash on Delivery or Test-Mode Online Payment."""
    cart = get_cart(request, create=False)
    if not cart or not cart.items.exists():
        messages.warning(request, 'Your cart is empty. Add some products before checking out.')
        return redirect('cart:detail')

    saved_addresses = request.user.addresses.all()
    default_address = saved_addresses.filter(is_default=True).first() or saved_addresses.first()

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            cleaned = form.cleaned_data
            if cleaned['payment_method'] == Order.PAYMENT_TEST_ONLINE:
                # Store validated shipping info in session (no card data ever collected/stored)
                request.session['pending_checkout'] = {
                    'full_name': cleaned['full_name'],
                    'email': cleaned['email'],
                    'phone': cleaned['phone'],
                    'street_address': cleaned['street_address'],
                    'city': cleaned['city'],
                    'state': cleaned['state'],
                    'postal_code': cleaned['postal_code'],
                    'country': cleaned['country'],
                    'payment_method': cleaned['payment_method'],
                    'save_address': bool(cleaned.get('save_address')),
                    'notes': cleaned.get('notes', ''),
                }
                return redirect('orders:test_payment')

            # Cash on Delivery
            try:
                order = _place_order_from_cart(
                    user=request.user,
                    cart=cart,
                    cleaned_data=cleaned,
                    payment_status=Order.PAYMENT_STATUS_PENDING,
                    status=Order.STATUS_PENDING,
                )
            except InsufficientStockError as exc:
                messages.error(request, str(exc))
                return redirect('cart:detail')

            messages.success(request, f'Order {order.order_number} placed successfully!')
            return redirect('orders:confirmation', order_number=order.order_number)
    else:
        initial = {
            'full_name': request.user.get_full_name() or request.user.username,
            'email': request.user.email,
            'phone': getattr(getattr(request.user, 'profile', None), 'phone', ''),
        }
        if default_address:
            initial.update(
                {
                    'full_name': default_address.full_name,
                    'phone': default_address.phone,
                    'street_address': default_address.street_address,
                    'city': default_address.city,
                    'state': default_address.state,
                    'postal_code': default_address.postal_code,
                    'country': default_address.country,
                }
            )
        form = CheckoutForm(initial=initial)

    return render(
        request,
        'orders/checkout.html',
        {
            'form': form,
            'cart': cart,
            'cart_items': cart.items.select_related('product').all(),
            'saved_addresses': saved_addresses,
        },
    )


@login_required
def test_payment_view(request):
    """Simulated test-mode online payment gateway (never collects or stores card details)."""
    pending = request.session.get('pending_checkout')
    cart = get_cart(request, create=False)
    if not pending or not cart or not cart.items.exists():
        messages.warning(request, 'No pending checkout found.')
        return redirect('cart:detail')

    if request.method == 'POST':
        outcome = request.POST.get('outcome', 'success')
        if outcome == 'fail':
            messages.error(
                request,
                'Test payment declined (simulated failure). You can retry or switch to Cash on Delivery.',
            )
            return redirect('orders:checkout')

        txn_ref = f'TEST-TXN-{uuid.uuid4().hex[:10].upper()}'
        try:
            order = _place_order_from_cart(
                user=request.user,
                cart=cart,
                cleaned_data=pending,
                payment_status=Order.PAYMENT_STATUS_PAID,
                status=Order.STATUS_CONFIRMED,
                transaction_ref=txn_ref,
            )
        except InsufficientStockError as exc:
            messages.error(request, str(exc))
            return redirect('cart:detail')
        finally:
            request.session.pop('pending_checkout', None)

        messages.success(request, f'Test payment succeeded! Order {order.order_number} confirmed.')
        return redirect('orders:confirmation', order_number=order.order_number)

    return render(
        request,
        'orders/test_payment.html',
        {
            'cart': cart,
            'pending': pending,
        },
    )


@login_required
def order_confirmation(request, order_number):
    """Display confirmation receipt for a newly placed order."""
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product'),
        order_number=order_number,
        user=request.user,
    )
    return render(request, 'orders/confirmation.html', {'order': order})


@login_required
def order_history(request):
    """List all orders belonging to the logged-in customer."""
    status_filter = request.GET.get('status', '').strip().upper()
    orders_qs = Order.objects.filter(user=request.user).prefetch_related('items')
    if status_filter in dict(Order.STATUS_CHOICES):
        orders_qs = orders_qs.filter(status=status_filter)

    return render(
        request,
        'orders/history.html',
        {
            'orders': orders_qs,
            'status_filter': status_filter,
            'status_choices': Order.STATUS_CHOICES,
        },
    )


@login_required
def order_detail(request, order_number):
    """Display full order details and visual tracking status."""
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product'),
        order_number=order_number,
        user=request.user,
    )
    return render(request, 'orders/detail.html', {'order': order})


@login_required
@require_POST
def order_cancel(request, order_number):
    """Cancel an eligible order (PENDING/CONFIRMED) and restore product stock atomically."""
    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(),
            order_number=order_number,
            user=request.user,
        )
        if not order.can_cancel:
            messages.error(
                request,
                f'Order {order.order_number} cannot be cancelled because it is already {order.get_status_display()}.',
            )
            return redirect('orders:detail', order_number=order.order_number)

        for item in order.items.select_related('product').all():
            if item.product_id:
                product = Product.objects.select_for_update().get(pk=item.product_id)
                product.stock += item.quantity
                product.sales_count = max(0, product.sales_count - item.quantity)
                product.save(update_fields=['stock', 'sales_count', 'updated_at'])

        order.status = Order.STATUS_CANCELLED
        if order.payment_status == Order.PAYMENT_STATUS_PAID:
            order.payment_status = Order.PAYMENT_STATUS_REFUNDED
        order.save(update_fields=['status', 'payment_status', 'updated_at'])

    messages.info(request, f'Order {order.order_number} has been cancelled and stock restored.')
    return redirect('orders:detail', order_number=order.order_number)
