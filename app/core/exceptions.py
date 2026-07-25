from __future__ import annotations


class DomainError(Exception):
    def __init__(
        self,
        detail: str,
        *,
        status_code: int = 400,
        code: str = "business_rule_violation",
        title: str = "Business rule violation",
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code
        self.code = code
        self.title = title


class NotFoundError(DomainError):
    def __init__(self, detail: str = "Resource not found") -> None:
        super().__init__(detail, status_code=404, code="not_found", title="Resource not found")


class ConflictError(DomainError):
    def __init__(self, detail: str, code: str = "conflict") -> None:
        super().__init__(detail, status_code=409, code=code, title="Conflict")


class ForbiddenError(DomainError):
    def __init__(self, detail: str = "You do not have permission to perform this action") -> None:
        super().__init__(detail, status_code=403, code="forbidden", title="Forbidden")


class UnauthorizedError(DomainError):
    def __init__(self, detail: str = "Invalid or expired credentials") -> None:
        super().__init__(detail, status_code=401, code="unauthorized", title="Unauthorized")
