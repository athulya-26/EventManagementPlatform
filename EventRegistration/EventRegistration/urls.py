from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from event import views 
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Login & Logout
    path('', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    # NEW ROUTES
    path('register/', views.register, name='register'),
    path('router/', views.dashboard_router, name='dashboard_router'),
    path('participant-dashboard/', views.participant_dashboard, name='participant_dashboard'),
    path('logout/', views.custom_logout, name='logout'),
    
    # --- NEW: Participant Ticket Portal ---
    path('my-tickets/', views.participant_portal, name='participant_portal'),
    path('api/scan-ticket/', views.scan_ticket_api, name='scan_ticket_api'),
    
    # Admin & Dashboard
    path('admin/', admin.site.urls),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/<str:page>/', views.template_page, name='dashboard_page'),
    path('notification/read/<int:notif_id>/', views.mark_notification_read, name='mark_notification_read'),
    # Add this right below your other dashboard/participant paths
    path('ticket/<int:ticket_id>/', views.ticket_detail, name='ticket_detail'),
    # Add this with your other paths
    path('api/chatbot/', views.chatbot_api, name='chatbot_api'),
]

# Serve media files (like QR codes)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)