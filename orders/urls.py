from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('', views.order_history, name='history'),
    path('checkout/', views.checkout_view, name='checkout'),
    path('payment/test/', views.test_payment_view, name='test_payment'),
    path('<str:order_number>/confirmation/', views.order_confirmation, name='confirmation'),
    path('<str:order_number>/cancel/', views.order_cancel, name='cancel'),
    path('<str:order_number>/', views.order_detail, name='detail'),
]
