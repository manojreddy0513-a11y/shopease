from django.urls import path
from . import views

app_name = 'products'

urlpatterns = [
    path('', views.home, name='home'),
    path('shop/', views.catalog, name='catalog'),
    path('product/<slug:slug>/', views.product_detail, name='detail'),
    path('product/<slug:slug>/review/', views.submit_review, name='submit_review'),
    path('wishlist/', views.wishlist_view, name='wishlist'),
    path('wishlist/toggle/<int:product_id>/', views.wishlist_toggle, name='wishlist_toggle'),
]
