
from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('register/', views.register_customer, name='register'),
    path('staff/scan/', views.StaffScanView.as_view(), name='staff_scan'),
    path('customer/', views.customer_portal, name='customer_portal'),
    path('staff/subscriptions/', views.SubscriptionRegisterView.as_view(), name='subscriptions'),
    path('staff/parking_lot_layout/', views.parkinglotlayoutView.as_view(), name='parkinglotlayout'),
    path('logout/', views.logout_view, name='logout'),

    path('', views.index, name='index'),


]