from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, ProtectedError, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from orders.models import Order
from products.models import Category, Product
from .decorators import staff_required
from .forms import DashboardCategoryForm, DashboardProductForm, OrderStatusUpdateForm


@staff_required
def dashboard_home(request):
    """Admin overview with real database KPIs, Chart.js datasets, and recent activity."""
    non_cancelled = Order.objects.exclude(status=Order.STATUS_CANCELLED)
    total_sales = non_cancelled.aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    total_orders = Order.objects.count()
    pending_orders = Order.objects.filter(status=Order.STATUS_PENDING).count()
    total_customers = User.objects.filter(is_staff=False).count()
    total_products = Product.objects.count()
    low_stock_products = Product.objects.filter(stock__lte=5, is_active=True).order_by('stock')[:6]

    # Revenue over last 7 days (real DB aggregation)
    today = timezone.localdate()
    start_date = today - timedelta(days=6)
    daily_qs = (
        non_cancelled.filter(created_at__date__gte=start_date)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(revenue=Sum('total_amount'), orders=Count('id'))
        .order_by('day')
    )
    daily_map = {row['day']: row for row in daily_qs}

    revenue_labels = []
    revenue_values = []
    order_count_values = []
    for offset in range(7):
        day = start_date + timedelta(days=offset)
        revenue_labels.append(day.strftime('%b %d'))
        row = daily_map.get(day)
        revenue_values.append(float(row['revenue']) if row and row['revenue'] else 0.0)
        order_count_values.append(row['orders'] if row else 0)

    # Order status distribution (real DB aggregation)
    status_counts_qs = Order.objects.values('status').annotate(count=Count('id'))
    status_lookup = {row['status']: row['count'] for row in status_counts_qs}
    status_labels = [label for _, label in Order.STATUS_CHOICES]
    status_values = [status_lookup.get(code, 0) for code, _ in Order.STATUS_CHOICES]

    # Top categories by revenue
    recent_orders = Order.objects.select_related('user').order_by('-created_at')[:6]
    top_products = Product.objects.select_related('category').order_by('-sales_count')[:5]

    return render(
        request,
        'dashboard/home.html',
        {
            'active_tab': 'overview',
            'total_sales': total_sales,
            'total_orders': total_orders,
            'pending_orders': pending_orders,
            'total_customers': total_customers,
            'total_products': total_products,
            'low_stock_products': low_stock_products,
            'recent_orders': recent_orders,
            'top_products': top_products,
            'chart_data': {
                'revenue_labels': revenue_labels,
                'revenue_values': revenue_values,
                'order_count_values': order_count_values,
                'status_labels': status_labels,
                'status_values': status_values,
            },
        },
    )


# ----------------- Products & Inventory CRUD -----------------

@staff_required
def product_list(request):
    query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '').strip()
    stock_filter = request.GET.get('stock', '').strip()

    products = Product.objects.select_related('category').order_by('-created_at')
    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(sku__icontains=query) | Q(category__name__icontains=query)
        )
    if category_id.isdigit():
        products = products.filter(category_id=int(category_id))
    if stock_filter == 'low':
        products = products.filter(stock__gt=0, stock__lte=5)
    elif stock_filter == 'out':
        products = products.filter(stock=0)

    categories = Category.objects.all()
    return render(
        request,
        'dashboard/products_list.html',
        {
            'active_tab': 'products',
            'products': products,
            'categories': categories,
            'query': query,
            'category_id': category_id,
            'stock_filter': stock_filter,
        },
    )


@staff_required
def product_create(request):
    if request.method == 'POST':
        form = DashboardProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save()
            messages.success(request, f'Product "{product.name}" created.')
            return redirect('dashboard:products')
    else:
        form = DashboardProductForm()
    return render(
        request,
        'dashboard/product_form.html',
        {'active_tab': 'products', 'form': form, 'is_edit': False},
    )


@staff_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        form = DashboardProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            product = form.save()
            messages.success(request, f'Product "{product.name}" updated.')
            return redirect('dashboard:products')
    else:
        form = DashboardProductForm(instance=product)
    return render(
        request,
        'dashboard/product_form.html',
        {'active_tab': 'products', 'form': form, 'product': product, 'is_edit': True},
    )


@staff_required
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    name = product.name
    product.delete()
    messages.info(request, f'Product "{name}" deleted.')
    return redirect('dashboard:products')


@staff_required
def inventory_list(request):
    products = Product.objects.select_related('category').order_by('stock', 'name')
    return render(
        request,
        'dashboard/inventory.html',
        {'active_tab': 'inventory', 'products': products},
    )


@staff_required
@require_POST
def inventory_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    try:
        new_stock = int(request.POST.get('stock', product.stock))
        if new_stock < 0:
            raise ValueError
    except ValueError:
        messages.error(request, 'Stock must be a non-negative whole number.')
        return redirect('dashboard:inventory')

    product.stock = new_stock
    product.save(update_fields=['stock', 'updated_at'])
    messages.success(request, f'Updated stock for "{product.name}" to {new_stock}.')
    return redirect('dashboard:inventory')


# ----------------- Categories CRUD -----------------

@staff_required
def category_list(request):
    categories = Category.objects.annotate(product_count=Count('products')).order_by('name')
    return render(
        request,
        'dashboard/categories_list.html',
        {
            'active_tab': 'categories',
            'categories': categories,
            'form': DashboardCategoryForm(),
        },
    )


@staff_required
def category_create(request):
    if request.method == 'POST':
        form = DashboardCategoryForm(request.POST, request.FILES)
        if form.is_valid():
            cat = form.save()
            messages.success(request, f'Category "{cat.name}" created.')
            return redirect('dashboard:categories')
    else:
        form = DashboardCategoryForm()
    return render(
        request,
        'dashboard/category_form.html',
        {'active_tab': 'categories', 'form': form, 'is_edit': False},
    )


@staff_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        form = DashboardCategoryForm(request.POST, request.FILES, instance=category)
        if form.is_valid():
            cat = form.save()
            messages.success(request, f'Category "{cat.name}" updated.')
            return redirect('dashboard:categories')
    else:
        form = DashboardCategoryForm(instance=category)
    return render(
        request,
        'dashboard/category_form.html',
        {'active_tab': 'categories', 'form': form, 'category': category, 'is_edit': True},
    )


@staff_required
@require_POST
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    name = category.name
    try:
        category.delete()
        messages.info(request, f'Category "{name}" deleted.')
    except ProtectedError:
        messages.error(
            request,
            f'Cannot delete "{name}" because it still contains products. Reassign or delete those products first.',
        )
    return redirect('dashboard:categories')


# ----------------- Orders Management -----------------

@staff_required
def order_list(request):
    status_filter = request.GET.get('status', '').strip().upper()
    query = request.GET.get('q', '').strip()

    orders = Order.objects.select_related('user').order_by('-created_at')
    if status_filter in dict(Order.STATUS_CHOICES):
        orders = orders.filter(status=status_filter)
    if query:
        orders = orders.filter(
            Q(order_number__icontains=query)
            | Q(full_name__icontains=query)
            | Q(email__icontains=query)
            | Q(user__username__icontains=query)
        )

    return render(
        request,
        'dashboard/orders_list.html',
        {
            'active_tab': 'orders',
            'orders': orders,
            'status_filter': status_filter,
            'status_choices': Order.STATUS_CHOICES,
            'query': query,
        },
    )


@staff_required
def order_detail(request, pk):
    order = get_object_or_404(
        Order.objects.select_related('user').prefetch_related('items__product'), pk=pk
    )
    if request.method == 'POST':
        previous_status = order.status
        form = OrderStatusUpdateForm(request.POST, instance=order)
        if form.is_valid():
            with transaction.atomic():
                updated_order = form.save(commit=False)
                # If moving into CANCELLED from active status, restore inventory
                if (
                    previous_status != Order.STATUS_CANCELLED
                    and updated_order.status == Order.STATUS_CANCELLED
                ):
                    for item in order.items.select_related('product').all():
                        if item.product_id:
                            prod = Product.objects.select_for_update().get(pk=item.product_id)
                            prod.stock += item.quantity
                            prod.sales_count = max(0, prod.sales_count - item.quantity)
                            prod.save(update_fields=['stock', 'sales_count', 'updated_at'])
                updated_order.save()
            messages.success(request, f'Order {order.order_number} updated.')
            return redirect('dashboard:order_detail', pk=order.pk)
    else:
        form = OrderStatusUpdateForm(instance=order)

    return render(
        request,
        'dashboard/order_detail.html',
        {'active_tab': 'orders', 'order': order, 'form': form},
    )


# ----------------- Customers Management -----------------

@staff_required
def customer_list(request):
    query = request.GET.get('q', '').strip()
    customers = (
        User.objects.filter(is_staff=False)
        .select_related('profile')
        .annotate(
            order_count=Count('orders', distinct=True),
            total_spent=Sum('orders__total_amount', filter=~Q(orders__status=Order.STATUS_CANCELLED)),
        )
        .order_by('-date_joined')
    )
    if query:
        customers = customers.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )

    return render(
        request,
        'dashboard/customers_list.html',
        {'active_tab': 'customers', 'customers': customers, 'query': query},
    )


@staff_required
def customer_detail(request, pk):
    from accounts.models import CustomerProfile

    customer = get_object_or_404(User, pk=pk, is_staff=False)
    CustomerProfile.objects.get_or_create(user=customer)
    orders = customer.orders.order_by('-created_at')
    addresses = customer.addresses.all()
    total_spent = (
        orders.exclude(status=Order.STATUS_CANCELLED).aggregate(total=Sum('total_amount'))['total']
        or Decimal('0.00')
    )
    return render(
        request,
        'dashboard/customer_detail.html',
        {
            'active_tab': 'customers',
            'customer': customer,
            'orders': orders,
            'addresses': addresses,
            'total_spent': total_spent,
        },
    )


@staff_required
@require_POST
def customer_toggle_active(request, pk):
    customer = get_object_or_404(User, pk=pk, is_staff=False)
    customer.is_active = not customer.is_active
    customer.save(update_fields=['is_active'])
    state = 'activated' if customer.is_active else 'deactivated'
    messages.info(request, f'Customer "{customer.username}" has been {state}.')
    return redirect('dashboard:customers')
