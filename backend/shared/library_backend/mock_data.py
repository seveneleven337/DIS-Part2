"""Deterministic mock data for the whole library (Part 2 plan, "Mock data").

Every service rebuilds the same plan from the same fixed seed, then inserts
only the part that belongs in its own database:

    users-api       -> users            (backend/users/seed.py)
    catalogue-api   -> books            (backend/catalogue/seed.py)
    campus-X-api    -> copies, loans and what it knows about other
                       campuses' copies (backend/campus/seed.py)

That way no service connects to another service's database, and ids still
line up: a loan at Campus B points at a user id that really exists in the
Users DB and a book id that exists in the catalogue.

Sizes (roughly a mid-sized university library, loads in about a minute):
6,000 users, 20,000 books, 50,000 copies (A 25k, B 15k, C 10k) and about
120,000 loans over two years, of which about 6,000 are open and about 300
overdue. Names and titles come from the small word lists below, written
for this project; no outside dataset is used.
"""

import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from uuid import NAMESPACE_URL, UUID, uuid5


SEED = 20261128
CAMPUSES = ("A", "B", "C")

USER_COUNT = 6000
ADMIN_COUNT = 5
LIBRARIANS_PER_CAMPUS = 15
BLOCKED_SHARE = 0.02

BOOK_COUNT = 20_000
COPIES_PER_CAMPUS = {"A": 25_000, "B": 15_000, "C": 10_000}
HISTORY_LOANS_PER_CAMPUS = {"A": 57_000, "B": 34_200, "C": 22_800}
OPEN_LOANS_PER_CAMPUS = {"A": 3_000, "B": 1_800, "C": 1_200}
OVERDUE_SHARE = 0.05
LOAN_DAYS = 14

# Fixed "now" so a re-run gives the same dates. Loans are spread over the
# two years before it.
NOW = datetime(2026, 11, 28, 9, 0, tzinfo=timezone.utc)

# Accounts with known emails, so nobody has to look them up during the demo.
DEMO_ADMIN = "admin@unilib.test"
DEMO_LIBRARIANS = {campus: f"librarian.{campus.lower()}@unilib.test" for campus in CAMPUSES}
DEMO_STUDENT = "student1@unilib.test"
# Fixed demo login (users/seed.py); gets the demo loans at every campus.
DEMO_LOAN_STUDENT = "student@library.com"

_NAMESPACE = uuid5(NAMESPACE_URL, "urn:unilib:mock-data")


def stable_id(kind: str, key: object) -> UUID:
    """Same input, same UUID, in every process (uuid5)."""
    return uuid5(_NAMESPACE, f"{kind}:{key}")


def _rng(part: str) -> random.Random:
    return random.Random(f"{SEED}:{part}")


# --- word lists ----------------------------------------------------------

FIRST_NAMES = (
    "Aino Eero Helmi Juho Kaisa Lauri Mikko Noora Oona Pekka Riikka Sami Tiina Ville "
    "Anna Elias Emma Leo Sofia Oliver Aada Onni Lilja Eino Venla Väinö Iida Toivo "
    "Maria Daniel Laura Lucas Sara Adam Nora Hugo Elsa Ali Mei Ravi Ana Jonas Fatima"
).split()
LAST_NAMES = (
    "Virtanen Korhonen Mäkinen Nieminen Mäkelä Hämäläinen Laine Heikkinen Koskinen "
    "Järvinen Lehtonen Lehtinen Saarinen Salminen Heinonen Niemi Heikkilä Kinnunen "
    "Salonen Turunen Salo Laitinen Tuominen Rantanen Karjalainen Jokinen Mattila "
    "Smith Garcia Müller Rossi Novak Kim Chen Silva Haddad Okafor Larsen Dubois"
).split()
TITLE_START = (
    "Introduction to", "Principles of", "Advanced", "A History of", "Foundations of",
    "Essays on", "Understanding", "Applied", "Modern", "The Practice of", "Topics in",
    "Handbook of", "Notes on", "Theory of", "Readings in",
)
TOPICS = (
    "Distributed Systems", "Databases", "Machine Learning", "Organic Chemistry",
    "Linear Algebra", "Microeconomics", "Finnish History", "Nordic Literature",
    "Molecular Biology", "Statistics", "Philosophy of Mind", "Urban Planning",
    "Computer Networks", "Thermodynamics", "Cognitive Psychology", "Ecology",
    "Software Engineering", "Information Security", "Public Health", "Linguistics",
    "Data Visualisation", "Operating Systems", "Classical Mechanics", "Ethics",
    "Marketing", "Political Theory", "Architecture", "Music Theory", "Cryptography",
    "Human-Computer Interaction", "Genetics", "Climate Science", "Accounting",
)
NOVEL_WORDS = (
    "Silent River Northern Light Winter Garden Lost Harbour Glass House Last Summer "
    "Red Forest Hidden Island Long Road Paper Moon Iron Bridge Quiet Shore Midnight Train "
    "Snow Field Salt Wind Open Sky Broken Clock Golden Lake"
).split()
PUBLISHERS = (
    "Aalto Press", "Helsinki Academic", "Nordic University Press", "Tampere Books",
    "Lakeside Publishing", "Fennica Editions", "Baltic Scholarly", "Polar Star Media",
    "Granite House", "Birchwood & Sons",
)
SUBJECTS = (
    "Computer Science", "Mathematics", "Physics", "Chemistry", "Biology", "Economics",
    "History", "Literature", "Philosophy", "Psychology", "Engineering", "Medicine",
    "Law", "Education", "Art", "Music", "Environment", "Business", "Fiction",
)
LANGUAGES = (("en", 0.78), ("fi", 0.17), ("sv", 0.05))


# --- users ---------------------------------------------------------------


@dataclass(frozen=True)
class MockUser:
    """A user in the mock data plan."""

    id: UUID
    email: str
    role: str
    campus_id: str | None
    is_active: bool


@lru_cache(maxsize=1)
def users() -> tuple[MockUser, ...]:
    """Admins first, then 15 librarians per campus, then students."""
    rng = _rng("users")
    result = []

    def email_for(n: int) -> str:
        first = rng.choice(FIRST_NAMES).lower()
        last = rng.choice(LAST_NAMES).lower()
        return f"{first}.{last}.{n}@unilib.test"

    for n in range(USER_COUNT):
        if n < ADMIN_COUNT:
            role, campus = "admin", None
            email = DEMO_ADMIN if n == 0 else email_for(n)
        elif n < ADMIN_COUNT + LIBRARIANS_PER_CAMPUS * len(CAMPUSES):
            index = n - ADMIN_COUNT
            campus = CAMPUSES[index // LIBRARIANS_PER_CAMPUS]
            role = "librarian"
            first_of_campus = index % LIBRARIANS_PER_CAMPUS == 0
            email = DEMO_LIBRARIANS[campus] if first_of_campus else email_for(n)
        else:
            role = "student"
            campus = rng.choice(CAMPUSES)
            first_student = n == ADMIN_COUNT + LIBRARIANS_PER_CAMPUS * len(CAMPUSES)
            email = DEMO_STUDENT if first_student else email_for(n)

        blocked = role == "student" and email != DEMO_STUDENT and rng.random() < BLOCKED_SHARE
        result.append(MockUser(stable_id("user", n), email, role, campus, not blocked))

    return tuple(result)


def active_students() -> list[MockUser]:
    """Students who aren't blocked (the ones who get loans)."""
    return [u for u in users() if u.role == "student" and u.is_active]


def demo_account_id(email: str) -> UUID:
    """Id of a fixed demo account, same formula as users/seed.py."""
    return uuid5(NAMESPACE_URL, f"library-demo-user:{email}")


def demo_student() -> MockUser:
    """The student1@unilib.test account."""
    return next(u for u in users() if u.email == DEMO_STUDENT)


# --- books ---------------------------------------------------------------


@dataclass(frozen=True)
class MockBook:
    """A book in the mock data plan."""

    id: UUID
    isbn: str
    title: str
    authors: list[str]
    publisher: str
    publication_year: int
    language: str
    subjects: list[str]
    description: str


def isbn13(n: int) -> str:
    """A valid ISBN-13 (978 prefix, real check digit), unique for each n."""
    body = f"978{n:09d}"
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(body))

    return body + str((10 - total % 10) % 10)


@lru_cache(maxsize=1)
def books() -> tuple[MockBook, ...]:
    """All mock books, in id order of creation."""
    rng = _rng("books")
    languages, weights = zip(*LANGUAGES)
    result = []

    for n in range(BOOK_COUNT):
        if rng.random() < 0.75:
            topic = rng.choice(TOPICS)
            title = f"{rng.choice(TITLE_START)} {topic}"
            subjects = rng.sample(SUBJECTS[:-1], k=rng.randint(1, 3))
            description = f"A course book on {topic.lower()}."
        else:
            title = f"The {rng.choice(NOVEL_WORDS)} {rng.choice(NOVEL_WORDS)}"
            subjects = ["Fiction"]
            description = "A novel."

        # Repeated titles are normal (new editions); the volume number
        # keeps them apart in search results.
        if rng.random() < 0.4:
            title += f", Vol. {rng.randint(1, 4)}"

        authors = [
            f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            for _ in range(rng.choice((1, 1, 1, 2, 3)))
        ]
        result.append(
            MockBook(
                id=stable_id("book", n),
                isbn=isbn13(n + 100_000),
                title=title,
                authors=authors,
                publisher=rng.choice(PUBLISHERS),
                publication_year=rng.randint(1960, 2026),
                language=rng.choices(languages, weights)[0],
                subjects=subjects,
                description=description,
            )
        )

    return tuple(result)


# --- copies and loans ----------------------------------------------------


@dataclass(frozen=True)
class MockCopy:
    """A physical copy in the mock data plan."""

    id: UUID
    campus_id: str
    book_id: UUID
    barcode: str
    shelf_location: str
    acquired_at: date
    status: str


@dataclass(frozen=True)
class MockLoan:
    """A loan in the mock data plan (returned_at None = still open)."""

    id: UUID
    campus_id: str
    copy_id: UUID
    user_id: UUID
    loaned_at: datetime
    due_at: datetime
    returned_at: datetime | None
    returned_at_campus: str | None


@dataclass(frozen=True)
class CampusData:
    """Everything one campus owns in the mock data plan."""

    copies: tuple[MockCopy, ...]
    loans: tuple[MockLoan, ...]


def _book_weights() -> list[float]:
    # A few popular titles get many copies, most get one or two.
    return [1 / (rank + 1) ** 0.6 for rank in range(BOOK_COUNT)]


@lru_cache(maxsize=None)
def campus_data(campus_id: str) -> CampusData:
    """Copies and loans owned by one campus."""
    rng = _rng(f"campus:{campus_id}")
    book_ids = [book.id for book in books()]
    weights = _book_weights()
    picks = rng.choices(book_ids, weights, k=COPIES_PER_CAMPUS[campus_id])

    copies = []

    for n, book_id in enumerate(picks, start=1):
        roll = rng.random()
        status = "LOST" if roll < 0.004 else "MAINTENANCE" if roll < 0.01 else "AVAILABLE"
        copies.append(
            MockCopy(
                id=stable_id("copy", f"{campus_id}-{n}"),
                campus_id=campus_id,
                book_id=book_id,
                barcode=f"{campus_id}-{n:06d}",
                shelf_location=f"{campus_id}-{rng.randint(1, 8)}-{rng.randint(1, 40)}",
                acquired_at=date(2005, 1, 1) + timedelta(days=rng.randint(0, 7600)),
                status=status,
            )
        )

    students = [u.id for u in active_students()]
    loans = []
    loan_number = 0

    def new_loan(copy, user_id, loaned_at, returned_at, returned_campus):
        nonlocal loan_number
        loan_number += 1
        return MockLoan(
            id=stable_id("loan", f"{campus_id}-{loan_number}"),
            campus_id=campus_id,
            copy_id=copy.id,
            user_id=user_id,
            loaned_at=loaned_at,
            due_at=loaned_at + timedelta(days=LOAN_DAYS),
            returned_at=returned_at,
            returned_at_campus=returned_campus,
        )

    # Open loans: distinct copies, set to LOANED. A few are overdue.
    available = [i for i, c in enumerate(copies) if c.status == "AVAILABLE"]
    open_indexes = rng.sample(available, OPEN_LOANS_PER_CAMPUS[campus_id])
    open_start = {}

    for i in open_indexes:
        overdue = rng.random() < OVERDUE_SHARE
        days_ago = rng.randint(LOAN_DAYS + 1, 60) if overdue else rng.randint(0, LOAN_DAYS - 1)
        loaned_at = NOW - timedelta(days=days_ago, minutes=rng.randint(0, 600))
        open_start[i] = loaned_at
        loans.append(new_loan(copies[i], rng.choice(students), loaned_at, None, None))
        copies[i] = MockCopy(**{**copies[i].__dict__, "status": "LOANED"})

    # The demo student has open loans at every campus, one of them overdue
    # at C, so "My loans" shows something from all three databases.
    demo = demo_account_id(DEMO_LOAN_STUDENT)
    demo_count = {"A": 2, "B": 1, "C": 1}[campus_id]

    for k, i in enumerate(open_indexes[:demo_count]):
        days_ago = 30 if campus_id == "C" else 3 + k
        loaned_at = NOW - timedelta(days=days_ago)
        loans[k] = new_loan(copies[i], demo, loaned_at, None, None)

    # Returned loans over the last two years, ending before any open loan
    # on the same copy started.
    lendable = [i for i, c in enumerate(copies) if c.status != "LOST"]

    for _ in range(HISTORY_LOANS_PER_CAMPUS[campus_id]):
        i = rng.choice(lendable)
        latest_end = open_start.get(i, NOW) - timedelta(hours=1)
        loaned_at = NOW - timedelta(days=rng.randint(1, 730), minutes=rng.randint(0, 600))
        returned_at = loaned_at + timedelta(days=rng.randint(1, 30), hours=rng.randint(0, 8))

        if returned_at >= latest_end:
            continue

        returned_campus = (
            campus_id if rng.random() < 0.9 else rng.choice([c for c in CAMPUSES if c != campus_id])
        )
        loans.append(new_loan(copies[i], rng.choice(students), loaned_at, returned_at, returned_campus))

    # A few returned loans for the demo student, for the history table.
    first_history = len(open_indexes)
    loans[first_history:first_history + 3] = [
        MockLoan(**{**loan.__dict__, "user_id": demo})
        for loan in loans[first_history:first_history + 3]
    ]

    return CampusData(tuple(copies), tuple(loans))
