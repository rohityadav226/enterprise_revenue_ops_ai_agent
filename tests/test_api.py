from uuid import uuid4

from app.main import app
from app.routers import llm_router

# --------------------------------------------------
# Shared test credentials
# --------------------------------------------------
TEST_USERNAME = "test_analyst"
TEST_PASSWORD = "SecurePassword2026!"
TEST_FULL_NAME = "Test Analyst"


# --------------------------------------------------
# Helper: Register and login
# --------------------------------------------------
def create_test_user(client):
    username = f"test_user_{uuid4().hex[:8]}"
    password = "TestPassword123!"

    response = client.post(
        "/auth/register",
        json={
            "username": username,
            "password": password,
            "full_name": "Test User",
        },
    )

    assert response.status_code == 201, response.json()
    return username, password


def register_and_login(
    client,
    username: str | None = None,
    password: str = TEST_PASSWORD,
    full_name: str = TEST_FULL_NAME,
):
    resolved_username = username or f"test_analyst_{uuid4().hex[:8]}"

    # Register a test user
    registration = client.post(
        "/auth/register",
        json={
            "username": resolved_username,
            "password": password,
            "full_name": full_name,
        },
    )

    assert registration.status_code == 201, (
        f"Registration failed: {registration.json()}"
    )

    # Login using the same credentials
    login = client.post(
        "/auth/login",
        json={
            "username": resolved_username,
            "password": password,
        },
    )

    assert login.status_code == 200, (
        f"Login failed: {login.json()}"
    )

    return login.json()["access_token"]


# --------------------------------------------------
# Health endpoint
# --------------------------------------------------
def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "Healthy"


# --------------------------------------------------
# Authentication
# --------------------------------------------------
def test_user_registration(client):
    unique_username = f"new_analyst_{uuid4().hex[:8]}"

    response = client.post(
        "/auth/register",
        json={
            "username": unique_username,
            "password": "SecurePassword2026!",
            "full_name": "New Analyst",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["username"] == unique_username
    assert data["role"] == "revops_analyst"

    # Sensitive credentials must not be returned
    assert "password" not in data
    assert "hashed_password" not in data


def test_duplicate_username(client):
    register_and_login(client, username=TEST_USERNAME)

    response = client.post(
        "/auth/register",
        json={
            "username": TEST_USERNAME,
            "password": TEST_PASSWORD,
            "full_name": TEST_FULL_NAME,
        },
    )

    assert response.status_code == 409


def test_invalid_login(client):
    # Create a valid user first
    register_and_login(client, username=TEST_USERNAME)

    # Attempt login with an incorrect password
    response = client.post(
        "/auth/login",
        json={
            "username": TEST_USERNAME,
            "password": "WrongPassword2026!",
        },
    )

    assert response.status_code == 401


def test_current_user(client):
    token = register_and_login(client, username=TEST_USERNAME)

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200
    assert response.json()["username"] == TEST_USERNAME


def test_analyst_cannot_access_admin_endpoint(client):
    token = register_and_login(client)

    response = client.get(
        "/auth/admin-check",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 403


# --------------------------------------------------
# Customer endpoints
# --------------------------------------------------
def test_customer_requires_authentication(client):
    response = client.get("/customers/101")

    assert response.status_code == 401


def test_get_customer(client):
    token = register_and_login(client)

    response = client.get(
        "/customers/101",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Test Customer"


def test_customer_not_found(client):
    token = register_and_login(client)

    response = client.get(
        "/customers/999",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 404


# --------------------------------------------------
# Product endpoints
# --------------------------------------------------
def test_get_product(client):
    token = register_and_login(client)

    headers = {
        "Authorization": f"Bearer {token}"
    }

    # Get available products
    products_response = client.get(
        "/products",
        headers=headers,
    )

    assert products_response.status_code == 200

    products = products_response.json()

    assert len(products) == 1

    product_id = products[0]["product_id"]

    # Fetch that product
    response = client.get(
        f"/products/{product_id}",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["product_id"] == product_id
    assert data["product_name"] == products[0]["product_name"]


def test_list_products(client):
    token = register_and_login(client)

    response = client.get(
        "/products",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    products = response.json()

    assert len(products) == 1
    assert products[0]["product_id"] is not None
    assert products[0]["product_name"]


# --------------------------------------------------
# Metrics endpoint
# --------------------------------------------------
def test_get_metrics(client):
    token = register_and_login(client)

    response = client.get(
        "/metrics?period=monthly&region=north",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["results"]) == 1
    assert data["results"][0]["revenue"] == 1250000


# --------------------------------------------------
# Sales analysis validation
# --------------------------------------------------
def test_invalid_sales_analysis(client):
    token = register_and_login(client)

    response = client.post(
        "/sales-analysis",
        headers={
            "Authorization": f"Bearer {token}"
        },
        json={
            "start_date": "2026-10-31",
            "end_date": "2026-10-01",
            "minimum_revenue": 500000,
            "region": "north",
            "analysis_type": "revenue",
        },
    )

    assert response.status_code == 422


# --------------------------------------------------
# LLM / LangGraph endpoints
# --------------------------------------------------
def test_llm_ask_requires_authentication(client):
    response = client.post(
        "/llm/ask",
        json={
            "question": "Show me our weighted pipeline."
        },
    )

    assert response.status_code == 401

def test_llm_ask_integrates_with_langgraph(
    client,
    monkeypatch,
):
    captured = {}

    class FakeGraph:
        async def ainvoke(self, state, config=None):
            captured["state"] = state
            captured["config"] = config

            return {
                "intent": "bookings_analytics",
                "status": "completed",
                "tool_name": "get_bookings_by_month",
                "analytics_result": {
                    "total_bookings": "850000"
                },
                "rag_result": {
                    "answer": (
                        "Bookings declined. "
                        "The playbook recommends "
                        "reviewing stalled deals [A1] [S1]."
                    ),
                    "citations": [
                        {
                            "citation_id": "A1",
                            "source_type": "analytics_tool",
                        },
                        {
                            "citation_id": "S1",
                            "source_type": "knowledge_document",
                        },
                    ],
                    "source_ids": ["A1", "S1"],
                    "insufficient_evidence": False,
                },
                "execution_steps": [
                    "normalize_question",
                    "classify_intent",
                    "execute_analytics_tool",
                    "retrieve_knowledge",
                    "generate_hybrid_answer",
                ],
            }

    def fake_build_graph(
        db,
        embedding_service,
        access_context,
        provider,
        checkpointer=None,
    ):
        captured["db"] = db
        captured["embedding_service"] = embedding_service
        captured["access_context"] = access_context
        captured["provider"] = provider
        captured["checkpointer"] = checkpointer

        return FakeGraph()

    # Replace actual graph construction.
    monkeypatch.setattr(
        llm_router,
        "build_day38_graph",
        fake_build_graph,
    )

    # Supply test application services.
    app.state.llm_provider = object()
    app.state.embedding_service = object()

    token = register_and_login(client)

    response = client.post(
        "/llm/ask",
        headers={
            "Authorization": f"Bearer {token}"
        },
        json={
            "question": (
                "Why did bookings decline and "
                "what does the sales playbook recommend?"
            ),
            "tool_arguments": {
                "start_date": "2026-10-01",
                "end_date": "2026-10-31",
                "region": None,
                "owner_id": None,
            },
        },
    )

    assert response.status_code == 200

    data = response.json()

    # API response.
    assert data["intent"] == "bookings_analytics"
    assert data["status"] == "completed"

    assert data["source_ids"] == [
        "A1",
        "S1",
    ]

    assert len(data["citations"]) == 2

    # Initial graph state.
    assert captured["state"]["question"] == (
        "Why did bookings decline and "
        "what does the sales playbook recommend?"
    )

    assert captured["state"]["request_tool_arguments"]["start_date"] == (
        "2026-10-01"
    )

    # Application dependencies.
    assert captured["provider"] is app.state.llm_provider

    assert (
        captured["embedding_service"]
        is app.state.embedding_service
    )

    assert captured["db"] is not None

    # Authorization must originate from the logged-in user.
    access_context = captured["access_context"]

    assert access_context.subject_id

    assert access_context.roles == frozenset({
        "revops_analyst"
    })

    assert captured["checkpointer"] is app.state.checkpointer


def test_user_cannot_access_another_users_conversation(
    client,
    monkeypatch,
):
    # Create two independent users with unique usernames.
    user_a, password_a = create_test_user(client)
    user_b, password_b = create_test_user(client)
    assert user_a != user_b

    # Obtain separate access tokens for each user.
    login_a = client.post(
        "/auth/login",
        json={
            "username": user_a,
            "password": password_a,
        },
    )
    assert login_a.status_code == 200, login_a.json()
    owner_token = login_a.json()["access_token"]

    login_b = client.post(
        "/auth/login",
        json={
            "username": user_b,
            "password": password_b,
        },
    )
    assert login_b.status_code == 200, login_b.json()
    other_user_token = login_b.json()["access_token"]

    # Mock graph execution and state retrieval so no actual LLM call is needed.
    class FakeGraph:
        async def ainvoke(self, state, config=None):
            return {
                "intent": "pipeline_analytics",
                "status": "completed",
                "tool_name": "get_pipeline_overview",
                "analytics_result": {
                    "region": "North"
                },
                "rag_result": {},
                "final_answer": "North pipeline retrieved.",
                "response_message": "Analytics completed.",
                "citations": [],
                "source_ids": [],
                "insufficient_evidence": None,
                "execution_steps": [],
            }

        async def aget_state(self, config=None):
            from types import SimpleNamespace
            from langchain_core.messages import AIMessage, HumanMessage

            return SimpleNamespace(
                values={
                    "messages": [
                        HumanMessage(content="Show me the North pipeline."),
                        AIMessage(content="North pipeline retrieved."),
                    ],
                    "intent": "pipeline_analytics",
                    "status": "completed",
                    "final_answer": "North pipeline retrieved.",
                },
                next=(),
                config=config,
            )

    def fake_build_graph(**kwargs):
        return FakeGraph()

    monkeypatch.setattr(
        llm_router,
        "build_day38_graph",
        fake_build_graph,
    )

    app.state.llm_provider = object()
    app.state.embedding_service = object()

    # Create a conversation owned by the first user.
    create_response = client.post(
        "/llm/ask",
        headers={
            "Authorization": f"Bearer {owner_token}"
        },
        json={
            "question": "Show me the North pipeline."
        },
    )

    assert create_response.status_code == 200

    thread_id = create_response.json()["thread_id"]

    # The owner should be allowed to retrieve it.
    owner_history = client.get(
        f"/llm/conversations/{thread_id}",
        headers={
            "Authorization": f"Bearer {owner_token}"
        },
    )

    assert owner_history.status_code == 200

    # The second user must not access it.
    unauthorized_history = client.get(
        f"/llm/conversations/{thread_id}",
        headers={
            "Authorization": f"Bearer {other_user_token}"
        },
    )

    assert unauthorized_history.status_code == 404
