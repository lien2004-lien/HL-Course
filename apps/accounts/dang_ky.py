from django.contrib import messages
from django.shortcuts import redirect, render

from .forms import RegisterForm


def register_view(request):

    # Nếu đã đăng nhập thì không cho đăng ký lại
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":

        form = RegisterForm(request.POST)

        if form.is_valid():

            form.save()

            messages.success(
                request,
                "Đăng ký tài khoản thành công. "
                "Vui lòng đăng nhập bằng Gmail."
            )

            return redirect("accounts:login")

    else:
        form = RegisterForm()

    return render(
        request,
        "accounts/register.html",
        {
            "form": form,
        },
    )