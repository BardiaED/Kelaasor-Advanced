from django.contrib import admin
from .models import (
    Course, Cart, Enrollment, Profile, Section, Content,
    Ticket, TicketMessage, DiscountCode, SteppedPrice, Payment,
    Notification
)

admin.site.register(Course)
admin.site.register(SteppedPrice)
admin.site.register(Section)
admin.site.register(Content)
admin.site.register(Profile)
admin.site.register(Cart)
admin.site.register(Enrollment)
admin.site.register(Ticket)
admin.site.register(TicketMessage)
admin.site.register(DiscountCode)
admin.site.register(Payment)
admin.site.register(Notification)