from celery import shared_task
from time import sleep

@shared_task(bind=True)
def send_otp_sms(self, phone_number, message):
    sleep(5)
    print(f"SMS sent to {phone_number}: '{message}'")
    return "SMS Task Complete"

@shared_task(bind=True)
def send_ticket_reply_notification(self, phone_number, ticket_title):
    message = f"You have a new reply on your ticket: '{ticket_title}'"
    sleep(3)
    print(f"SMS sent to {phone_number}: '{message}'")
    return "Ticket SMS sent"