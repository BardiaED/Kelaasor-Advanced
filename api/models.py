from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

class Course(models.Model):
    COURSE_TYPE_CHOICES = [
        ('ONLINE', 'Online'),
        ('OFFLINE', 'Offline'),
    ]
    name = models.CharField(max_length=200)
    instructor = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    course_type = models.CharField(max_length=10, choices=COURSE_TYPE_CHOICES)
    registration_deadline = models.DateTimeField(null=True, blank=True)
    access_duration_days = models.PositiveIntegerField(null=True, blank=True)

    def __str__(self):
        return self.name

class SteppedPrice(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='stepped_prices')
    min_quantity = models.PositiveIntegerField()
    max_quantity = models.PositiveIntegerField()
    price_per_person = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.course.name}: {self.min_quantity}-{self.max_quantity} people at ${self.price_per_person}"

class Section(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='sections')
    title = models.CharField(max_length=200)

    def __str__(self):
        return f"{self.title} (in {self.course.name})"

class Content(models.Model):
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='contents')
    title = models.CharField(max_length=200)
    video_url = models.URLField(null=True, blank=True)
    file_url = models.URLField(null=True, blank=True)

    def __str__(self):
        return self.title

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    full_name = models.CharField(max_length=100, blank=True)
    is_profile_complete = models.BooleanField(default=False)

    def __str__(self):
        return f"Profile for {self.user.username}"

class DiscountCode(models.Model):
    DISCOUNT_TYPE_CHOICES = [
        ('PERCENT', 'Percentage'),
        ('FIXED', 'Fixed Amount'),
    ]
    
    code = models.CharField(max_length=50, unique=True)
    discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPE_CHOICES)
    value = models.DecimalField(max_digits=10, decimal_places=2)
    valid_from = models.DateTimeField()
    valid_to = models.DateTimeField()
    max_usage = models.PositiveIntegerField(default=1)
    usage_count = models.PositiveIntegerField(default=0)
    applies_to_course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, blank=True)
    applies_to_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return self.code

class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    courses = models.ManyToManyField(Course, blank=True)
    discount_code = models.ForeignKey(DiscountCode, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"Cart for {self.user.username}"

class Payment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payments')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Payment of ${self.total_amount} by {self.user.username}"

class Enrollment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='enrollments')
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    purchase_date = models.DateTimeField(auto_now_add=True)
    access_expiration_date = models.DateTimeField(null=True, blank=True)
    final_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    payment = models.ForeignKey(Payment, on_delete=models.SET_NULL, null=True, related_name='enrollments')

    def __str__(self):
        return f"{self.user.username} enrolled in {self.course.name}"

class Ticket(models.Model):
    DEPARTMENT_CHOICES = [
        ('FINANCE', 'Finance'),
        ('SUPPORT', 'Support'),
        ('EDUCATION', 'Education'),
    ]
    STATUS_CHOICES = [
        ('OPEN', 'Open'),
        ('CLOSED', 'Closed'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tickets')
    enrollment = models.ForeignKey(Enrollment, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=255)
    department = models.CharField(max_length=10, choices=DEPARTMENT_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='OPEN')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Ticket {self.id}: {self.title} by {self.user.username}"

class TicketMessage(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='messages')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Message by {self.user.username} on ticket {self.ticket.id}"

class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=255)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"Notification for {self.user.username}: {self.title}"