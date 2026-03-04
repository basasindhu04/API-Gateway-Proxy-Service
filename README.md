# API Gateway Proxy Service

A robust and resilient API Gateway proxy service built with Python and FastAPI, featuring distributed rate limiting (Token Bucket) and circuit breaking backed by Redis.

## Features

- **HTTP Proxy**: Forwards requests from `/proxy/*` to a configured upstream service.
- **Distributed Rate Limiting**: Implements the Token Bucket algorithm using atomic Redis Lua scripts to track limits per client IP address.
- **Distributed Circuit Breaker**: Prevents cascading failures by monitoring upstream service health and transitioning between CLOSED, OPEN, and HALF_OPEN states.
- **Configuration**: Fully configurable via environment variables (`.env`).
- **Containerized**: Ready to run with Docker and Docker Compose.

## Prerequisites

- Docker
- Docker Compose

## Setup and Run

1. **Clone the repository** (if not already done).
2. **Environment Variables**: The project includes a `.env.example` file. Docker Compose will automatically use `.env` if it exists. You can copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
3. **Run with Docker Compose**:
   ```bash
   docker-compose up -d --build
   ```
   This command starts three containers:
   - `redis`: The state store.
   - `upstream-service`: A dummy Flask service on port 5001.
   - `proxy-service`: The FastAPI proxy on port 5000.

## API Endpoints

### 1. Health Check
Checks if the proxy is running.
- **Method**: `GET`
- **Path**: `/health`
- **Example Response**:
  ```json
  {
      "status": "healthy"
  }
  ```

### 2. Proxy Endpoint
Forwards requests to the upstream service.
- **Method**: ANY (`GET`, `POST`, `PUT`, `DELETE`, etc.)
- **Path**: `/proxy/{path}`
- **Example**: `GET http://localhost:5000/proxy/success`

#### Responses

- **Success**: Returns whatever the upstream service returns.
- **Rate Limit Exceeded (429 Too Many Requests)**:
  ```json
  {
      "error": "Too many requests, please try again later."
  }
  ```
  Includes a `Retry-After` header.
- **Circuit Open (503 Service Unavailable)**:
  ```json
  {
      "error": "Service temporarily unavailable due to circuit open."
  }
  ```
  Occurs when the upstream service fails repeatedly and triggers the failure threshold.

## Testing Circuit Breaker & Rate Limiting

The `upstream-service` provides a few simple paths for testing:
- `/proxy/success`: Returns HTTP 200.
- `/proxy/fail`: Returns HTTP 500 (triggers circuit breaker failure).
- `/proxy/slow`: Takes 2 seconds to respond.

**To test Rate Limiting:**
Hit `/proxy/success` rapidly (more than 10 times per second, based on default config). You will start receiving 429 status codes.

**To test Circuit Breaker:**
Hit `/proxy/fail` 5 times sequentially (default threshold). The 6th request (and subsequent ones) will immediately return a 503 error, even if you switch to requesting `/proxy/success`, because the circuit is OPEN. After 30 seconds (default timeout), it transitions to HALF_OPEN, allowing a few test requests through.

## Running Tests

Tests are written using `pytest`. You can run them inside the proxy container:

```bash
docker-compose exec proxy-service pytest tests/
```

## Architectural Decisions

- **FastAPI**: Chosen for its native asynchronous capabilities and performance, which is ideal for an I/O bound proxy service where many connections are handled simultaneously.
- **Redis Lua Scripts**: Rate limiting requires an atomic "Check, Calculate, and Update" operation. Doing this in Python with multiple Redis calls opens up race conditions. A Lua script executes atomically within Redis, ensuring accurate token bucket calculations.
- **Circuit Breaker State**: Stored in Redis Hashes to distribute the state across any number of proxy instances. The timestamp of the last state transition is critical for determining when an OPEN circuit should become HALF_OPEN.

