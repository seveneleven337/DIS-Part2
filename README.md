# Distributed Library Management System

A distributed library management system operating across three independent university campuses. The system provides centralized user management and book cataloguing while maintaining campus-specific physical book inventories.

The architecture separates global bibliographic information from campus-owned inventory data. Each campus operates its own database and API instance, while shared services provide authentication and access to the global catalogue.

## 1. Project Overview

The Distributed Library Management System is designed to support library operations across three university campuses:

- Campus A
- Campus B
- Campus C

The system separates shared information from campus-specific information:

- **Users:** Centralized user accounts, authentication and authorization.
- **Global Catalogue:** Bibliographic information shared by all campuses.
- **Campus Databases:** Physical book copies and inventory information managed independently by each campus.

The system uses a distributed architecture built around independent services, PostgreSQL databases, database replication and an Nginx API gateway.

The main objectives are to:

- Provide a shared catalogue across all campuses.
- Keep physical inventory data under the control of each campus.
- Centralize user authentication and authorization.
- Isolate services and databases through dedicated Docker networks.
- Support database replication for availability and read distribution.
- Provide a foundation for distributed borrowing, returning and inventory operations.

## 2. Functional Requirements

The system is designed around the following functional requirements.

### 2.1 User Management

- Register new student accounts.
- Authenticate users using email and password.
- Issue JWT access tokens after successful authentication.
- Retrieve the authenticated user's profile.
- Support role-based access control.
- Restrict administrative operations to authorized users.

The system defines three user roles:

- **ADMIN:** Administrative access to user management and catalogue management.
- **LIBRARIAN:** Access to read and manage catalogue information.
- **STUDENT:** Read-only access to catalogue information.

Public registration is restricted to student accounts. Administrative user management requires the appropriate permissions.

### 2.2 Global Catalogue

The global catalogue stores bibliographic information shared by all campuses.

The intended functionality includes:

- Create bibliographic records.
- Retrieve individual records.
- List and search catalogue records.
- Filter and paginate search results.
- Update existing records.
- Delete catalogue records.
- Restrict catalogue modifications according to user permissions.

The catalogue represents books as bibliographic records. It does not store individual physical copies or campus inventory.

### 2.3 Campus Inventory

Each campus manages its own physical book copies independently.

A physical copy is associated with a bibliographic record through its catalogue book identifier.

The campus inventory model supports the following copy statuses:

- `AVAILABLE`
- `LOANED`
- `RESERVED`
- `MAINTENANCE`
- `LOST`
- `WITHDRAWN`

Each physical copy has a campus-specific barcode.

The intended inventory functionality includes:

- Register physical copies.
- Retrieve inventory information.
- Identify copies by barcode.
- Associate copies with global catalogue records.
- Track the availability and condition of physical copies.

### 2.4 Borrowing and Returning

The system is designed to support borrowing and returning operations across the three campuses.

The intended borrowing workflow includes:

- Check whether a physical copy is available.
- Associate a loan with a user and a physical copy.
- Record borrowing and due dates.
- Prevent a physical copy from being borrowed by multiple users simultaneously.
- Record returns and update inventory availability.

Cross-campus returns require coordination between the campus that owns the physical copy and the campus where it is returned.

## 3. Technology Stack

The project uses the following technologies.

### Backend

- Python
- FastAPI
- SQLAlchemy
- Pydantic
- PostgreSQL
- PyJWT
- Argon2id
- Pytest

### Infrastructure

- Docker
- Docker Compose
- Nginx
- PostgreSQL streaming replication
- Linux shell scripts

### Frontend Architecture

The frontend is intended to use:

- Next.js
- React
- TypeScript
- Tailwind CSS
- Material UI
- Jest

### Development and Testing

- Git
- Docker Compose
- Pytest
- Infrastructure integration tests

## 4. System Architecture

The system follows a distributed service architecture with centralized shared services and independent campus components.

### 4.1 Main Components

The architecture consists of:

**Nginx API Gateway**

The Nginx gateway acts as the public entry point for incoming HTTP requests. It routes requests to the appropriate backend service based on the request path.

**Users API**

Responsible for user registration, authentication, user profile retrieval and administrative user management.

**Catalogue API**

Responsible for managing global bibliographic records. It connects to the catalogue primary database.

**Campus APIs**

Three independent API instances provide campus-specific functionality:

- Campus A API
- Campus B API
- Campus C API

The same backend implementation is reused by all three instances. Each instance receives its campus configuration and connects to its own campus database.

**PostgreSQL Databases**

The database infrastructure contains nine PostgreSQL containers distributed across the system's logical database domains.

### 4.2 Logical Database Domains

The system separates data into five logical database domains:

| Database domain | Responsibility |
|---|---|
| Users | Centralized user accounts and authentication data |
| Global Catalogue | Shared bibliographic records |
| Campus A | Physical inventory for Campus A |
| Campus B | Physical inventory for Campus B |
| Campus C | Physical inventory for Campus C |

### 4.3 Service Isolation

Services communicate through the Nginx gateway and their explicitly assigned Docker networks.

Each backend service has access only to the database network required for its responsibility.

- The Users API connects to the gateway network and Users database network.
- The Catalogue API connects to the gateway network and Catalogue database network.
- Each Campus API connects to the gateway network and its own campus database network.
- The Catalogue API does not connect directly to the catalogue replication network.
- Campus APIs do not connect directly to other campus database networks.

This separation limits unnecessary database access and reduces dependencies between independent campus services.

### 4.4 High-Level Architecture

```mermaid
flowchart TB
    Client[Client Applications]
    Gateway[Nginx API Gateway]

    UsersAPI[Users API]
    CatalogueAPI[Catalogue API]

    CampusAAPI[Campus A API]
    CampusBAPI[Campus B API]
    CampusCAPI[Campus C API]

    UsersDB[(Users Primary)]
    UsersStandby[(Users Standby)]

    CatalogueDB[(Catalogue Primary)]
    CatalogueA[(Catalogue Replica A)]
    CatalogueB[(Catalogue Replica B)]
    CatalogueC[(Catalogue Replica C)]

    CampusADB[(Campus A Database)]
    CampusBDB[(Campus B Database)]
    CampusCDB[(Campus C Database)]

    Client --> Gateway

    Gateway --> UsersAPI
    Gateway --> CatalogueAPI
    Gateway --> CampusAAPI
    Gateway --> CampusBAPI
    Gateway --> CampusCAPI

    UsersAPI --> UsersDB
    UsersDB -. Synchronous replication .-> UsersStandby

    CatalogueAPI --> CatalogueDB
    CatalogueDB -. Asynchronous replication .-> CatalogueA
    CatalogueDB -. Asynchronous replication .-> CatalogueB
    CatalogueDB -. Asynchronous replication .-> CatalogueC

    CampusAAPI --> CampusADB
    CampusBAPI --> CampusBDB
    CampusCAPI --> CampusCDB
```
## 5. Docker Infrastructure

Docker Compose manages the backend services, PostgreSQL instances and gateway.

The infrastructure is defined through separate Compose files:

- `docker-compose.yml`: Main application and database infrastructure.
- `docker-compose.override.yml`: Local development configuration.
- `docker-compose.test.yml`: Infrastructure testing configuration.

### 5.1 PostgreSQL Containers

The database infrastructure contains nine PostgreSQL containers:

| Database Domain | PostgreSQL Instances | Replication |
|---|---:|---|
| Users | 2 | Primary and synchronous standby |
| Global Catalogue | 4 | Primary and three asynchronous replicas |
| Campus A | 1 | Independent database |
| Campus B | 1 | Independent database |
| Campus C | 1 | Independent database |
| **Total** | **9** | |

### 5.2 Docker Networks

The infrastructure uses dedicated networks to isolate services and databases.

The network design includes:

- `gateway_net`
- `users_db_net`
- `users_replication_net`
- `catalogue_db_net`
- `catalogue_replication_net`
- `campus_a_net`
- `campus_b_net`
- `campus_c_net`

The gateway is attached to the gateway network. Backend services are attached to the gateway network and only the database networks required by their responsibilities.

Database replication traffic is isolated from application traffic through dedicated replication networks.

### 5.3 Nginx Gateway

Nginx exposes the application gateway locally at:

`http://127.0.0.1:8080`

The gateway routes requests using the following URL paths:

| Path | Destination |
|---|---|
| `/api/auth/` | Users API |
| `/api/admin/` | Users API |
| `/api/catalogue/` | Catalogue API |
| `/api/campuses/a/` | Campus A API |
| `/api/campuses/b/` | Campus B API |
| `/api/campuses/c/` | Campus C API |
| `/` | Frontend route |

The gateway configuration also includes shared proxy headers and request forwarding settings.

## 6. Database Architecture

The database architecture separates centralized information from campus-specific information.

### 6.1 Users Database

The Users database stores centralized user information.

The user model includes:

- UUID identifier.
- Email address.
- Password hash.
- User role.
- Account status.
- Account timestamps.

Passwords are stored as Argon2id hashes rather than plaintext values.

The Users database uses a primary and standby PostgreSQL configuration with synchronous replication.

### 6.2 Global Catalogue Database

The Catalogue database stores bibliographic information shared by all campuses.

The Book model includes:

| Field | Description |
|---|---|
| `id` | UUID primary key |
| `isbn` | Optional ISBN, unique across the whole catalogue |
| `title` | Book title |
| `subtitle` | Optional subtitle |
| `authors` | Authors stored as JSON data |
| `publisher` | Publisher name |
| `publication_year` | Publication year |
| `language` | Book language |
| `description` | Book description |
| `subjects` | Subject information stored as JSON data |
| `created_at` | Record creation timestamp |
| `updated_at` | Last update timestamp |

ISBN values are normalized by removing spaces and hyphens. The format is validated for ISBN-10 and ISBN-13 length and character requirements.

The ISBN validation does not perform checksum verification.

The catalogue uses PostgreSQL indexes and paginated queries to support searching and filtering.

The catalogue is global and is not split by campus. Each catalogue replica contains a full copy of it.

Inside the catalogue database, the `books` table is range-partitioned by book id into four partitions (`books_p1` to `books_p4`, each a quarter of the UUID range), see section 7.1. Because a unique index on a partitioned table has to include the partition key, ISBN uniqueness is kept by a small `book_isbns` table that a trigger updates in the same transaction.

Catalogue reads (`GET /books`, `GET /books/{id}`) are spread round-robin over the three replicas and fall back to the primary if none answers. Writes always go to the primary. The `X-Catalogue-Source` response header shows which database answered.

### 6.3 Campus Databases

Each campus has an independent PostgreSQL database.

Campus databases store physical inventory rather than bibliographic records.

The PhysicalCopy model includes:

| Field | Description |
|---|---|
| `id` | UUID primary key |
| `catalogue_book_id` | UUID identifying the associated catalogue record |
| `barcode` | Campus-specific physical copy barcode |
| `status` | Physical copy status |
| `shelf_location` | Optional shelf location |
| `acquired_at` | Acquisition timestamp |
| `created_at` | Record creation timestamp |
| `updated_at` | Last update timestamp |

The `catalogue_book_id` field does not use a foreign key because the campus databases and global catalogue database are independent.

Each campus database enforces barcode uniqueness within its own inventory.

Indexes support queries by catalogue book identifier and copy status.

### 6.4 Database Initialization

Database tables are initialized through SQLAlchemy model metadata using `create_all`.

Database access is configured through environment-based application settings.

Database users are created through initialization scripts and use restricted application privileges rather than broad database superuser access.

## 7. Data Partitioning and Replication

### 7.1 Data Partitioning

The system separates data according to ownership and responsibility.

**Centralized Data**

User accounts and global bibliographic records are stored in shared database domains.

**Campus-Specific Data**

Physical book copies are stored in the database belonging to the campus that owns them.

This approach provides logical fragmentation by data ownership:

- Users are centralized.
- Bibliographic records are centralized.
- Physical inventory is separated by campus.

The design avoids duplicating the global catalogue as independently managed campus datasets.

**Partitioning inside the catalogue**

The `books` table is declared `PARTITION BY RANGE (id)` with four partitions. Book ids are random UUIDs, so each partition holds about a quarter of the books (5,026 / 5,059 / 4,930 / 4,985 with the mock data). A lookup by id only reads one partition. To see the split:

```sql
SELECT tableoid::regclass AS partition, count(*) FROM books GROUP BY 1 ORDER BY 1;
```

### 7.2 Users Database Replication

The Users database uses a primary and standby PostgreSQL configuration.

Synchronous replication is used to prioritize consistency between the primary and standby.

The standby provides a replicated copy of the Users database and supports the database availability design.

### 7.3 Catalogue Database Replication

The Catalogue database uses one primary PostgreSQL instance and three asynchronous streaming replicas.

The primary handles catalogue writes.

The replicas receive changes from the primary through PostgreSQL streaming replication.

The replicas correspond to the three campuses:

- Catalogue Replica A
- Catalogue Replica B
- Catalogue Replica C

Asynchronous replication reduces the impact of replication coordination on primary write operations. It also means that replicas may temporarily lag behind the primary.

### 7.4 Campus Database Independence

Each campus inventory database operates independently.

There is no direct database connection between Campus A, Campus B and Campus C.

This design isolates campus inventory data and prevents one campus API from directly accessing another campus database.

## 8. Authentication and Authorization

The system uses JWT-based authentication and role-based authorization.

### 8.1 Password Security

User passwords are hashed using Argon2id.

Plaintext passwords are never stored in the database.

Password verification is performed against the stored password hash during authentication.

### 8.2 JWT Authentication

After successful authentication, the Users API issues a signed JWT.

The token uses the HS256 signing algorithm.

The token includes the following claims:

- `sub`: User identifier.
- `role`: User role.
- `type`: Token type.
- `iat`: Token issued-at timestamp.
- `exp`: Token expiration timestamp.

The Catalogue API and other protected services validate tokens locally using the configured signing secret.

They do not need to query the Users database for every authenticated request.

This reduces runtime coupling between backend services.

Because services validate tokens locally, changes to a user's account status or role do not automatically invalidate tokens that have already been issued. Existing tokens remain usable until they expire unless an additional revocation mechanism is introduced.

### 8.3 Role-Based Permissions

The system defines the following permissions:

| Permission | Description |
|---|---|
| `CATALOGUE_READ` | Read catalogue records |
| `CATALOGUE_MANAGE` | Create, update and delete catalogue records |
| `USERS_MANAGE` | Manage user accounts |

The role permission model is:

| Role | Catalogue Read | Catalogue Management | User Management |
|---|---|---|---|
| ADMIN | Yes | Yes | Yes |
| LIBRARIAN | Yes | Yes | No |
| STUDENT | Yes | No | No |

Protected endpoints verify the user's token and required permissions before processing requests.

## 9. Distributed Communication

The system separates service communication from database replication.

### 9.1 API Communication

Client requests enter through the Nginx gateway.

The gateway forwards requests to the appropriate backend API based on the configured URL path.

Each backend service handles its own business logic and database access.

### 9.2 Database Communication

Backend services connect directly to their assigned PostgreSQL databases through dedicated Docker networks.

The application services do not use database replication connections to perform ordinary application queries.

### 9.3 Cross-Campus Communication Design

Campus inventory databases are independent. Operations that involve more than one campus therefore require application-level coordination rather than direct database access.

The intended distributed communication model includes:

- Asynchronous event propagation between campus services.
- Outbox and Inbox patterns for reliable event exchange.
- Tracking of cross-campus return operations.
- Reconciliation of operations when a remote campus is temporarily unavailable.

The Outbox pattern is intended to ensure that business changes and outgoing events can be recorded together. The Inbox pattern is intended to support reliable event processing and duplicate detection.

These patterns provide a design foundation for distributed workflows without requiring campus databases to share direct connections.

## 10. Concurrency and Transaction Management

Database transactions are used to protect operations within each individual database.

### 10.1 Local Transactions

Operations that modify data within one database are handled using local PostgreSQL transactions.

For example, an inventory operation should ensure that a physical copy cannot be assigned to conflicting operations at the same time.

### 10.2 Concurrent Borrowing

The intended borrowing workflow must prevent two users from borrowing the same physical copy simultaneously.

The database design should enforce the relevant constraints in addition to application-level availability checks.

The intended transaction sequence includes:

1. Verify the physical copy exists.
2. Check that the copy is available.
3. Create the loan record.
4. Update the physical copy status.
5. Commit the transaction.

If an operation fails, the transaction should be rolled back to prevent inconsistent local data.

### 10.3 Distributed Transactions

Operations involving multiple campus databases cannot rely on a single local PostgreSQL transaction.

The system's distributed transaction design considers asynchronous coordination and recovery mechanisms.

Two-phase commit (2PC) is a possible coordination strategy for operations that require stronger cross-database atomicity. It introduces coordination overhead and can affect availability when participants become unreachable.

For workflows where temporary inconsistency is acceptable, asynchronous coordination with reliable event delivery and reconciliation is preferred.

**What is implemented.** Returns at another campus and availability updates use the asynchronous route (pending returns and an outbox, retried by the campus sync worker; receivers ignore duplicates). 2PC is used for one operation only: an admin permanently moving a copy to another campus (`POST /api/campuses/{x}/transfers`). The campus that owns the copy is the coordinator. It logs the transfer, marks the copy `TRANSFERRED` and runs `PREPARE TRANSACTION`, then asks the destination over HTTP to insert the copy with its own barcode and prepare too. If both vote yes, the decision is logged and both halves are committed with `COMMIT PREPARED`; otherwise both are rolled back. Each campus API still only connects to its own database. The sync worker finishes anything left half done: an undecided transfer is aborted after 30 seconds, a logged decision is retried until both campuses have it, and a destination holding a prepared half asks the owner what was decided. Transfers use a 2 second lock timeout and all other campus transactions a 3 second one, so nothing waits forever on a locked row.

## 11. Failure Handling and Recovery

The distributed architecture is designed to isolate failures and support recovery.

### 11.1 Service Failures

Each backend service operates independently.

A failure in one campus API should not directly stop the other campus API instances from operating.

The Nginx gateway provides a common entry point, while backend health endpoints allow service availability to be checked.

### 11.2 Database Failures

The Users and Catalogue database configurations include PostgreSQL replication.

The Users database uses synchronous replication, while the Catalogue database uses asynchronous streaming replication.

The campus databases are independent and do not rely on direct database connections to other campuses.

### 11.3 Replication Considerations

Asynchronous replication can introduce replication lag.

Applications and operational procedures must account for the possibility that a replica has not yet received the latest primary changes.

Synchronous replication provides stronger consistency guarantees but can affect write availability when the required standby is unavailable.

### 11.4 Distributed Operation Recovery

The intended distributed workflow design includes:

- Recording operations that require remote processing.
- Retrying failed event deliveries.
- Detecting duplicate event processing.
- Tracking operations that remain pending.
- Reconciling data after temporary service or network failures.

### 11.5 Backup and Recovery Policy

Database backup and restoration procedures should be part of the deployment and operational strategy.

Backups should be stored independently of the database containers, and restoration procedures should be tested to ensure that data can be recovered after infrastructure failures.

`make backup` (`infrastructure/scripts/backup.sh`) dumps the five writable databases with `pg_dump` into `backups/<timestamp>/`. `make restore BACKUP=backups/<timestamp>` stops the APIs and workers, restores with `pg_restore --clean` and starts them again; standbys and replicas follow through replication.

## 12. Frontend Architecture

The frontend is intended to provide a user interface for interacting with the distributed library system.

The planned frontend technology stack is:

- Next.js
- React
- TypeScript
- Tailwind CSS
- Material UI
- Jest

The frontend will communicate with backend services through the Nginx API gateway rather than connecting directly to databases or internal services.

The intended interface includes:

- User registration and login.
- User profile access.
- Global catalogue browsing and searching.
- Catalogue record management for authorized users.
- Campus-specific inventory operations.
- Borrowing and returning workflows.

The Nginx configuration includes a route for the frontend at `/`. The frontend directory is part of the repository structure, while the frontend application source is not included in the current project files.

## 13. Testing Strategy

The project uses automated backend and infrastructure tests.

### 13.1 Backend Tests

Backend tests cover application behavior and core functionality, including:

- Application configuration.
- Database connection and session handling.
- Health endpoints.
- User models and authentication.
- Password hashing.
- JWT token handling.
- Permission checks.
- User API endpoints.
- Catalogue API endpoints.
- Campus API endpoints.
- Physical inventory model behavior.

### 13.2 Infrastructure Tests

Infrastructure tests run against the Docker-based environment.

They cover:

- PostgreSQL persistence.
- Database replication configuration.
- Replication slots.
- Replication status.
- Users API connectivity.
- Catalogue API connectivity.
- Campus API connectivity.
- Nginx gateway configuration.
- Gateway network isolation.
- Gateway routing.
- Loans against real Postgres: the one-open-loan index, concurrent borrows of one copy, outbox sync, cross-campus returns and lock timeouts.
- 2PC copy transfers, including a locked copy.
- Row-level security on loans, connected as the campus API's own role.
- Catalogue partitions, ISBN uniqueness across partitions and read routing to the replicas.

### Failure Tests

`tests/failure/` stops real containers from the host and checks what happens: lending is refused without the Users API while search and returns still work; a return made while the owning campus is down is delivered later with the real hand-in time; catalogue reads fall back through the replicas; a transfer to a campus that is down rolls back; availability catches up at a campus that was down; and Users writes wait for the synchronous standby. Run them with `make test-failure` (they need Python and pytest on the host).

### 13.3 Test Execution

The Makefile provides commands for running backend and infrastructure validation.

Run the backend test suite:

```bash
make test-backend
```

## 14. Running the Prototype

```bash
docker compose down -v                 # only when the schema changed (no migrations)
docker compose up -d --build           # users-api loads the users on startup
docker compose exec catalogue-api python -m backend.catalogue.seed
docker compose exec campus-a-api python -m backend.campus.seed
docker compose exec campus-b-api python -m backend.campus.seed
docker compose exec campus-c-api python -m backend.campus.seed
```

The mock data (`backend/shared/library_backend/mock_data.py`) is generated from a fixed seed: 6,000 users (5 admins, 15 librarians per campus, the rest students, about 2% blocked), 20,000 books, 50,000 copies (A 25,000, B 15,000, C 10,000) and about 117,000 loans over two years, of which 6,000 are open and about 300 overdue. Each service loads only its own database. Demo logins (password `testtesttest`):

| Account | Role |
|---|---|
| `admin@library.com` | Admin |
| `librarian.a@library.com`, `librarian.b@library.com`, `librarian.c@library.com` | Librarian at campus A, B, C |
| `student@library.com` | Student with open loans at all three campuses (one overdue) and some loan history |

Admins list and manage accounts with `GET/POST /api/admin/users` and `PATCH /api/admin/users/{id}`, and every change is written to the audit log (`GET /api/admin/audit`). Librarians find a borrower's id by email with `GET /api/auth/users/lookup?email=...`.

## 15. References and Third-Party Software

All application code in this repository was written for this project. No functions or larger pieces of code were copied from other sources. The prototype is built on these open-source projects, used as libraries or as Docker images:

| Software | Used for | License |
|---|---|---|
| [PostgreSQL 17](https://www.postgresql.org/) (official `postgres:17` image) | All databases, streaming replication, partitioning, prepared transactions, row-level security | PostgreSQL License |
| [Nginx](https://nginx.org/) | API gateway | BSD-2-Clause |
| [FastAPI](https://fastapi.tiangolo.com/) 0.115 | HTTP APIs | MIT |
| [Uvicorn](https://www.uvicorn.org/) 0.34 | ASGI server | BSD-3-Clause |
| [SQLAlchemy](https://www.sqlalchemy.org/) 2.0 | Database access and table definitions | MIT |
| [Pydantic](https://docs.pydantic.dev/) / pydantic-settings 2.8 | Request validation and settings | MIT |
| [psycopg](https://www.psycopg.org/psycopg3/) 3.2 | PostgreSQL driver | LGPL-3.0 |
| [argon2-cffi](https://argon2-cffi.readthedocs.io/) 23.1 | Password hashing (Argon2id) | MIT |
| [PyJWT](https://pyjwt.readthedocs.io/) 2.10 | JWT access and service tokens | MIT |
| [pytest](https://pytest.org/) 8.3, [HTTPX](https://www.python-httpx.org/) 0.28 | Tests | MIT, BSD-3-Clause |
| [Docker](https://www.docker.com/) and Docker Compose | Running the stack | Apache-2.0 |

The PostgreSQL documentation was the reference for streaming replication, `PREPARE TRANSACTION`, declarative partitioning and row-level security.


###### test users 
student@library.com	Student	A	testtesttest
librarian.a@library.com	Librarian	A	testtesttest
librarian.b@library.com	Librarian	B	testtesttest
librarian.c@library.com	Librarian	C	testtesttest
admin@library.com	Admin	—	testtesttest


##### Load seeds

docker compose exec catalogue-api python -m backend.catalogue.seed

docker compose exec campus-a-api python -m backend.campus.seed

docker compose exec campus-b-api python -m backend.campus.seed

docker compose exec campus-c-api python -m backend.campus.seed