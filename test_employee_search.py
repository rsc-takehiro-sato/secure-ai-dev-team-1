import sqlite3

import pytest

from employee_search import SearchStatus, search_employees


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:")
    conn.execute("""
        CREATE TABLE employees (
            employee_id INTEGER PRIMARY KEY,
            department_id INTEGER,
            is_active INTEGER NOT NULL DEFAULT 1,
            full_name TEXT NOT NULL,
            business_email TEXT NOT NULL
        )
    """)
    conn.executemany(
        "INSERT INTO employees VALUES (?, ?, ?, ?, ?)",
        [
            (1, 10, 1, "山田 太郎", "taro.yamada@example.com"),
            (2, 10, 1, "佐藤 花子", "hanako.sato@example.com"),
            (3, 20, 1, "鈴木 一郎", "ichiro.suzuki@example.com"),
            (4, 10, 0, "高橋 次郎", "jiro.takahashi@example.com"),
        ],
    )
    yield conn
    conn.close()


def test_searches_only_requester_department(db):
    result = search_employees(db, authenticated_employee_id=1, name="山田", limit=10)
    assert result.status == SearchStatus.OK
    assert [(e.name, e.business_email) for e in result.employees] == [
        ("山田 太郎", "taro.yamada@example.com")
    ]


def test_rejects_invalid_limit(db):
    assert search_employees(db, authenticated_employee_id=1, name="山田", limit=101).status == (
        SearchStatus.INVALID_INPUT
    )


def test_distinguishes_no_results(db):
    assert search_employees(db, authenticated_employee_id=1, name="存在しない", limit=10).status == (
        SearchStatus.NO_RESULTS
    )


def test_rejects_unknown_authenticated_employee(db):
    assert search_employees(db, authenticated_employee_id=999, name="山田", limit=10).status == (
        SearchStatus.FORBIDDEN
    )


def test_rejects_control_characters(db):
    assert search_employees(db, authenticated_employee_id=1, name="山田\n", limit=10).status == (
        SearchStatus.INVALID_INPUT
    )
