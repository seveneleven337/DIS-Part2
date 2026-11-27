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