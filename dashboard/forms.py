from django import forms
from accounts.forms import StyledFormMixin
from orders.models import Order
from products.models import Category, Product


class DashboardProductForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Product
        fields = (
            'category', 'name', 'sku', 'short_description', 'description',
            'price', 'discount_price', 'stock', 'image',
            'is_featured', 'is_trending', 'is_best_selling', 'is_special_offer', 'is_active',
        )
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()


class DashboardCategoryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ('name', 'icon', 'description', 'image', 'is_active')
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()


class OrderStatusUpdateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Order
        fields = ('status', 'payment_status')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
