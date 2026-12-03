
from django.conf import settings
from django.http import HttpResponseForbidden


class SepayPublicAccessMiddleware:
    """
    Giới hạn truy cập từ Internet.

    Localhost:
        Cho phép sử dụng website bình thường.

    Ngrok:
        Chỉ cho phép POST đến webhook SePay.

    Các đường dẫn khác:
        Từ chối truy cập.
    """

    LOCAL_HOSTS = {
        "localhost",
        "127.0.0.1",
    }

    WEBHOOK_PATH = "/payments/sepay/webhook/"

    def __init__(self, get_response):

        self.get_response = get_response

    def __call__(self, request):

        host = request.get_host().lower()

        hostname = host.split(":", 1)[0]

        public_host = getattr(
            settings,
            "SEPAY_PUBLIC_HOST",
            "",
        ).strip().lower()

        forwarded_request = any(
            header in request.META
            for header in (
                "HTTP_X_FORWARDED_FOR",
                "HTTP_X_FORWARDED_HOST",
                "HTTP_X_FORWARDED_PROTO",
                "HTTP_FORWARDED",
            )
        )

        # Cho phép truy cập trực tiếp từ localhost.

        if (
            hostname in self.LOCAL_HOSTS
            and not forwarded_request
        ):

            return self.get_response(request)

        # Chỉ cho phép webhook trên tên miền ngrok.

        if (
            public_host
            and hostname == public_host
            and request.path_info == self.WEBHOOK_PATH
            and request.method == "POST"
        ):

            return self.get_response(request)

        # Chặn các truy cập công khai khác.

        return HttpResponseForbidden(
            "Public access is not allowed.",
            content_type="text/plain",
        )
