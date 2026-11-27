class SecurityHeadersMiddleware:
    """Adds a strict Content-Security-Policy and related headers to every response."""

    CSP = (
        "default-src 'self'; img-src 'self' data: blob:; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'"
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", self.CSP)
        response.setdefault("Permissions-Policy", "camera=(self), geolocation=(self), microphone=()")
        response.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        return response


def client_ip(request):
    # Behind a trusted reverse proxy, set it to put the real client IP in REMOTE_ADDR.
    return request.META.get("REMOTE_ADDR")
