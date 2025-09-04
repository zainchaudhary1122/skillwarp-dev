from rest_framework import permissions

class IsSuperUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.is_superuser

class IsManager(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and \
               request.user.groups.filter(name="Manager").exists()

class IsSupportUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and \
               request.user.groups.filter(name="Support Member").exists()

class IsManagerOrSuperUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return IsManager().has_permission(request, view) or IsSuperUser().has_permission(request, view)

class IsAllMembers(permissions.BasePermission):
    def has_permission(self, request, view):
        return IsManagerOrSuperUser().has_permission(request, view) \
            or IsSupportUser().has_permission(request, view)

