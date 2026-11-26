# Distributed Library Management System

A distributed library management system operating across three independent university campuses. The system provides centralized user management and book cataloguing while allowing each campus to independently manage its physical inventory, loans, and returns.

The project is developed as part of the **Data Intensive Systems** course.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Functional Requirements](#2-functional-requirements)
3. [Technology Stack](#3-technology-stack)
4. [System Architecture](#4-system-architecture)
5. [Docker Infrastructure](#5-docker-infrastructure)
6. [Database Architecture](#6-database-architecture)
7. [Data Partitioning and Replication](#7-data-partitioning-and-replication)
8. [Authentication and Authorization](#8-authentication-and-authorization)
9. [Distributed Communication](#9-distributed-communication)
10. [Concurrency and Transaction Management](#10-concurrency-and-transaction-management)
11. [Failure Handling and Recovery](#11-failure-handling-and-recovery)
12. [Frontend Architecture](#12-frontend-architecture)
13. [Testing Strategy](#13-testing-strategy)
14. [Project Structure](#14-project-structure)
15. [Getting Started](#15-getting-started)
16. [Development Roadmap](#16-development-roadmap)

---

## 1. Project Overview

The system manages a university library distributed across three campuses:

- Campus A
- Campus B
- Campus C

Each campus manages its own physical books, inventory, and loan transactions. Users can access the system from any campus to search the global catalogue and check book availability across all campuses.

The architecture separates centralized information from campus-specific operational data.

The main architectural objectives are:

- Independent campus operations.
- Centralized user identity and authorization.
- Globally accessible book catalogue.
- Local inventory and loan management.
- Asynchronous propagation of availability information.
- Strong consistency for user account information.
- Reliable transaction management across distributed databases.
- Fault tolerance and recovery.

The system combines centralized data management, horizontal partitioning, synchronous replication, asynchronous replication, and distributed transaction processing.

## 2. Functional Requirements

### 2.1 User Roles

The application supports three user roles.

| Role | Responsibilities |
|---|---|
| Library Administrator | Manages users, roles, permissions, global catalogue, and system-wide information. |
| Campus Librarian | Manages inventory, loans, and returns at their assigned campus. |
| Library User | Searches books, checks availability, and manages personal information and loans. |

### 2.2 Application Views

The frontend provides five main views:

1. **Login View:** User authentication.
2. **User View:** Personal information and borrowing history.
3. **Library Staff View:** Campus inventory, loans, and returns.
4. **Administrator View:** User management, global administration, and system metrics.
5. **Book Catalogue View:** Global book search and campus availability.

### 2.3 Main Operations

- User authentication and account management.
- Book creation and catalogue management.
- Global book search.
- Campus inventory management.
- Book borrowing.
- Book returns at any campus.
- Permanent inventory transfers between campuses.
- Availability synchronization.
- Administrative monitoring and auditing.

### 2.4 Borrowing Rules

- A user can borrow a physical copy only at the campus where they are physically present.
- A librarian can only create loans for their assigned campus.
- A physical copy can have only one active loan at a time.
- The owning campus is authoritative for its inventory and loan records.
- User eligibility must be checked against the central Users Database before borrowing.

### 2.5 Return Rules

Books can be returned at any campus, regardless of where they were borrowed.

When a book is returned to a different campus:

1. The receiving campus records the return.
2. The return is sent to the campus that owns the physical copy.
3. The owning campus closes the original loan and marks the copy as `IN_TRANSIT`.
4. If the owning campus is unavailable, the return is stored locally as a pending operation.
5. The operation is retried when communication is restored.

The actual return date is recorded when the book is physically handed in, not when synchronization completes.

---

## 3. Technology Stack

| Component | Technology |
|---|---|
| Frontend | Next.js |
| Programming Language | TypeScript |
| Styling | Tailwind CSS |
| UI Components | Material UI |
| Frontend Testing | Jest |
| API Gateway | Nginx |
| Backend | Python |
| Backend Framework | FastAPI |
| API Documentation | Swagger / OpenAPI |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Database | PostgreSQL |
| Password Hashing | Argon2 |
| Authentication | JWT |
| Distributed Processing | Python Background Workers |
| Containerization | Docker |
| Orchestration | Docker Compose |
| Infrastructure Persistence | Docker Named Volumes |

All backend services use Python and FastAPI.

The three campus APIs share the same application code but run as independent containers with separate configurations and database connections.

Firebase is not used. Authentication, user management, and authorization are implemented directly in the backend using the centralized Users Database.

---

## 4. System Architecture

### 4.1 Architecture Overview

The architecture consists of three main data domains:

**Central User Management**

Stores user information, authentication credentials, roles, permissions, and account status.

A centralized PostgreSQL database is maintained with synchronous standby replication.

**Global Book Catalogue**

Stores bibliographic information about all books.

A central PostgreSQL database distributes its data asynchronously to three read replicas, one per campus.

**Campus-Specific Operations**

Each campus maintains its own PostgreSQL database containing physical inventory, loans, returns, and local synchronization records.

Relevant inventory availability information is propagated asynchronously between campuses.

### 4.2 Architecture Diagram

The following diagram illustrates the logical architecture and the main communication paths.

```mermaid
flowchart TB
    U["Users / Librarians / Administrators"]
    FE["Frontend: Next.js + TypeScript"]
    NG["API Gateway: Nginx"]

    U --> FE
    FE --> NG

    subgraph CENTRAL["Central Services"]
        UA["Users API: FastAPI"]
        UD[("Users DB: PostgreSQL Primary")]
        US[("Users DB: PostgreSQL Standby")]

        CA["Catalogue API: FastAPI"]
        CD[("Global Catalogue: PostgreSQL Primary")]
        CRA[("Catalogue Replica A")]
        CRB[("Catalogue Replica B")]
        CRC[("Catalogue Replica C")]

        UA --> UD
        UD -. Synchronous replication .-> US

        CA --> CD
        CD -. Asynchronous replication .-> CRA
        CD -. Asynchronous replication .-> CRB
        CD -. Asynchronous replication .-> CRC
    end

    subgraph CAMPUS_A["Campus A"]
        A_API["Campus A API"]
        A_DB[("Campus A Database")]
        A_W["Campus A Workers"]
        A_API --> A_DB
        A_W --> A_DB
    end

    subgraph CAMPUS_B["Campus B"]
        B_API["Campus B API"]
        B_DB[("Campus B Database")]
        B_W["Campus B Workers"]
        B_API --> B_DB
        B_W --> B_DB
    end

    subgraph CAMPUS_C["Campus C"]
        C_API["Campus C API"]
        C_DB[("Campus C Database")]
        C_W["Campus C Workers"]
        C_API --> C_DB
        C_W --> C_DB
    end

    NG --> UA
    NG --> CA
    NG --> A_API
    NG --> B_API
    NG --> C_API

    A_API --> CRA
    B_API --> CRB
    C_API --> CRC

    A_API <-->|Availability events| B_API
    B_API <-->|Availability events| C_API
    C_API <-->|Availability events| A_API

    A_API <-->|Distributed transfers| B_API
    B_API <-->|Distributed transfers| C_API
    C_API <-->|Distributed transfers| A_API

    style CENTRAL fill:none,stroke:none
    style CAMPUS_A fill:none,stroke:none
    style CAMPUS_B fill:none,stroke:none
    style CAMPUS_C fill:none,stroke:none
```

**Architecture principles:**

- Every campus has an independent FastAPI instance.
- Every campus has an independent operational database.
- Campus databases are not directly accessible by other campuses.
- Central services provide shared identity and catalogue information.
- Campus-to-campus operations use authenticated APIs.
- Background workers handle asynchronous synchronization.
- Nginx provides a single HTTP entry point for the frontend.

### 4.3 Single Codebase, Independent Campus Instances

All campus API containers use the same Docker image.

Their behavior is configured through environment variables.

| Configuration | Campus A | Campus B | Campus C |
|---|---|---|---|
| CAMPUS_ID | A | B | C |
| DATABASE_URL | Campus A DB | Campus B DB | Campus C DB |
| WORKER_ID | worker-a | worker-b | worker-c |
| CATALOGUE_REPLICA | Replica A | Replica B | Replica C |

This avoids duplicated backend code while preserving independent campus execution.

---

## 5. Docker Infrastructure

### 5.1 Single Docker Compose

The complete system is orchestrated using one `docker-compose.yml`.

All services, databases, workers, networks, and volumes are defined in this file.

The initial deployment contains approximately 19 containers.

| Service Group | Containers |
|---|---:|
| Frontend and Nginx | 2 |
| Users Services and Databases | 3 |
| Catalogue Services and Databases | 5 |
| Campus A Services | 3 |
| Campus B Services | 3 |
| Campus C Services | 3 |
| **Total** | **19** |

This count includes three independent background workers.

### 5.2 Docker Networks

Separate Docker bridge networks provide service isolation.

| Network | Purpose |
|---|---|
| `frontend_net` | Frontend communication |
| `gateway_net` | Nginx to backend API communication |
| `central_api_net` | Communication with central services |
| `intercampus_net` | Communication between campus APIs |
| `users_db_net` | Users database and replication |
| `catalogue_db_net` | Catalogue primary access |
| `catalogue_replication_net` | Catalogue replication |
| `campus_a_net` | Campus A internal services |
| `campus_b_net` | Campus B internal services |
| `campus_c_net` | Campus C internal services |

Campus PostgreSQL containers are only connected to their respective private campus networks.

Campus APIs and workers have access to their own database, while communication with other campuses occurs through application APIs.

Database ports are not exposed publicly.

### 5.3 Nginx Routing

Nginx acts as the reverse proxy and single external entry point.

| Path | Destination |
|---|---|
| `/` | Next.js Frontend |
| `/api/auth/*` | Users API |
| `/api/admin/*` | Users API |
| `/api/catalogue/*` | Catalogue API |
| `/api/campuses/a/*` | Campus A API |
| `/api/campuses/b/*` | Campus B API |
| `/api/campuses/c/*` | Campus C API |

Authorization is enforced by the backend, not by Nginx.

### 5.4 Persistent Volumes

All PostgreSQL instances use independent Docker named volumes.

```text
users_primary_data
users_standby_data

catalogue_primary_data
catalogue_replica_a_data
catalogue_replica_b_data
catalogue_replica_c_data

campus_a_data
campus_b_data
campus_c_data
```

Persistent volumes ensure that database data survives container restarts and recreation.

A volume must never be shared between independent PostgreSQL instances.

---

## 6. Database Architecture

The system contains five logical database domains:

1. Users Database.
2. Global Catalogue Database.
3. Campus A Database.
4. Campus B Database.
5. Campus C Database.

The central databases have dedicated replication instances.

### 6.1 Users Database

The Users Database stores:

- User ID.
- Name.
- Email.
- Password hash.
- Role.
- Account status.
- Assigned campus, when applicable.
- Contact information.
- Audit information.

All campuses use the same centralized Users Database.

Only the primary instance accepts writes.

### 6.2 Global Catalogue Database

The Catalogue Database stores bibliographic information:

- Book ID.
- Title.
- Author.
- Description.
- Genre.

Only the central catalogue primary accepts modifications.

Each campus has a complete read-only replica of the catalogue.

### 6.3 Campus Databases

Each campus database contains:

**Inventory**

- Copy ID.
- Book ID.
- Campus ID.
- Availability status.
- Inventory metadata.

**Loans**

- Loan ID.
- User ID.
- Copy ID.
- Loan date.
- Due date.
- Return date.
- Loan status.

**Pending Returns**

Stores returns received locally that cannot yet be processed by the owning campus.

**Outbox Events**

Stores local changes awaiting propagation.

**Inbox Events**

Stores received events to prevent duplicate processing.

**Distributed Transactions**

Stores transaction coordination and recovery information for cross-campus inventory transfers.

Personal user information is never stored in campus databases. Only the user ID is referenced in loan records.

---

## 7. Data Partitioning and Replication

### 7.1 Horizontal Partitioning

Different data domains use different partitioning strategies.

| Database | Partitioning Strategy |
|---|---|
| Users | Not partitioned |
| Book Catalogue | Horizontal range partitioning by Book ID |
| Inventory | Distributed by campus ownership |
| Loans | Distributed by campus ownership |

The catalogue uses PostgreSQL declarative range partitioning.

Example:

```sql
CREATE TABLE books (
    book_id BIGINT NOT NULL,
    title VARCHAR(255) NOT NULL,
    author VARCHAR(255),
    description TEXT,
    genre VARCHAR(100)
) PARTITION BY RANGE (book_id);
```

Each partition stores a defined range of Book IDs.

Inventory and loan data are horizontally distributed across the three campus databases. Each campus is responsible for its own physical copies and transactions.

### 7.2 Users Database: Synchronous Replication

The Users Database uses PostgreSQL streaming replication.

```text
Users Primary
     |
     | Synchronous WAL Streaming
     |
Users Standby
```

Initial configuration:

```ini
wal_level = replica
max_wal_senders = 5
max_replication_slots = 5

synchronous_commit = on
synchronous_standby_names = 'FIRST 1 (users_standby)'
```

The primary waits for synchronous standby confirmation before acknowledging successful commits.

This protects user account changes and administrative operations against immediate primary failure.

If the standby becomes unavailable, synchronous commits may block. This is an intentional consistency-over-availability decision.

Failover is initially performed manually by promoting the standby and reconnecting the application.

### 7.3 Global Catalogue: Asynchronous Replication

The Global Catalogue uses one primary and three read replicas.

```text
Catalogue Primary
   |       |       |
   v       v       v
Replica A Replica B Replica C
```

Initial configuration:

```ini
wal_level = replica
max_wal_senders = 10
max_replication_slots = 10
```

Each campus reads from its local catalogue replica.

All catalogue modifications are performed through the central Catalogue API and primary database.

The replicas contain the complete catalogue, including all range partitions.

Replication is asynchronous because small delays in the appearance of new books are acceptable.

### 7.4 Availability Propagation

Inventory availability is also replicated asynchronously, but through application-level events rather than PostgreSQL replication.

Each campus remains the authoritative owner of its own physical inventory and loan records.

Other campuses maintain an eventually consistent availability view.

Availability shown in global searches is indicative only. The final availability check always occurs at the owning campus.

---

## 8. Authentication and Authorization

### 8.1 Authentication

Authentication is implemented directly in FastAPI.

The Users Database is the single source of truth for user identity.

The authentication process:

1. The user submits email and password.
2. Users API retrieves the corresponding account.
3. Argon2 verifies the password against its stored salted hash.
4. The account status is checked.
5. A signed JWT access token is generated.
6. The token contains the user ID, role, and assigned campus for librarians.

No Firebase service is required.

### 8.2 JWT Authorization

Every protected request must contain a valid JWT.

The backend validates:

- Token signature.
- Expiration.
- User ID.
- Role.
- Assigned campus.
- Required permissions.

The campus assigned to a librarian comes from the centralized user account, not from frontend input.

### 8.3 Role Permissions

| Operation | Administrator | Librarian | User |
|---|---|---|---|
| View global catalogue | Yes | Yes | Yes |
| View global availability | Yes | Yes | Yes |
| Manage users | Yes | No | No |
| Manage roles and permissions | Yes | No | No |
| Manage global catalogue | Yes | No | No |
| Manage campus inventory | All campuses | Own campus | No |
| Manage loans | All campuses | Own campus | Own loans (read-only) |
| Process returns | All campuses | Own campus | No |
| Update personal contact details | Yes | No | Own details |

Library users can only access their own loan records.

Row-Level Security (RLS) provides an additional database-level authorization layer.

### 8.4 Database Access Control

Each service uses its own PostgreSQL account with minimum required privileges.

Campus APIs have write access only to their own campus databases.

Users and catalogue databases use dedicated application and replication accounts.

All service-to-service communication is authenticated, and connections between distributed services and databases must be encrypted in the deployed configuration.

Administrative changes, including account blocking and role modifications, are recorded in an audit log.

---

## 9. Distributed Communication

Three mechanisms handle distributed operations.

### 9.1 Availability Propagation: Transactional Outbox

The Transactional Outbox pattern ensures that local changes and their corresponding events are stored atomically.

Each campus maintains:

- `outbox_events`
- `inbox_events`

When a copy changes availability:

1. The inventory record is updated.
2. An event is inserted into the local outbox.
3. Both changes are committed in the same database transaction.
4. The background worker detects pending events.
5. Events are sent to the other campus APIs.
6. Receiving campuses validate and store the events.
7. Availability views are updated.
8. Successfully processed events are acknowledged.

Example event:

```json
{
  "event_id": "uuid",
  "event_type": "AVAILABILITY_CHANGED",
  "campus_id": "A",
  "copy_id": "COPY-001",
  "book_id": "BOOK-001",
  "availability": "ON_LOAN",
  "version": 2
}
```

The system uses:

- At-least-once delivery.
- Idempotent event processing.
- Unique event identifiers.
- Version-based conflict prevention.
- Automatic retries.
- Exponential backoff.

Exactly-once message delivery is not assumed. Instead, duplicate deliveries are safely handled through idempotent processing.

### 9.2 Pending Returns

Each campus maintains a persistent `pending_returns` table.

When a book is returned to a campus different from its owner:

1. The receiving campus records the physical return date.
2. It attempts to contact the owning campus.
3. If the owner is unavailable, the return is stored locally.
4. A background worker retries the operation.
5. The owning campus processes the return in a local transaction.
6. The original loan is closed.
7. The physical copy is marked as `IN_TRANSIT`.
8. The receiving campus marks the request as completed after confirmation.

The return request uses a unique identifier to prevent duplicate loan closures.

The recorded return date always reflects the actual physical hand-in time.

### 9.3 Two-Phase Commit (2PC)

Permanent inventory transfers require changes in two independent campus databases.

The application implements Two-Phase Commit using PostgreSQL prepared transactions.

The campus initiating the transfer acts as the coordinator.

**Phase 1: Prepare**

1. The coordinator creates a durable transaction record.
2. The source campus prepares the inventory removal.
3. The destination campus prepares the inventory insertion.
4. Both participants confirm their prepared state.

**Phase 2: Commit or Abort**

- If both participants prepare successfully, the coordinator durably records `COMMIT`.
- If either participant fails before the commit decision, the coordinator records `ABORT`.
- The coordinator sends the corresponding decision to both participants.
- Prepared transactions are committed or rolled back.

PostgreSQL commands:

```sql
PREPARE TRANSACTION 'transfer_001';

COMMIT PREPARED 'transfer_001';

-- Or:
ROLLBACK PREPARED 'transfer_001';
```

The PostgreSQL configuration must enable prepared transactions:

```ini
max_prepared_transactions = 10
```

The coordinator stores transaction decisions durably so that incomplete operations can be recovered after a restart.

Prepared transactions can hold locks while waiting for a decision. Therefore, recovery is essential.

The implementation must also account for partial commit delivery: once a durable COMMIT decision exists, the coordinator must continue retrying participants rather than changing the decision to ABORT.

---

## 10. Concurrency and Transaction Management

### 10.1 Borrowing Transactions

Borrowing is performed as a local transaction at the campus that owns the physical copy.

The process:

1. The librarian scans the user's card.
2. The backend checks the user's active status against the central Users Database.
3. This check happens before opening the campus transaction.
4. The campus database locks the relevant inventory row.
5. The system verifies that the copy is available.
6. A loan is inserted.
7. Inventory status is changed to `ON_LOAN`.
8. The transaction is committed.
9. An availability event is generated through the outbox.

No campus transaction locks are held while waiting for the central Users Database.

If the Users Database is unreachable, new loans are rejected because eligibility cannot be verified.

### 10.2 Preventing Duplicate Loans

A physical copy cannot have multiple active loans.

The database enforces this with a partial unique index:

```sql
CREATE UNIQUE INDEX unique_active_loan_per_copy
ON loans(copy_id)
WHERE return_date IS NULL;
```

The inventory row is also locked during the borrowing transaction.

### 10.3 Isolation Level

Normal write operations use:

```sql
READ COMMITTED
```

Explicit row-level locks protect critical inventory operations.

Searches and global availability checks use read replicas and do not require write locks.

### 10.4 Deadlock Handling

Deadlocks are handled through three mechanisms:

1. Transactions acquire locks in a consistent order and remain short.
2. PostgreSQL detects local deadlocks and aborts one of the conflicting transactions.
3. The application retries eligible aborted transactions with bounded retries and backoff.

For distributed 2PC operations, lock timeouts prevent participants from waiting indefinitely.

---

## 11. Failure Handling and Recovery

The system must remain operational when individual campuses or central services become unavailable.

### 11.1 Campus Disconnection

If one campus becomes unavailable:

- Other campuses continue local operations.
- Other campuses continue their own borrowing operations, provided Users DB is available.
- Availability events remain in persistent outboxes.
- Returns remain stored in pending tables.
- Synchronization resumes when connectivity is restored.

### 11.2 Users Database Failure

If Users Primary fails:

- The standby can be manually promoted.
- Users API reconnects to the promoted instance.
- User account data remains available up to the synchronous commit guarantee.

Automatic failover is not part of the initial implementation.

### 11.3 Catalogue Database Failure

If the Catalogue Primary becomes unavailable:

- Campus catalogue replicas continue serving local searches.
- New catalogue modifications are temporarily unavailable.
- Replication resumes after the primary is recovered or a replacement is configured.

### 11.4 Backup Strategy

All databases must have regular backups.

The planned backup strategy includes:

- Nightly database backups.
- Backup storage outside the originating campus.
- Backup restoration tests.
- Separate recovery procedures for central and campus databases.

Backups complement replication; replication alone does not protect against accidental deletion or corruption.

### 11.5 Consistency and Availability

| Operation | Consistency Requirement |
|---|---|
| User account changes | Strong, synchronous replication |
| Borrowing eligibility | Current central user status required |
| Book catalogue search | Eventual consistency |
| Global availability | Eventual consistency |
| Local inventory operations | Local transactional consistency |
| Loan creation | Local ACID transaction |
| Returns | Durable asynchronous processing when needed |
| Permanent inventory transfers | Distributed 2PC |

The system deliberately prioritizes consistency for borrowing eligibility and inventory ownership, while allowing eventual consistency for catalogue searches and availability displays.

---

## 12. Frontend Architecture

The frontend is implemented using Next.js and TypeScript.

Tailwind CSS provides utility-based styling, while Material UI provides reusable interface components.

The frontend contains:

```text
frontend/
└── src/
    ├── app/
    ├── components/
    ├── features/
    ├── hooks/
    ├── services/
    └── types/
```

Main features:

- Login and session management.
- User dashboard.
- Global book search.
- Cross-campus availability.
- Personal loan history.
- Librarian inventory management.
- Borrowing and return management.
- Administrator dashboard.
- User and role administration.
- Catalogue management.

The frontend communicates with backend services through Nginx.

Business rules and authorization remain in the backend. Frontend controls are not considered security boundaries.

---

## 13. Testing Strategy

Testing covers functional correctness, database behavior, distributed communication, and failure recovery.

### 13.1 Unit Tests

- Authentication and password verification.
- JWT validation.
- Role-based authorization.
- Inventory status transitions.
- Loan validation.
- Event processing.
- Return processing.

### 13.2 Integration Tests

- API and database integration.
- Database constraints.
- Catalogue queries.
- User eligibility checks.
- Local borrowing transactions.
- Local return operations.

### 13.3 Distributed Tests

| Test Scenario | Expected Result |
|---|---|
| Campus B unavailable | Campus A and C continue local operations |
| Campus C disconnected | Availability events remain pending |
| Campus C reconnects | Pending events are processed |
| Users Primary unavailable | Standby can be manually promoted |
| Catalogue Primary unavailable | Local catalogue replicas remain readable |
| Duplicate availability event | No duplicate state change |
| Duplicate return request | Loan is not closed twice |
| Simultaneous borrowing | Only one transaction succeeds |
| Cross-campus return | Pending return is eventually processed |
| 2PC participant failure | Transaction is aborted when no commit decision exists |
| 2PC coordinator failure | Durable transaction decision is recovered |
| Container restart | Persistent database data remains available |

### 13.4 Performance and Concurrency Tests

- Concurrent borrowing requests.
- Inventory row locking.
- Deadlock detection.
- Transaction retries.
- Replication lag.
- API response times.
- Worker retry behavior.

### 13.5 Recovery Tests

- Database restart.
- Campus API restart.
- Worker restart.
- Network disconnection.
- Prepared transaction recovery.
- Backup restoration.

---

## 14. Project Structure

The planned repository structure:

```text
library-system/
│
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
│
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   └── src/
│       ├── app/
│       ├── components/
│       ├── features/
│       ├── hooks/
│       ├── services/
│       └── types/
│
├── nginx/
│   ├── Dockerfile
│   └── nginx.conf
│
├── backend/
│   ├── shared/
│   │   ├── security/
│   │   ├── authentication/
│   │   ├── authorization/
│   │   ├── database/
│   │   ├── middleware/
│   │   └── common/
│   │
│   ├── users/
│   │   ├── app/
│   │   └── Dockerfile
│   │
│   ├── catalogue/
│   │   ├── app/
│   │   └── Dockerfile
│   │
│   └── campus/
│       ├── app/
│       │   ├── api/
│       │   ├── models/
│       │   ├── schemas/
│       │   ├── services/
│       │   ├── repositories/
│       │   ├── transactions/
│       │   └── main.py
│       │
│       ├── workers/
│       │   ├── availability_worker.py
│       │   ├── returns_worker.py
│       │   └── transfer_recovery_worker.py
│       │
│       ├── Dockerfile
│       └── requirements.txt
│
├── database/
│   ├── users/
│   │   ├── primary/
│   │   └── standby/
│   │
│   ├── catalogue/
│   │   ├── primary/
│   │   └── replicas/
│   │
│   └── campus/
│       ├── migrations/
│       └── seeds/
│
├── infrastructure/
│   ├── replication/
│   ├── scripts/
│   └── nginx/
│
└── tests/
    ├── unit/
    ├── integration/
    ├── distributed/
    ├── concurrency/
    └── failure/
```

---

## 15. Getting Started

### Prerequisites

Install the following tools:

- Docker Desktop
- Docker Compose
- Git
- Node.js (for local frontend development, if needed)
- Python (for local backend development, if needed)

Docker Desktop must be running.

### Clone the Repository

```bash
git clone <repository-url>
cd library-system
```

### Environment Configuration

Create a local environment file based on the example:

```bash
cp .env.example .env
```

Configure the required database credentials, JWT signing secret