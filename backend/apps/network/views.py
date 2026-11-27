import hmac

from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Site
from .services import record_heartbeat


@csrf_exempt
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def heartbeat(request):
    """Each MikroTik posts here every minute with its stats (see network/mikrotik/zynet-ccr2004.rsc)."""
    token = request.headers.get("X-Site-Token", "")
    site = Site.objects.filter(heartbeat_token=token).first() if token else None
    if not site or not hmac.compare_digest(site.heartbeat_token, token):
        return Response(status=403)
    record_heartbeat(site, request.data if isinstance(request.data, dict) else {})
    return Response({"ok": True})
