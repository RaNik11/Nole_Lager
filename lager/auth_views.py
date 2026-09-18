from django.contrib.auth.views import LoginView, LogoutView
from .models import Aktivitaet


class WarehouseLoginView(LoginView):
    template_name = 'registration/login.html'

    def form_valid(self, form):
        response = super().form_valid(form)
        user = self.request.user
        Aktivitaet.objects.create(
            benutzer=user, benutzername=user.get_username(), aktion='login',
        )
        return response


class WarehouseLogoutView(LogoutView):
    def post(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            Aktivitaet.objects.create(
                benutzer=request.user,
                benutzername=request.user.get_username(), aktion='logout',
            )
        return super().post(request, *args, **kwargs)
