from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model

class EmailOrUsernameModelBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        
        try:
            # If the user typed an email address, search by email
            if '@' in username:
                user = UserModel.objects.get(email=username)
            # Otherwise, search by username
            else:
                user = UserModel.objects.get(username=username)
        except UserModel.DoesNotExist:
            return None

        # Check if the password matches
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None