from fastapi import FastAPI

from routes.agents_routes import register_agents_routes


def test_dashboard_refresh_route_registered_before_generic_run_now():
    app = FastAPI()
    register_agents_routes(app, {"db_conn": lambda: None})
    paths = [getattr(r, "path", "") for r in app.routes]
    specific = paths.index("/api/agents/dashboard-refresh/run-now")
    generic = paths.index("/api/agents/{agent_code}/run-now")
    assert specific < generic
