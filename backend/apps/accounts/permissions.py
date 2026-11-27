from rest_framework.permissions import BasePermission


class IsCustomer(BasePermission):
    """Signed-in user who has a customer profile."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and hasattr(request.user, "customer"))


class HasRole(BasePermission):
    """Use as HasRole.of("finance", "admin")."""

    roles: tuple = ()

    @classmethod
    def of(cls, *roles):
        return type("HasRole_" + "_".join(roles), (cls,), {"roles": roles})

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.role in self.roles or user.role == "owner"))
