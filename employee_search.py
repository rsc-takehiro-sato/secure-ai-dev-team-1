"""Secure, framework-agnostic employee search service.

The caller must pass a principal established by the application's authentication
middleware. Department scope is resolved by the server-side authorization service;
clients must never supply a department ID.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence


class InvalidSearchInput(ValueError):
    """The search term or result limit is invalid."""


class AuthenticationRequired(PermissionError):
    """No authenticated principal was supplied."""


class AccessDenied(PermissionError):
    """The principal is not an ordinary employee allowed to search."""


class NoEmployeesFound(LookupError):
    """The valid search completed successfully but matched no employees."""


class EmployeeSearchFailure(RuntimeError):
    """Authorization or data access failed unexpectedly."""


@dataclass(frozen=True)
class EmployeePrincipal:
    """Identity populated by trusted authentication middleware."""

    user_id: str
    role: str
    is_authenticated: bool = True


@dataclass(frozen=True)
class EmployeeSearchResult:
    """Allowlisted employee fields returned to the caller."""

    name: str
    work_email: str


class DepartmentAuthorizer(Protocol):
    def authorized_department_for(self, user_id: str) -> str:
        """Return the employee's authorized department or raise AccessDenied."""
        ...


class EmployeeRepository(Protocol):
    def search_in_department(
        self, *, department_id: str, query: str, limit: int
    ) -> Sequence[object]:
        """Search with parameterized SQL and enforce the department and limit."""
        ...


def search_employees(
    *,
    principal: EmployeePrincipal | None,
    query: str,
    limit: int,
    authorizer: DepartmentAuthorizer,
    repository: EmployeeRepository,
) -> list[EmployeeSearchResult]:
    """Search only the authenticated employee's authorized department.

    Raises:
        InvalidSearchInput: query is blank/not a string or limit is outside 1..100.
        AuthenticationRequired: the caller has no authenticated principal.
        AccessDenied: the caller is not an ordinary employee or is not authorized.
        NoEmployeesFound: the search succeeded but returned no matches.
        EmployeeSearchFailure: authorization/data infrastructure failed.

    The repository must use parameterized queries. Department scope is always
    obtained from ``authorizer`` and is never accepted from user input.
    """
    if not isinstance(query, str) or not query.strip():
        raise InvalidSearchInput("query must be a non-empty string")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise InvalidSearchInput("limit must be an integer from 1 to 100")
    if principal is None or not principal.is_authenticated:
        raise AuthenticationRequired("login is required")
    if principal.role != "employee":
        raise AccessDenied("only ordinary employees may use this search")
    if not principal.user_id:
        raise AuthenticationRequired("authenticated user identity is missing")

    try:
        department_id = authorizer.authorized_department_for(principal.user_id)
        if not department_id:
            raise AccessDenied("no authorized department is available")
        rows = repository.search_in_department(
            department_id=department_id,
            query=query.strip(),
            limit=limit,
        )
    except (AccessDenied, AuthenticationRequired):
        raise
    except Exception as exc:
        # Do not expose database, authorization backend, or employee details.
        raise EmployeeSearchFailure("employee search is temporarily unavailable") from exc

    if not rows:
        raise NoEmployeesFound("no employees matched the search")

    # Return only allowlisted fields, and defensively enforce the requested cap.
    return [
        EmployeeSearchResult(name=row.name, work_email=row.work_email)
        for row in rows[:limit]
    ]
