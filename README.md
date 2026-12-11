# Coderr – REST API Backend

## Project Overview

Coderr is a freelance marketplace platform that connects business users offering professional services with customers looking to purchase them.

This project provides the backend REST API for the Coderr frontend. It handles user authentication, profile management, service offers, orders, reviews, and platform statistics.

The backend was developed as part of the Backend Developer training program at Developer Akademie.

## Features

- User registration and token-based authentication
- Customer and business profiles
- Profile management and image uploads
- Service offers with Basic, Standard, and Premium packages
- Offer filtering, searching, sorting, and pagination
- Order creation and status management
- Customer reviews and ratings
- Public platform statistics
- Role-based access control
- Django administration interface
- Automated testing

## Technology Stack

- Python
- Django
- Django REST Framework
- SQLite
- Django Filter
- Django CORS Headers
- Pillow
- Python Dotenv
- Coverage.py

## Project Structure

```text
Project_Coderr/
├── auth_app/
│   ├── api/
│   ├── migrations/
│   ├── admin.py
│   ├── models.py
│   └── tests.py
├── offers_app/
│   ├── api/
│   ├── migrations/
│   ├── admin.py
│   ├── models.py
│   └── tests.py
├── orders_app/
│   ├── api/
│   ├── migrations/
│   ├── admin.py
│   ├── models.py
│   └── tests.py
├── reviews_app/
│   ├── api/
│   ├── migrations/
│   ├── admin.py
│   ├── models.py
│   └── tests.py
├── platform_app/
│   ├── api/
│   └── tests.py
├── core/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── .env.template
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/WeinbergSolution/Project_Coderr.git
cd Project_Coderr
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

On Linux or macOS:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file using the provided `.env.template`.

Windows:

```powershell
Copy-Item .env.template .env
```

Linux or macOS:

```bash
cp .env.template .env
```

Generate a Django secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Configure the `.env` file with your generated secret key and local development settings:

```dotenv
SECRET_KEY=your-generated-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5500,http://127.0.0.1:5500
```

Adjust the allowed CORS origins if your frontend uses a different address or port.

Never commit the `.env` file or sensitive credentials to version control.

### 5. Apply database migrations

```bash
python manage.py migrate
```

### 6. Create an administrator account (optional)

```bash
python manage.py createsuperuser
```

### 7. Start the development server

```bash
python manage.py runserver
```

The backend is available at:

```text
http://127.0.0.1:8000/
```

API base URL:

```text
http://127.0.0.1:8000/api/
```

Django administration interface:

```text
http://127.0.0.1:8000/admin/
```

## Authentication

The API uses Django REST Framework token authentication.

A token is returned after successful registration or login.

Protected endpoints require the following HTTP header:

```http
Authorization: Token YOUR_AUTH_TOKEN
```

## User Roles

### Customer

- Browse offers
- View user profiles
- Create orders
- View associated orders
- Create reviews for business users
- Update and delete their own reviews
- Update their own profile

### Business

- Browse offers
- View user profiles
- Create service offers
- Update and delete their own offers
- View associated orders
- Update the status of assigned orders
- Update their own profile

## API Endpoints

### Authentication and Profiles

| Method | Endpoint                  | Access        |
| ------ | ------------------------- | ------------- |
| POST   | `/api/registration/`      | Public        |
| POST   | `/api/login/`             | Public        |
| GET    | `/api/profile/{id}/`      | Authenticated |
| PATCH  | `/api/profile/{id}/`      | Profile owner |
| GET    | `/api/profiles/business/` | Authenticated |
| GET    | `/api/profiles/customer/` | Authenticated |

### Offers

| Method | Endpoint                  | Access        |
| ------ | ------------------------- | ------------- |
| GET    | `/api/offers/`            | Public        |
| POST   | `/api/offers/`            | Business      |
| GET    | `/api/offers/{id}/`       | Authenticated |
| PATCH  | `/api/offers/{id}/`       | Offer owner   |
| DELETE | `/api/offers/{id}/`       | Offer owner   |
| GET    | `/api/offerdetails/{id}/` | Authenticated |

### Orders

| Method | Endpoint                                         | Access                 |
| ------ | ------------------------------------------------ | ---------------------- |
| GET    | `/api/orders/`                                   | Authenticated          |
| POST   | `/api/orders/`                                   | Customer               |
| PATCH  | `/api/orders/{id}/`                              | Assigned business user |
| GET    | `/api/order-count/{business_user_id}/`           | Authenticated          |
| GET    | `/api/completed-order-count/{business_user_id}/` | Authenticated          |

### Reviews

| Method | Endpoint             | Access        |
| ------ | -------------------- | ------------- |
| GET    | `/api/reviews/`      | Authenticated |
| POST   | `/api/reviews/`      | Customer      |
| PATCH  | `/api/reviews/{id}/` | Review owner  |
| DELETE | `/api/reviews/{id}/` | Review owner  |

### Platform

| Method | Endpoint          | Access |
| ------ | ----------------- | ------ |
| GET    | `/api/base-info/` | Public |

## Filtering, Searching and Pagination

The offer list endpoint supports the following query parameters:

| Parameter           | Description                              |
| ------------------- | ---------------------------------------- |
| `creator_id`        | Filter by offer creator                  |
| `min_price`         | Filter by minimum price                  |
| `max_delivery_time` | Filter by maximum delivery time          |
| `search`            | Search offer titles and descriptions     |
| `ordering`          | Sort by updated date or minimum price    |
| `page`              | Select a page                            |
| `page_size`         | Configure the number of results per page |

The default page size is 6, with a maximum of 100 results per page.

The review list endpoint supports:

| Parameter          | Description                    |
| ------------------ | ------------------------------ |
| `business_user_id` | Filter by business user        |
| `reviewer_id`      | Filter by reviewer             |
| `ordering`         | Sort by updated date or rating |

Use a minus prefix for descending ordering, for example:

```text
/api/offers/?ordering=-updated_at
/api/reviews/?ordering=-rating
```

## Order Management

Orders are created from existing offer packages. Relevant package information is stored as a snapshot to preserve the original order details when an offer is subsequently modified.

Supported order statuses:

- `in_progress`
- `completed`
- `cancelled`

Only the assigned business user can update an order's status.

## Review Management

Customers can create one review per business user.

Ratings range from 1 to 5. Only the original reviewer can update or delete a review.

## Testing

The project includes automated tests covering authentication, permissions, serializers, models, API endpoints, validation, filtering, pagination, and platform statistics.

Run all tests:

```bash
python manage.py test
```

Run tests for an individual application:

```bash
python manage.py test auth_app
python manage.py test offers_app
python manage.py test orders_app
python manage.py test reviews_app
python manage.py test platform_app
```

## Test Coverage

Run the test suite with statement and branch coverage:

```bash
coverage erase
coverage run --branch --source=. manage.py test
coverage report -m --omit="*/migrations/*"
```

Generate an HTML coverage report:

```bash
coverage html --omit="*/migrations/*"
```

Open `htmlcov/index.html` to view the detailed report.

### Latest Verified Test Results

| Metric                    | Result |
| ------------------------- | -----: |
| Total automated tests     |    409 |
| Successful tests          |    409 |
| Failed tests              |      0 |
| Overall coverage          |    99% |
| Required minimum coverage |    95% |
| Implemented API endpoints |     22 |

### Application Coverage

| Application    | Coverage |
| -------------- | -------: |
| Authentication |     100% |
| Offers         |     100% |
| Orders         |     100% |
| Reviews        |     100% |
| Platform       |     100% |

The remaining uncovered code is located in Django entry-point and configuration files.

## Code Quality

The project follows established Python and Django development practices:

- PEP 8 coding conventions
- Maximum Python line length of 79 characters
- English class and method docstrings
- Maximum of 14 lines per production function or method
- Explicit serializer fields
- Separation of application responsibilities
- Reusable serializers and permissions
- Django REST Framework generic views
- Atomic database operations where required
- No unused imports
- No debugging print statements
- No commented-out code
- Environment-based configuration

Test methods are excluded from the 14-line method restriction to preserve readability and explicit test assertions.

Ruff was used during development to verify code quality.

## API Documentation

The API was implemented based on the Coderr endpoint documentation provided by Developer Akademie.

[Official Coderr Endpoint Documentation](https://cdn.developerakademie.com/courses/Backend/EndpointDoku/index.html?name=coderr)

## Author

**Pascal Weinberg**

Backend Developer – Developer Akademie

GitHub: [WeinbergSolution](https://github.com/WeinbergSolution)

## Project Context

This project was developed for educational purposes as part of the Backend Developer training program at Developer Akademie.
