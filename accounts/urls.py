from django.urls import path
from .views import signup_view, login_view, logout_view, dashboard_view, edit_profile_view, generate_qr_code

urlpatterns = [
    path('signup/', signup_view, name='signup'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('dashboard/', dashboard_view, name='dashboard'),
    path('edit-profile/', edit_profile_view, name='edit_profile'),
    path('generate-qr/', generate_qr_code, name='generate_qr'),
]