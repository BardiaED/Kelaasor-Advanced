from rest_framework import serializers
from .models import (
    Course, Cart, Enrollment, Profile, Section, Content,
    Ticket, TicketMessage, User, DiscountCode, SteppedPrice, Payment,
    Notification
)
from decimal import Decimal

class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ('full_name', 'is_profile_complete')

class ContentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Content
        fields = ('title', 'video_url', 'file_url')

class SectionSerializer(serializers.ModelSerializer):
    contents = ContentSerializer(many=True, read_only=True)
    class Meta:
        model = Section
        fields = ('title', 'contents')

class SteppedPriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = SteppedPrice
        fields = '__all__'

class CourseSerializer(serializers.ModelSerializer):
    sections = SectionSerializer(many=True, read_only=True)
    stepped_prices = SteppedPriceSerializer(many=True, read_only=True)
    class Meta:
        model = Course
        fields = (
            'id', 'name', 'instructor', 'price', 'course_type',
            'registration_deadline', 'access_duration_days', 'sections',
            'stepped_prices'
        )

class DiscountCodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DiscountCode
        fields = '__all__'

class CartSerializer(serializers.ModelSerializer):
    courses = CourseSerializer(many=True, read_only=True)
    discount_code = DiscountCodeSerializer(read_only=True)
    total_price = serializers.SerializerMethodField()
    final_price = serializers.SerializerMethodField()
    discount_amount = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = (
            'id', 'user', 'courses', 'discount_code',
            'total_price', 'discount_amount', 'final_price'
        )
    
    def get_total_price(self, obj):
        return sum(course.price for course in obj.courses.all())

    def get_discount_amount(self, obj):
        total_price = self.get_total_price(obj)
        if not obj.discount_code:
            return Decimal('0.00')
        code = obj.discount_code
        discount = Decimal('0.00')
        if code.discount_type == 'FIXED':
            discount = code.value
        elif code.discount_type == 'PERCENT':
            discount = total_price * (code.value / 100)
        return min(discount, total_price)

    def get_final_price(self, obj):
        total_price = self.get_total_price(obj)
        discount_amount = self.get_discount_amount(obj)
        return total_price - discount_amount

class EnrollmentSerializer(serializers.ModelSerializer):
    course = CourseSerializer()
    class Meta:
        model = Enrollment
        fields = ('id', 'course', 'purchase_date', 'access_expiration_date', 'final_price', 'payment')

class PaymentSerializer(serializers.ModelSerializer):
    enrollments = EnrollmentSerializer(many=True, read_only=True)
    class Meta:
        model = Payment
        fields = ('id', 'user', 'total_amount', 'timestamp', 'enrollments')

class UserSimpleSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('username',)

class TicketMessageSerializer(serializers.ModelSerializer):
    user = UserSimpleSerializer(read_only=True)
    class Meta:
        model = TicketMessage
        fields = ('user', 'message', 'timestamp')

class TicketSerializer(serializers.ModelSerializer):
    user = UserSimpleSerializer(read_only=True)
    messages = TicketMessageSerializer(many=True, read_only=True)
    class Meta:
        model = Ticket
        fields = ('id', 'user', 'title', 'department', 'status', 'created_at', 'messages')

class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ('id', 'title', 'message', 'created_at', 'is_read')