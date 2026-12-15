"""API v1 router registry."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    auth,
    customers,
    dashboard,
    energy,
    finance,
    inventory,
    logistics,
    machines,
    maintenance,
    ml,
    mrp,
    notifications,
    organizations,
    production,
    quality,
    reports,
    workforce,
    ws,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(dashboard.router)
api_router.include_router(energy.router)
api_router.include_router(organizations.router)
api_router.include_router(production.router)
api_router.include_router(machines.router)
api_router.include_router(maintenance.router)
api_router.include_router(inventory.router)
api_router.include_router(logistics.router)
api_router.include_router(quality.router)
api_router.include_router(workforce.router)
api_router.include_router(customers.router)
api_router.include_router(finance.router)
api_router.include_router(ml.router)
api_router.include_router(mrp.router)
api_router.include_router(reports.router)
api_router.include_router(notifications.router)
api_router.include_router(ws.router)
