from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('password-change/', views.ShopEasePasswordChangeView.as_view(), name='password_change'),
    path('password-reset/', views.ShopEasePasswordResetView.as_view(), name='password_reset'),
    path('password-reset/done/', views.ShopEasePasswordResetDoneView.as_view(), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', views.ShopEasePasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('reset/done/', views.ShopEasePasswordResetCompleteView.as_view(), name='password_reset_complete'),
    path('addresses/add/', views.address_create, name='address_create'),
    path('addresses/<int:pk>/edit/', views.address_edit, name='address_edit'),
    path('addresses/<int:pk>/delete/', views.address_delete, name='address_delete'),
    path('addresses/<int:pk>/default/', views.address_set_default, name='address_set_default'),
]
