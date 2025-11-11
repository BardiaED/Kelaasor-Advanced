from rest_framework.views import APIView
from rest_framework.generics import ListAPIView, DestroyAPIView, UpdateAPIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from .models import (
    Course, Cart, Enrollment, Profile, Section, Content,
    Ticket, TicketMessage, DiscountCode, SteppedPrice, Payment,
    Notification
)
from .serializers import (
    CourseSerializer, CartSerializer, EnrollmentSerializer, ProfileSerializer,
    TicketSerializer, DiscountCodeSerializer, SteppedPriceSerializer,
    PaymentSerializer, NotificationSerializer
)
from django.contrib.auth.models import User
from .tasks import send_otp_sms, send_ticket_reply_notification
from django.core.cache import cache
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
import random

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter

from .permissions import IsSupportTeamUser

class RequestOTPView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        phone_number = request.data.get('phone_number')
        if not phone_number:
            return Response({"detail": "Phone number is required."})
        otp = random.randint(1000, 9999)
        cache_key = f"otp_{phone_number}"
        cache.set(cache_key, otp, timeout=180)
        message = f"Your Kelaasor verification code is: {otp}"
        send_otp_sms.delay(phone_number, message)
        return Response({"detail": "OTP sent."})

class VerifyOTPView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        phone_number = request.data.get('phone_number')
        input_otp = request.data.get('otp')
        cache_key = f"otp_{phone_number}"
        saved_otp = cache.get(cache_key)
        if not saved_otp or int(input_otp) != saved_otp:
            return Response({"detail": "Invalid or expired OTP."})
        user, created = User.objects.get_or_create(username=phone_number)
        if created:
            user.set_unusable_password()
            user.save()
            Cart.objects.create(user=user)
            Profile.objects.create(user=user)
            Notification.objects.create(
                user=user,
                title="Welcome to Kelaasor!",
                message="Your account has been successfully created."
            )
        cache.delete(cache_key)
        return Response({"detail": "User registered successfully. Please set a password, then log in."})

class UpdateProfileView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        profile = Profile.objects.get(user=request.user)
        full_name = request.data.get('full_name')
        if not full_name:
            return Response({"detail": "Full name is required."})
        profile.full_name = full_name
        profile.is_profile_complete = True
        profile.save()
        serializer = ProfileSerializer(profile)
        return Response(serializer.data)

class CourseListView(ListAPIView):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_fields = ['course_type']
    search_fields = ['name', 'instructor']

class MyCartView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        cart = Cart.objects.get(user=request.user)
        serializer = CartSerializer(cart)
        return Response(serializer.data)

class AddToCartView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        course_id = request.data.get('course_id')
        course = Course.objects.get(id=course_id)
        cart = Cart.objects.get(user=request.user)
        if Enrollment.objects.filter(user=request.user, course=course).exists():
            return Response({"detail": "You have already purchased this course."})
        if cart.courses.filter(id=course.id).exists():
            return Response({"detail": "This course is already in your cart."})
        if course.course_type == 'ONLINE':
            if timezone.now() > course.registration_deadline:
                return Response({"detail": "The registration deadline for this online course has passed."})
        cart.courses.add(course)
        return Response({"detail": f"'{course.name}' added to your cart."})

class ApplyDiscountView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        cart = Cart.objects.get(user=request.user)
        code_str = request.data.get('code')
        if not code_str:
            cart.discount_code = None
            cart.save()
            return Response({"detail": "Discount code removed."})
        try:
            discount_code = DiscountCode.objects.get(code=code_str)
        except DiscountCode.DoesNotExist:
            return Response({"detail": "Invalid discount code."})
        if discount_code.valid_from > timezone.now() or discount_code.valid_to < timezone.now():
            return Response({"detail": "This code is not active at this time."})
        if discount_code.usage_count >= discount_code.max_usage:
            return Response({"detail": "This code has reached its usage limit."})
        if discount_code.applies_to_user and discount_code.applies_to_user != request.user:
            return Response({"detail": "This code is not valid for your account."})
        cart.discount_code = discount_code
        cart.save()
        serializer = CartSerializer(cart)
        return Response(serializer.data)

class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get_price_for_quantity(self, course, quantity):
        try:
            stepped_price = SteppedPrice.objects.get(
                course=course,
                min_quantity__lte=quantity,
                max_quantity__gte=quantity
            )
            return stepped_price.price_per_person
        except SteppedPrice.DoesNotExist:
            return course.price

    def post(self, request):
        profile = Profile.objects.get(user=request.user)
        if not profile.is_profile_complete:
            return Response({"detail": "Please complete your profile before checking out."})
        cart = Cart.objects.get(user=request.user)
        courses_in_cart = cart.courses.all()
        if not courses_in_cart:
            return Response({"detail": "Your cart is empty."})
        group_usernames = request.data.get('group_usernames', [])
        all_users = [request.user]
        for username in group_usernames:
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_unusable_password()
                user.save()
                Cart.objects.create(user=user)
                Profile.objects.create(user=user)
            all_users.append(user)
        purchase_quantity = len(all_users)
        total_bill = Decimal('0.00')
        new_enrollments = []
        for course in courses_in_cart:
            price_per_person = self.get_price_for_quantity(course, purchase_quantity)
            if cart.discount_code:
                if cart.discount_code.discount_type == 'FIXED':
                    price_per_person -= cart.discount_code.value / purchase_quantity
                elif cart.discount_code.discount_type == 'PERCENT':
                    price_per_person *= (1 - (cart.discount_code.value / 100))
            course_total_for_group = price_per_person * purchase_quantity
            total_bill += course_total_for_group
            expiration_date = None
            if course.course_type == 'OFFLINE' and course.access_duration_days:
                expiration_date = timezone.now() + timedelta(days=course.access_duration_days)
            for user in all_users:
                enrollment = Enrollment.objects.create(
                    user=user,
                    course=course,
                    access_expiration_date=expiration_date,
                    final_price=price_per_person
                )
                new_enrollments.append(enrollment)
        
        payment = Payment.objects.create(user=request.user, total_amount=total_bill)
        for enrollment in new_enrollments:
            enrollment.payment = payment
            enrollment.save()
            
        if cart.discount_code:
            cart.discount_code.usage_count += 1
            cart.discount_code.save()
            
        cart.courses.clear()
        cart.discount_code = None
        cart.save()

        for user in all_users:
            Notification.objects.create(
                user=user,
                title="Purchase Successful",
                message=f"You have been successfully enrolled in {len(courses_in_cart)} new course(s)."
            )
        
        return Response({"detail": "Purchase successful! Courses added to dashboards.", "total_billed": total_bill})

class MyCoursesView(ListAPIView):
    serializer_class = EnrollmentSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Enrollment.objects.filter(user=self.request.user)

class MyPaymentHistoryView(ListAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Payment.objects.filter(user=self.request.user).order_by('-timestamp')

class MyNotificationListView(ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).order_by('-created_at')

class MyTicketListView(ListAPIView):
    serializer_class = TicketSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        return Ticket.objects.filter(user=self.request.user)

class CreateTicketView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        title = request.data.get('title')
        department = request.data.get('department')
        message_text = request.data.get('message')
        enrollment_id = request.data.get('enrollment_id')
        enrollment = None
        if enrollment_id:
            enrollment = Enrollment.objects.get(id=enrollment_id, user=request.user)
        new_ticket = Ticket.objects.create(
            user=request.user,
            title=title,
            department=department,
            enrollment=enrollment
        )
        TicketMessage.objects.create(
            ticket=new_ticket,
            user=request.user,
            message=message_text
        )
        return Response({"detail": "Your ticket has been created."})

class ReplyToTicketView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request, pk):
        ticket = Ticket.objects.get(pk=pk, user=request.user)
        message_text = request.data.get('message')
        if ticket.status == 'CLOSED':
            return Response({"detail": "This ticket is closed."})
        TicketMessage.objects.create(
            ticket=ticket,
            user=request.user,
            message=message_text
        )
        return Response({"detail": "Your reply has been added."})

class AdminCourseCreateView(APIView):
    permission_classes = [IsAdminUser]
    def post(self, request):
        name = request.data.get('name')
        instructor = request.data.get('instructor')
        price = request.data.get('price')
        course_type = request.data.get('course_type')
        course = Course.objects.create(
            name=name,
            instructor=instructor,
            price=price,
            course_type=course_type
        )
        if course_type == 'ONLINE':
            deadline = request.data.get('registration_deadline')
            course.registration_deadline = deadline
        if course_type == 'OFFLINE':
            duration = request.data.get('access_duration_days')
            course.access_duration_days = duration
        course.save()
        return Response({"detail": "Course created successfully."})

class AdminCourseUpdateView(UpdateAPIView):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    permission_classes = [IsAdminUser]

class AdminCourseDeleteView(DestroyAPIView):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    permission_classes = [IsAdminUser]

class AdminSteppedPriceCreateView(APIView):
    permission_classes = [IsAdminUser]
    def post(self, request):
        serializer = SteppedPriceSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors)

class AdminEnrollUserView(APIView):
    permission_classes = [IsAdminUser]
    def post(self, request):
        user_id = request.data.get('user_id')
        course_id = request.data.get('course_id')
        user = User.objects.get(id=user_id)
        course = Course.objects.get(id=course_id)
        Enrollment.objects.create(user=user, course=course)
        return Response({"detail": f"User {user.username} has been manually enrolled in {course.name}."})
        
class AdminUnenrollUserView(APIView):
    permission_classes = [IsAdminUser]
    
    def post(self, request):
        user_id = request.data.get('user_id')
        course_id = request.data.get('course_id')
        
        user = User.objects.get(id=user_id)
        course = Course.objects.get(id=course_id)
        
        enrollments = Enrollment.objects.filter(user=user, course=course)
        
        enrollments.delete()
        return Response({"detail": f"User {user.username} has been unenrolled from {course.name}."})

class AdminTicketListView(ListAPIView):
    queryset = Ticket.objects.all().order_by('-created_at')
    serializer_class = TicketSerializer
    permission_classes = [IsSupportTeamUser]

class AdminReplyToTicketView(APIView):
    permission_classes = [IsSupportTeamUser]
    def post(self, request, pk):
        ticket = Ticket.objects.get(pk=pk)
        message_text = request.data.get('message')
        TicketMessage.objects.create(
            ticket=ticket,
            user=request.user,
            message=message_text
        )
        ticket_owner = ticket.user
        send_ticket_reply_notification.delay(ticket_owner.username, ticket.title)
        
        Notification.objects.create(
            user=ticket_owner,
            title="You have a new reply on your ticket",
            message=f"A support agent replied to your ticket: '{ticket.title}'"
        )
        
        return Response({"detail": "Your reply has been added and the user has been notified."})

class AdminDiscountCodeCreateView(APIView):
    permission_classes = [IsAdminUser]
    def post(self, request):
        serializer = DiscountCodeSerializer(data=request.data)
        if serializer.is_valid():
            new_code = serializer.save()
            
            message_title = f"New Offer! Use code {new_code.code}"
            message_body = f"Get {new_code.value}% off!"
            if new_code.discount_type == 'FIXED':
                message_body = f"Get ${new_code.value} off!"
            
            all_users = User.objects.filter(is_superuser=False, is_staff=False)
            for user in all_users:
                Notification.objects.create(user=user, title=message_title, message=message_body)

            return Response(serializer.data)
        return Response(serializer.errors)