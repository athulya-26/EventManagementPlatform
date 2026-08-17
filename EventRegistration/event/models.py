import qrcode
from io import BytesIO
from django.core.files import File
import uuid
from django.db import models
from django.contrib.auth.models import User

class Category(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, default='Active')

    def __str__(self):
        return self.name

class Event(models.Model):
    name = models.CharField(max_length=200)
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    venue = models.CharField(max_length=200, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, default='Active')
    allocated_budget = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    actual_expenses = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    sponsorship_revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)

    @property
    def budget_utilization_percentage(self):
        """Automatically calculates what percentage of the budget has been spent."""
        if self.allocated_budget > 0:
            percentage = (self.actual_expenses / self.allocated_budget) * 100
            return min(percentage, 100) # Caps at 100% for the progress bar UI
        return 0

    def __str__(self):
        return self.name

    def get_participant_count(self):
        from .models import Registration
        return Registration.objects.filter(event=self).count()

    def get_wishlist_count(self):
        from .models import Wishlist
        return Wishlist.objects.filter(event=self).count()

class Registration(models.Model):
    full_name = models.CharField(max_length=100)
    email = models.EmailField()
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    registered_on = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, default='Confirmed')
    ticket_id = models.UUIDField(default=uuid.uuid4, editable=False)
    qr_code = models.ImageField(upload_to='qr_codes/', blank=True, null=True)
    is_checked_in = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        # If this registration doesn't have a QR code yet, generate one!
        if not self.qr_code:
            qr = qrcode.QRCode(version=1, box_size=10, border=5)
            
            # Embed the unique ticket ID inside the QR code
            qr.add_data(str(self.ticket_id))
            qr.make(fit=True)
            
            # Create the image
            img = qr.make_image(fill_color="black", back_color="white")
            
            # Save the image file to the database
            buffer = BytesIO()
            img.save(buffer, format="PNG")
            file_name = f"ticket_{self.ticket_id}.png"
            self.qr_code.save(file_name, File(buffer), save=False)
            
        # Continue with the normal save process
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.email} - {self.event.name}"


class Wishlist(models.Model):
    user_email = models.EmailField()
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user_email} saved {self.event.name}"

class Notification(models.Model):
    user_email = models.EmailField()
    message = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Notification for {self.user_email}"

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    profile_picture = models.ImageField(upload_to='profile_pics/', blank=True, null=True)
    
    # New Professional Features (Corrected max_length)
    job_title = models.CharField(max_length=100, blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    timezone = models.CharField(max_length=50, default='Asia/Kolkata')
    email_notifications = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.username} Profile"