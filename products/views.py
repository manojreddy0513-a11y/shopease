from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Case, Count, DecimalField, F, FloatField, Q, Value, When
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import ReviewForm
from .models import Category, Product, Review, Wishlist


def _annotated_products_queryset():
    """Base active Product queryset annotated with effective price and rating metrics."""
    return Product.objects.filter(is_active=True).select_related('category').annotate(
        avg_rating=Coalesce(Avg('reviews__rating'), Value(0.0), output_field=FloatField()),
        total_reviews=Count('reviews', distinct=True),
        computed_price=Case(
            When(discount_price__isnull=False, discount_price__lt=F('price'), then=F('discount_price')),
            default=F('price'),
            output_field=DecimalField(max_digits=10, decimal_places=2),
        ),
    )


def _user_wishlist_ids(user):
    if not user.is_authenticated:
        return set()
    return set(Wishlist.objects.filter(user=user).values_list('product_id', flat=True))


def home(request):
    """Storefront homepage combined with the full searchable product catalog."""
    base_qs = _annotated_products_queryset()
    categories = Category.objects.filter(is_active=True).annotate(
        product_count=Count('products', filter=Q(products__is_active=True))
    )[:8]

    featured_products = base_qs.filter(is_featured=True)[:4]
    trending_products = base_qs.filter(is_trending=True)[:4]
    best_selling_products = base_qs.filter(is_best_selling=True).order_by('-sales_count')[:4]
    special_offers = base_qs.filter(
        Q(is_special_offer=True) | Q(discount_price__isnull=False)
    )[:4]

    catalog_products = _annotated_products_queryset()
    query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    min_price_raw = request.GET.get('min_price', '').strip()
    max_price_raw = request.GET.get('max_price', '').strip()
    sort_by = request.GET.get('sort', 'newest').strip()

    if query:
        catalog_products = catalog_products.filter(
            Q(name__icontains=query)
            | Q(short_description__icontains=query)
            | Q(description__icontains=query)
            | Q(sku__icontains=query)
            | Q(category__name__icontains=query)
        )
    if category_slug:
        catalog_products = catalog_products.filter(category__slug=category_slug)
    if request.GET.get('deals') == '1':
        catalog_products = catalog_products.filter(Q(is_special_offer=True) | Q(discount_price__isnull=False))
    if request.GET.get('in_stock') == '1':
        catalog_products = catalog_products.filter(stock__gt=0)

    try:
        if min_price_raw:
            catalog_products = catalog_products.filter(computed_price__gte=Decimal(min_price_raw))
    except InvalidOperation:
        pass
    try:
        if max_price_raw:
            catalog_products = catalog_products.filter(computed_price__lte=Decimal(max_price_raw))
    except InvalidOperation:
        pass

    catalog_sort_options = {
        'popular': '-sales_count',
        'price_asc': 'computed_price',
        'price_desc': '-computed_price',
        'rating': '-avg_rating',
        'newest': '-created_at',
    }
    catalog_products = catalog_products.order_by(catalog_sort_options.get(sort_by, '-created_at'))

    return render(
        request,
        'products/home.html',
        {
            'categories': categories,
            'featured_products': featured_products,
            'trending_products': trending_products,
            'best_selling_products': best_selling_products,
            'special_offers': special_offers,
            'catalog_products': catalog_products,
            'query': query,
            'category_slug': category_slug,
            'min_price': min_price_raw,
            'max_price': max_price_raw,
            'sort_by': sort_by,
            'deals_only': request.GET.get('deals') == '1',
            'in_stock_only': request.GET.get('in_stock') == '1',
            'wishlist_ids': _user_wishlist_ids(request.user),
        },
    )


def catalog(request):
    """Keep catalog links working by opening the combined homepage catalog."""
    params = request.GET.copy()
    return redirect(f"/?{params.urlencode()}#all-products" if params else "/#all-products")


def product_detail(request, slug):
    """Product detail page with stock, pricing, related items, wishlist, and reviews."""
    product = get_object_or_404(
        Product.objects.select_related('category'), slug=slug, is_active=True
    )
    reviews = product.reviews.select_related('user').all()
    related_products = (
        _annotated_products_queryset()
        .filter(category=product.category)
        .exclude(pk=product.pk)[:4]
    )

    user_review = None
    review_form = ReviewForm()
    in_wishlist = False
    if request.user.is_authenticated:
        user_review = Review.objects.filter(product=product, user=request.user).first()
        if user_review:
            review_form = ReviewForm(instance=user_review)
        in_wishlist = Wishlist.objects.filter(user=request.user, product=product).exists()

    return render(
        request,
        'products/detail.html',
        {
            'product': product,
            'reviews': reviews,
            'related_products': related_products,
            'review_form': review_form,
            'user_review': user_review,
            'in_wishlist': in_wishlist,
            'wishlist_ids': _user_wishlist_ids(request.user),
        },
    )


@login_required
@require_POST
def submit_review(request, slug):
    """Create or update the logged-in customer's review for a product."""
    product = get_object_or_404(Product, slug=slug, is_active=True)
    existing = Review.objects.filter(product=product, user=request.user).first()
    form = ReviewForm(request.POST, instance=existing)
    if form.is_valid():
        review = form.save(commit=False)
        review.product = product
        review.user = request.user
        review.save()
        messages.success(
            request,
            'Your review has been updated.' if existing else 'Thank you! Your review has been posted.',
        )
    else:
        messages.error(request, 'Please provide a valid rating (1-5), title, and comment.')
    return redirect('products:detail', slug=product.slug)


@login_required
def wishlist_view(request):
    """Display the logged-in user's saved wishlist items."""
    items = (
        Wishlist.objects.filter(user=request.user, product__is_active=True)
        .select_related('product', 'product__category')
    )
    return render(request, 'products/wishlist.html', {'wishlist_items': items})


@require_POST
def wishlist_toggle(request, product_id):
    """Toggle a product in the user's wishlist (supports AJAX and standard POST)."""
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if not request.user.is_authenticated:
        login_url = f"{reverse('accounts:login')}?next={request.META.get('HTTP_REFERER', '/')}"
        if is_ajax:
            return JsonResponse({'status': 'auth_required', 'login_url': login_url}, status=401)
        return redirect(login_url)

    product = get_object_or_404(Product, pk=product_id, is_active=True)
    existing = Wishlist.objects.filter(user=request.user, product=product).first()
    if existing:
        existing.delete()
        in_wishlist = False
        msg = f'Removed "{product.name}" from your wishlist.'
    else:
        Wishlist.objects.create(user=request.user, product=product)
        in_wishlist = True
        msg = f'Added "{product.name}" to your wishlist.'

    wishlist_count = Wishlist.objects.filter(user=request.user).count()

    if is_ajax:
        return JsonResponse(
            {
                'status': 'ok',
                'in_wishlist': in_wishlist,
                'wishlist_count': wishlist_count,
                'message': msg,
            }
        )

    messages.info(request, msg)
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or ''
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect('products:wishlist')
