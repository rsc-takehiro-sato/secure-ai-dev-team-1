from dataclasses import dataclass
from enum import Enum
import logging
import sqlite3


logger = logging.getLogger(__name__)


class SearchStatus(str, Enum):
    OK = "ok"
    INVALID_INPUT = "invalid_input"
    NO_RESULTS = "no_results"
    FORBIDDEN = "forbidden"
    ERROR = "error"


@dataclass(frozen=True)
class EmployeeSummary:
    name: str
    business_email: str


@dataclass(frozen=True)
class SearchResult:
    status: SearchStatus
    employees: tuple[EmployeeSummary, ...] = ()


def search_employees(
    conn: sqlite3.Connection,
    *,
    authenticated_employee_id: int,
    name: str,
    limit: int,
) -> SearchResult:
    """認証済み社員の所属部署内だけから氏名と業務用メールを検索する。"""

    # 認証済みIDをサーバー側で検証して渡す。この引数はリクエスト値を使わない。
    if (
        isinstance(authenticated_employee_id, bool)
        or not isinstance(authenticated_employee_id, int)
    ):
        return SearchResult(SearchStatus.FORBIDDEN)

    if not isinstance(name, str) or not isinstance(limit, int) or isinstance(limit, bool):
        return SearchResult(SearchStatus.INVALID_INPUT)

    query = name.strip()

    # 暫定上限。運用要件確定後に調整する。
    if (
        not query
        or len(query) > 100
        or any(ord(char) < 32 or ord(char) == 127 for char in query)
        or not 1 <= limit <= 100
    ):
        return SearchResult(SearchStatus.INVALID_INPUT)

    escaped_query = (
        query.replace("\\", "\\\\")
        .replace("%", r"\%")
        .replace("_", r"\_")
    )
    pattern = f"%{escaped_query}%"

    # 認証社員の部署を取得し、自部署の社員だけを検索する。
    sql = r"""
        WITH requester AS (
            SELECT department_id
            FROM employees
            WHERE employee_id = ?
              AND is_active = 1
        )
        SELECT requester.department_id,
               target.full_name,
               target.business_email
        FROM requester
        LEFT JOIN employees AS target
          ON target.department_id = requester.department_id
         AND target.full_name LIKE ? ESCAPE '\'
        ORDER BY target.full_name COLLATE NOCASE, target.employee_id
        LIMIT ?
    """

    try:
        rows = conn.execute(sql, (authenticated_employee_id, pattern, limit)).fetchall()
    except sqlite3.Error:
        # 個人を識別できる値や例外メッセージはログに残さない。
        logger.error("employee_search outcome=database_error")
        return SearchResult(SearchStatus.ERROR)

    if not rows or rows[0][0] is None:
        return SearchResult(SearchStatus.FORBIDDEN)

    employees = tuple(
        EmployeeSummary(name=row[1], business_email=row[2])
        for row in rows
        if row[1] is not None
    )

    if not employees:
        return SearchResult(SearchStatus.NO_RESULTS)

    return SearchResult(SearchStatus.OK, employees)
