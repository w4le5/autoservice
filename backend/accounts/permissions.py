"""Role-based permission classes.

The role is always read from `request.user` (the database), never from the
token payload, so a role change or a block takes effect immediately.
"""
from rest_framework.permissions import BasePermission

from .models import User


class HasRole(BasePermission):
    """Allow access only to authenticated users with `required_role`."""

    required_role = None

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.role == self.required_role
        )


class IsClient(HasRole):
    required_role = User.Role.CLIENT


class IsMechanic(HasRole):
    required_role = User.Role.MECHANIC


class IsAdminRole(HasRole):
    required_role = User.Role.ADMIN
