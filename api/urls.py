from django.urls import path
from .views import *

urlpatterns = [
    path('request-otp/', RequestOTPView.as_view(), name='request-otp'),
    path('verify-otp/', VerifyOTPView.as_view(), name='verify-otp'),
    path('update-profile/', UpdateProfileView.as_view(), name='update-profile'),
    
    path('courses/', CourseListView.as_view(), name='course-list'),
    path('cart/', MyCartView.as_view(), name='my-cart'),
    path('cart/add/', AddToCartView.as_view(), name='add-to-cart'),
    path('cart/apply-discount/', ApplyDiscountView.as_view(), name='apply-discount'),
    path('cart/checkout/', CheckoutView.as_view(), name='checkout'),
    path('my-courses/', MyCoursesView.as_view(), name='my-courses'),
    path('my-payment-history/', MyPaymentHistoryView.as_view(), name='my-payment-history'),
    path('my-notifications/', MyNotificationListView.as_view(), name='my-notifications'),

    path('tickets/', MyTicketListView.as_view(), name='my-tickets'),
    path('tickets/create/', CreateTicketView.as_view(), name='create-ticket'),
    path('tickets/<int:pk>/reply/', ReplyToTicketView.as_view(), name='reply-to-ticket'),

    path('admin/courses/create/', AdminCourseCreateView.as_view(), name='admin-create-course'),
    path('admin/courses/<int:pk>/update/', AdminCourseUpdateView.as_view(), name='admin-update-course'),
    path('admin/courses/<int:pk>/delete/', AdminCourseDeleteView.as_view(), name='admin-delete-course'),
    path('admin/stepped-price/create/', AdminSteppedPriceCreateView.as_view(), name='admin-create-stepped-price'),
    path('admin/enroll/', AdminEnrollUserView.as_view(), name='admin-enroll-user'),
    path('admin/unenroll/', AdminUnenrollUserView.as_view(), name='admin-unenroll-user'),
    path('admin/tickets/', AdminTicketListView.as_view(), name='admin-ticket-list'),
    path('admin/tickets/<int:pk>/reply/', AdminReplyToTicketView.as_view(), name='admin-reply-to-ticket'),
    path('admin/discounts/create/', AdminDiscountCodeCreateView.as_view(), name='admin-create-discount'),
]